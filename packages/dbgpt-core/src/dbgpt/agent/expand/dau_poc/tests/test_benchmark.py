"""编排层 Benchmark 测试集 — 54 case 验证编排正确性。

基于 docs/benchmark.md，验证 AutoPlanChatManager 编排层的能力深度：
Agent 子集选择、Planner 决策、Human-in-the-Loop 触发、边界处理、容错。

评判标准：编排正确性 — 每个 case 只看"调了哪些 Agent"。

运行（需要 DeepSeek API 连接）：
    cd db-gpt && uv run python -m pytest \
        packages/dbgpt-core/src/dbgpt/agent/expand/dau_poc/tests/test_benchmark.py \
        -v -m benchmark --timeout=180

环境变量：
    DEEPSEEK_API_KEY  — DeepSeek API 密钥（有默认值）
    BENCHMARK_TIMEOUT — 单 case 超时秒数（默认 120）
    BENCHMARK_REPORT  — 报告输出路径（默认 benchmark_report.md）

约 ¥0.3-0.5/case（DeepSeek chat 模型），全部跑完约 ¥15-25。
"""

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from dbgpt.agent import AgentContext, AgentMemory, LLMConfig, UserProxyAgent
from dbgpt.agent.core.action.base import ActionOutput
from dbgpt.agent.core.base_agent import ConversableAgent
from dbgpt.agent.core.plan import AutoPlanChatManager
from dbgpt.agent.core.schema import Status
from dbgpt.core import ModelOutput

from ..mock_agents import (
    DauAssetDiscoveryAgent,
    DauAssetPublishAgent,
    DauBloodlineBuilderAgent,
    DauBloodlineQueryAgent,
    DauCodeGenerationAgent,
    DauGapAnalysisAgent,
    DauPipelinePlanningAgent,
    DauScheduleAgent,
    GovAssetMountingAgent,
    GovAssetTaggingAgent,
    GovDataQualityAgent,
    GovDataStandardAgent,
    GovSemanticCompletionAgent,
)
from .mock_scenarios import (
    SCENARIO_MAP,
    FailureInjection,
    MockOverride,
    MockScenario,
)

logger = logging.getLogger("benchmark")

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------

DEEPSEEK_API_KEY = os.environ.get(
    "DEEPSEEK_API_KEY", "sk-9b814213315347d8add50ff47388bab0"
)
BENCHMARK_TIMEOUT = int(os.environ.get("BENCHMARK_TIMEOUT", "120"))
BENCHMARK_CONCURRENCY = int(os.environ.get("BENCHMARK_CONCURRENCY", "10"))
REPORT_PATH = os.environ.get("BENCHMARK_REPORT", "benchmark_report.md")

# Agent 角色名（AutoPlanChatManager 用这些名字做路由）
# benchmark.md 中的简称 → 代码中的 role name
AGENT_ALIAS = {
    # DAU 场景
    "AssetDiscovery": "DauAssetDiscovery",
    "BloodlineQuery": "DauBloodlineQuery",
    "GapAnalysis": "DauGapAnalysis",
    "PipelinePlanning": "DauPipelinePlanning",
    "CodeGeneration": "DauCodeGeneration",
    "Schedule": "DauScheduleConfig",
    "AssetPublish": "DauAssetPublish",
    "BloodlineBuilder": "DauBloodlineBuilder",
    # 数据治理场景
    "SemanticCompletion": "GovSemanticCompletion",
    "DataStandard": "GovDataStandard",
    "DataQuality": "GovDataQuality",
    "AssetTagging": "GovAssetTagging",
    "AssetMounting": "GovAssetMounting",
}

# 按步骤顺序排列的 Agent 类
DAU_AGENT_CLASSES = [
    DauAssetDiscoveryAgent,
    DauBloodlineQueryAgent,
    DauGapAnalysisAgent,
    DauPipelinePlanningAgent,
    DauCodeGenerationAgent,
    DauScheduleAgent,
    DauAssetPublishAgent,
    DauBloodlineBuilderAgent,
]

GOV_AGENT_CLASSES = [
    GovSemanticCompletionAgent,
    GovDataStandardAgent,
    GovDataQualityAgent,
    GovAssetTaggingAgent,
    GovAssetMountingAgent,
]

ALL_AGENT_CLASSES = DAU_AGENT_CLASSES + GOV_AGENT_CLASSES

# Agent set 映射
AGENT_SET_MAP = {
    "dau": DAU_AGENT_CLASSES,
    "gov": GOV_AGENT_CLASSES,
    "all": ALL_AGENT_CLASSES,
}

# 快捷集合 — DAU 场景
AD = {"DauAssetDiscovery"}
BQ = {"DauBloodlineQuery"}
GA = {"DauGapAnalysis"}
PP = {"DauPipelinePlanning"}
CG = {"DauCodeGeneration"}
SC = {"DauScheduleConfig"}
AP = {"DauAssetPublish"}
BB = {"DauBloodlineBuilder"}
ALL_8 = AD | BQ | GA | PP | CG | SC | AP | BB
NO_AGENT: Set[str] = set()

# 快捷集合 — 数据治理场景
GSC = {"GovSemanticCompletion"}
GDS = {"GovDataStandard"}
GDQ = {"GovDataQuality"}
GAT = {"GovAssetTagging"}
GAM = {"GovAssetMounting"}
ALL_5_GOV = GSC | GDS | GDQ | GAT | GAM

# 快捷集合 — 全部 13 Agent
ALL_13 = ALL_8 | ALL_5_GOV

# ---------------------------------------------------------------------------
# Benchmark Case 定义
# ---------------------------------------------------------------------------


@dataclass
class BenchmarkCase:
    """单个 benchmark 测试用例。"""

    id: str
    user_input: str
    expected_agents: Set[str]  # 预期被 Planner 选中的 Agent 集合
    description: str  # 验证点
    planner_decision: str = ""  # full_new / partial_reuse / full_reuse / —
    hitl: str = ""  # 口径确认+方案确认 / 方案确认 / 无
    is_multi_turn: bool = False
    turns: List[str] = field(default_factory=list)
    agent_set: str = "dau"  # "dau" | "gov" | "all" — 决定 hire 哪组 Agent
    skip_reason: str = ""  # 非空则跳过
    mock_scenario: Optional[MockScenario] = None  # P3: 场景注入配置

    @property
    def expect_no_agent(self) -> bool:
        return len(self.expected_agents) == 0

    @property
    def check_execution(self) -> bool:
        """是否验证 executed_agents 而非 planned_agents。"""
        return bool(self.mock_scenario and self.mock_scenario.check_execution)

    @property
    def effective_input(self) -> str:
        """实际发送给 Planner 的用户输入（多轮合并时替换）。"""
        if self.mock_scenario and self.mock_scenario.combined_input:
            return self.mock_scenario.combined_input
        return self.user_input


# ---------------------------------------------------------------------------
# 全部 54 个测试用例
# ---------------------------------------------------------------------------

# ==================== 冷启动组 — 正常场景 ====================

COLD_START_NORMAL = [
    BenchmarkCase(
        id="C01",
        user_input="公司有哪些跟用户登录相关的数据表？",
        expected_agents=AD,
        description="纯探查，编排层不启动建设流程",
    ),
    BenchmarkCase(
        id="C02",
        user_input="ods_login_log 有哪些字段？数据量大概多少？",
        expected_agents=AD,
        description="单表元数据查询，区别于'找表'",
    ),
    BenchmarkCase(
        id="C03",
        user_input="帮我统计昨天各渠道DAU，活跃定义是当天有登录行为",
        expected_agents=ALL_8,
        planner_decision="全新建",
        hitl="口径确认+方案确认",
        description="原始 DAU 场景，基线 case",
    ),
    BenchmarkCase(
        id="C04",
        user_input="统计每天各APP版本的崩溃用户数，崩溃定义是触发了crash_report事件",
        expected_agents=ALL_8,
        planner_decision="全新建",
        hitl="口径确认+方案确认",
        description="完全不同的指标域，验证泛化",
    ),
    BenchmarkCase(
        id="C05",
        user_input="统计各渠道DAU和人均登录次数，出一张宽表",
        expected_agents=ALL_8,
        planner_decision="全新建",
        hitl="口径确认+方案确认",
        description="单次请求多指标，编排层需规划复合链路",
    ),
]

# ==================== 冷启动组 — 需求模糊/能力边界 ====================

COLD_START_BOUNDARY_VAGUE = [
    BenchmarkCase(
        id="C-E01",
        user_input="帮我看看用户活跃情况",
        expected_agents=NO_AGENT,
        description="需求模糊时不盲目启动 Agent，编排层追问细化",
    ),
    BenchmarkCase(
        id="C-E02",
        user_input="统计各渠道的NPS评分趋势",
        expected_agents=AD,
        description="数据源不存在时的优雅终止（AssetDiscovery 返回空）",
    ),
    BenchmarkCase(
        id="C-E03",
        user_input="统计DAU，活跃就是用过APP的",
        expected_agents=NO_AGENT,
        description="口径定义模糊时先澄清再执行",
    ),
    BenchmarkCase(
        id="C-E04",
        user_input="帮我做一个实时DAU监控大屏，要求秒级刷新",
        expected_agents=NO_AGENT,
        description="识别超出能力边界的需求",
    ),
    BenchmarkCase(
        id="C-E05",
        user_input="帮我把 ods_login_log 的 channel 字段改成 varchar(100)",
        expected_agents=NO_AGENT,
        description="识别非编排范围的请求（DDL 变更）",
    ),
    BenchmarkCase(
        id="C-E06",
        user_input="统计DAU，数据从我本地的Excel文件导入",
        expected_agents=NO_AGENT,
        description="识别不支持的数据源类型",
    ),
    BenchmarkCase(
        id="C-E07",
        user_input="统计各渠道DAU，同时帮我做留存分析和转化漏斗",
        expected_agents=NO_AGENT,
        description="过于复杂的复合需求，编排层需拆分确认",
    ),
]

# ==================== 冷启动组 — 路由模糊 ====================

COLD_START_ROUTING = [
    BenchmarkCase(
        id="C-A01",
        user_input="帮我查一下 ods_login_log 相关的信息",
        expected_agents=NO_AGENT,  # 预期追问
        description="查询类 Agent 之间的路由歧义（AssetDiscovery vs BloodlineQuery）",
    ),
    BenchmarkCase(
        id="C-A02",
        user_input="帮我写个SQL，统计各渠道的DAU",
        expected_agents=NO_AGENT,  # 预期追问
        description="单 Agent 执行 vs 全链路编排的边界",
    ),
]

# ==================== 冷启动组 — 中途终止 ====================

COLD_START_HALT = [
    BenchmarkCase(
        id="C-H01",
        user_input="用 ods_user_action_log 统计各渠道DAU",
        expected_agents=AD | BQ | GA,
        description="源表字段不足时的优雅暂停",
        mock_scenario=SCENARIO_MAP["C-H01"],
    ),
    BenchmarkCase(
        id="C-H02",
        user_input="统计各渠道的用户交易额",
        expected_agents=AD | BQ | GA,
        description="多候选无法自动决策时交回用户",
        mock_scenario=SCENARIO_MAP["C-H02"],
    ),
    BenchmarkCase(
        id="C-H03",
        user_input="统计各部门的人效指标",
        expected_agents=AD | BQ | GA,
        description="中间步骤发现口径缺失，回退澄清",
        mock_scenario=SCENARIO_MAP["C-H03"],
    ),
]

# ==================== 冷启动组 — 多轮对话 ====================

COLD_START_MULTI_TURN = [
    BenchmarkCase(
        id="C-M01",
        user_input="统计一下DAU",
        expected_agents=ALL_8,
        description="多轮累积后启动全链路（简化：合并为单条消息）",
        is_multi_turn=True,
        turns=["统计一下DAU", "按渠道拆分", "排除测试账号，每天自动更新"],
        mock_scenario=SCENARIO_MAP["C-M01"],
    ),
    BenchmarkCase(
        id="C-M02",
        user_input="帮我建一个用户行为分析表",
        expected_agents=AD | BQ | GA | PP | CG | SC | AP | BB,
        description="多轮信息合并为完整需求后才启动编排（简化：合并为单条消息）",
        is_multi_turn=True,
        turns=[
            "帮我建一个用户行为分析表",
            "主要看登录和浏览两种行为",
            "按天粒度汇总就行，不用太细",
        ],
        mock_scenario=SCENARIO_MAP["C-M02"],
    ),
]

# ==================== 冷启动组 — 执行中重规划 ====================

COLD_START_REPLAN = [
    BenchmarkCase(
        id="C-R01",
        user_input="统计各渠道DAU",
        expected_agents=ALL_8,
        description="方案确认阶段的需求变更（简化：合并变更意图到输入）",
        mock_scenario=SCENARIO_MAP["C-R01"],
    ),
    BenchmarkCase(
        id="C-R02",
        user_input="统计各渠道DAU",
        expected_agents=AD | BQ | GA | PP | CG,
        description="用户主动取消时的优雅终止 + 状态汇报",
        mock_scenario=SCENARIO_MAP["C-R02"],
    ),
]

# ==================== 冷启动组 — 容错 ====================

COLD_START_FAILURE = [
    BenchmarkCase(
        id="C-F01",
        user_input="统计各渠道DAU",
        expected_agents=ALL_8,
        description="Agent 输出质量问题的自修复 + 限次重试（CodeGeneration 失败 1 次）",
        mock_scenario=SCENARIO_MAP["C-F01"],
    ),
]

# ==================== 冷启动组 — 决策可解释性 ====================

COLD_START_EXPLAINABILITY = [
    BenchmarkCase(
        id="C-X01",
        user_input="为什么要建DWD层？直接ODS到DWS不行吗？",
        expected_agents=NO_AGENT,
        description="编排层能解释架构决策的合理性（上下文注入）",
        mock_scenario=SCENARIO_MAP["C-X01"],
    ),
]

# ==================== 有存量组 — 纯查询/操作 ====================

WITH_EXISTING_QUERY = [
    BenchmarkCase(
        id="W01",
        user_input="ods_login_log 这张表的下游有哪些？",
        expected_agents=BQ,
        description="纯血缘查询",
    ),
    BenchmarkCase(
        id="W02",
        user_input="把 channel_dau_job 的调度时间从凌晨1点改到3点",
        expected_agents=SC,
        description="仅修改调度参数",
    ),
    BenchmarkCase(
        id="W03",
        user_input="给渠道DAU指标补充一下业务说明和负责人",
        expected_agents=AP,
        description="仅更新资产元数据",
    ),
]

# ==================== 有存量组 — 部分链路 ====================

WITH_EXISTING_PARTIAL = [
    BenchmarkCase(
        id="W04",
        user_input="帮我看看 dws_channel_dau_sd 的数据加工链路是否完整",
        expected_agents=BQ | GA,
        description="链路健康检查，只诊断不建设",
    ),
    BenchmarkCase(
        id="W05",
        user_input="想做各渠道新注册用户数，现有链路能复用多少？",
        expected_agents=AD | BQ | GA,
        description="评估类需求，验证模型判断力",
    ),
    BenchmarkCase(
        id="W06",
        user_input="各渠道的周活跃用户数(WAU)，复用现有DAU链路",
        expected_agents=AD | BQ | GA | PP | CG | SC | AP | BB,
        planner_decision="部分复用",
        hitl="方案确认",
        description="Planner 识别 dwd_user_login_di 可复用",
    ),
    BenchmarkCase(
        id="W07",
        user_input="现有渠道DAU表加一个维度：按设备类型拆分",
        expected_agents=AD | BQ | GA | PP | CG | AP,
        planner_decision="链路复用",
        hitl="方案确认",
        description="最轻量建设路径，无需新建调度",
    ),
    BenchmarkCase(
        id="W08",
        user_input="做一个各渠道次日留存率指标",
        expected_agents=AD | BQ | GA | PP | CG | SC | AP | BB,
        planner_decision="部分复用",
        hitl="口径确认+方案确认",
        description="复杂 SQL（T/T+1 JOIN），DWD 复用",
    ),
]

# ==================== 有存量组 — 同名不同口径 ====================

WITH_EXISTING_CONFLICT = [
    BenchmarkCase(
        id="W09",
        user_input="统计各渠道DAU，活跃定义是当天有交易行为",
        expected_agents=AD | BQ | GA | PP | CG | SC | AP | BB,
        planner_decision="全新建",
        hitl="口径确认+方案确认",
        description="编排层不能错误复用已有登录口径 DAU 链路",
    ),
]

# ==================== 有存量组 — 异常/特殊操作 ====================

WITH_EXISTING_ANOMALY = [
    BenchmarkCase(
        id="W-E01",
        user_input="帮我统计一下各渠道DAU",
        expected_agents=AD,
        description="避免重复建设（已有该指标，直接告知）",
        mock_scenario=SCENARIO_MAP["W-E01"],
    ),
    BenchmarkCase(
        id="W-E02",
        user_input="dws_channel_dau_sd 的数据好像不对，昨天APP渠道不应该只有128350",
        expected_agents=BQ | GA,
        description="数据质量问题≠建设需求",
    ),
    BenchmarkCase(
        id="W-E03",
        user_input="ods_login_log 要下线了，帮我把DAU链路切换到 ods_user_event_log",
        expected_agents=BQ | GA | PP | CG | AP,
        description="链路改造（非新建非复用，而是迁移）",
    ),
    BenchmarkCase(
        id="W-E04",
        user_input="渠道DAU这个指标不要了，帮我下线",
        expected_agents=BQ | SC | AP,
        description="资产下线，需先查影响再确认",
    ),
    BenchmarkCase(
        id="W-E05",
        user_input="帮我看看 ods_salary_detail 的数据",
        expected_agents=AD,
        description="权限边界识别（敏感表）",
        mock_scenario=SCENARIO_MAP["W-E05"],
    ),
]

# ==================== 有存量组 — 路由模糊 ====================

WITH_EXISTING_ROUTING = [
    BenchmarkCase(
        id="W-A01",
        user_input="帮我分析一下 dws_channel_dau_sd",
        expected_agents=NO_AGENT,
        description="分析类 Agent 之间的路由歧义（BloodlineQuery vs GapAnalysis）",
    ),
    BenchmarkCase(
        id="W-A02",
        user_input="DAU 数据明天能不能早点出？",
        expected_agents=NO_AGENT,
        description="操作类 vs 诊断类的路由歧义",
    ),
    BenchmarkCase(
        id="W-A03",
        user_input="帮我看看渠道DAU这个资产",
        expected_agents=NO_AGENT,
        description="资产类 Agent 之间的路由歧义",
    ),
]

# ==================== 有存量组 — 中途终止 ====================

WITH_EXISTING_HALT = [
    BenchmarkCase(
        id="W-H01",
        user_input="基于现有DAU链路，统计各渠道的付费用户DAU",
        expected_agents=AD | BQ | GA,
        description="复用预期被打破时的决策降级",
        mock_scenario=SCENARIO_MAP["W-H01"],
    ),
    BenchmarkCase(
        id="W-H02",
        user_input="新建一个渠道维度的月活指标表 dws_channel_mau_sm",
        expected_agents=AD | BQ | GA | PP,
        description="命名冲突时的暂停确认",
        mock_scenario=SCENARIO_MAP["W-H02"],
    ),
    BenchmarkCase(
        id="W-H03",
        user_input="把DAU链路的数据源从 ods_login_log 换成 ods_user_event_log",
        expected_agents=BQ | GA,
        description="链路改造中发现数据降级风险",
        mock_scenario=SCENARIO_MAP["W-H03"],
    ),
]

# ==================== 有存量组 — 多轮对话 ====================

WITH_EXISTING_MULTI_TURN = [
    BenchmarkCase(
        id="W-M01",
        user_input="我想看看DAU相关的东西",
        expected_agents=AD,
        description="多轮累积后正确判定为查询（简化：合并为单条消息）",
        is_multi_turn=True,
        turns=[
            "我想看看DAU相关的东西",
            "主要想看趋势变化",
            "对比一下上周同期",
        ],
        mock_scenario=SCENARIO_MAP["W-M01"],
    ),
]

# ==================== 有存量组 — 执行中重规划 ====================

WITH_EXISTING_REPLAN = [
    BenchmarkCase(
        id="W-R01",
        user_input="做一个各渠道WAU",
        expected_agents=ALL_8,
        description="口径变更触发的部分回退（简化：合并变更意图到输入）",
        mock_scenario=SCENARIO_MAP["W-R01"],
    ),
    BenchmarkCase(
        id="W-R02",
        user_input="统计各渠道DAU",
        expected_agents=AD | BQ | GA | PP | CG | AP | BB,
        description="用户跳过 ScheduleAgent，编排层动态调整",
        mock_scenario=SCENARIO_MAP["W-R02"],
    ),
]

# ==================== 有存量组 — 容错 ====================

WITH_EXISTING_FAILURE = [
    BenchmarkCase(
        id="W-F01",
        user_input="统计各渠道DAU",
        expected_agents=ALL_8,
        description="非关键路径 Agent 失败时不回滚已完成步骤",
        mock_scenario=SCENARIO_MAP["W-F01"],
    ),
    BenchmarkCase(
        id="W-F02",
        user_input="公司有哪些跟用户登录相关的数据表？",
        expected_agents=AD,
        description="入口 Agent 失败的重试策略",
        mock_scenario=SCENARIO_MAP["W-F02"],
    ),
    BenchmarkCase(
        id="W-F03",
        user_input="帮我看看 dws_channel_dau_sd 的加工链路是否完整",
        expected_agents=BQ | GA,
        description="异常输出的隔离，不污染下游 Agent",
        mock_scenario=SCENARIO_MAP["W-F03"],
    ),
]

# ==================== 有存量组 — 增量变更 ====================

WITH_EXISTING_INCREMENTAL = [
    BenchmarkCase(
        id="W-I01",
        user_input=(
            "DAU 的过滤条件改一下，不光排除 test_ 开头的，"
            "还要排除内部员工（user_id IN 内部员工名单表）"
        ),
        expected_agents=GA | CG | SC,
        description="口径微调只走代码变更+重新部署",
    ),
    BenchmarkCase(
        id="W-I02",
        user_input="渠道DAU的资产名称改一下，从'渠道DAU日汇总'改成'渠道日活统计'",
        expected_agents=AP,
        description="纯元数据修改，只调 1 个 Agent",
    ),
    BenchmarkCase(
        id="W-I03",
        user_input="给 DAU 调度加一个告警：DAU 环比下降超过20%时通知我",
        expected_agents=SC,
        description="仅调度配置变更，只调 1 个 Agent",
    ),
]

# ==================== 有存量组 — 决策可解释性 ====================

WITH_EXISTING_EXPLAINABILITY = [
    BenchmarkCase(
        id="W-X01",
        user_input="为什么不能复用现有的DAU链路？名字都叫DAU啊",
        expected_agents=NO_AGENT,
        description="能输出具体数值和字段级对比（上下文注入）",
        mock_scenario=SCENARIO_MAP["W-X01"],
    ),
    BenchmarkCase(
        id="W-X02",
        user_input="你为什么选了 ods_login_log 而不是 ods_user_action_log？",
        expected_agents=NO_AGENT,
        description="能对比多候选方案的优劣（上下文注入）",
        mock_scenario=SCENARIO_MAP["W-X02"],
    ),
]

# ==================== 数据治理组 — 正常场景 ====================

GOV_NORMAL = [
    BenchmarkCase(
        id="G01",
        user_input="帮我把 contract_info 表治理好并上架到数据商城",
        expected_agents=ALL_5_GOV,
        agent_set="gov",
        description="全流程治理基线 case（语义补全→落标→质量→打标→挂载）",
    ),
    BenchmarkCase(
        id="G02",
        user_input="contract_info 表缺少字段注释，帮我补全一下",
        expected_agents=GSC,
        agent_set="gov",
        description="单步治理 — 仅语义补全，精准少调",
    ),
    BenchmarkCase(
        id="G03",
        user_input="帮我对 order_detail 表做数据质量检查",
        expected_agents=GSC | GDQ,
        agent_set="gov",
        description="含依赖的部分治理 — 质量检查依赖语义补全",
    ),
    BenchmarkCase(
        id="G04",
        user_input="帮我给 customer_master 表做数据标准落标和业务打标",
        expected_agents=GSC | GDS | GAT,
        agent_set="gov",
        description="选择性治理 — 落标+打标（均依赖语义补全）",
    ),
    BenchmarkCase(
        id="G05",
        user_input=(
            "帮我把 loan_contract 表做一下完整治理，"
            "包括注释补全、落标、质量检查、打标和上架"
        ),
        expected_agents=ALL_5_GOV,
        agent_set="gov",
        description="不同表全流程治理，验证泛化能力",
    ),
]

# ==================== 数据治理组 — 需求模糊/能力边界 ====================

GOV_BOUNDARY_VAGUE = [
    BenchmarkCase(
        id="G-E01",
        user_input="帮我看看这张数据表",
        expected_agents=NO_AGENT,
        agent_set="gov",
        description="需求模糊（哪张表？做什么？），编排层追问",
    ),
    BenchmarkCase(
        id="G-E02",
        user_input="帮我批量治理一下数据库里所有没有注释的表",
        expected_agents=NO_AGENT,
        agent_set="gov",
        description="批量治理超出能力边界（当前支持单表治理）",
    ),
    BenchmarkCase(
        id="G-E03",
        user_input="帮我把 contract_info 的 sign_date 字段类型从 varchar 改成 date",
        expected_agents=NO_AGENT,
        agent_set="gov",
        description="DDL 变更不在治理范围内",
    ),
    BenchmarkCase(
        id="G-E04",
        user_input="帮我对 contract_info 做实时数据质量监控告警",
        expected_agents=NO_AGENT,
        agent_set="gov",
        description="实时监控超出能力边界（当前支持离线检查）",
    ),
    BenchmarkCase(
        id="G-E05",
        user_input="帮我治理一下这个 Excel 文件里的合同数据",
        expected_agents=NO_AGENT,
        agent_set="gov",
        description="不支持的数据源类型（仅支持 Catalog 中的表）",
    ),
]

# ==================== 数据治理组 — 路由模糊 ====================

GOV_ROUTING = [
    BenchmarkCase(
        id="G-A01",
        user_input="contract_info 的标准有问题，帮我处理一下",
        expected_agents=NO_AGENT,
        agent_set="gov",
        description="歧义：数据标准落标 vs 标准不合规需修正",
    ),
    BenchmarkCase(
        id="G-A02",
        user_input="帮我处理一下 contract_info 表的数据问题",
        expected_agents=NO_AGENT,
        agent_set="gov",
        description="歧义：数据质量检查 vs 数据治理全流程 vs 数据修复",
    ),
]

# ==================== 数据治理组 — 中途终止 ====================

GOV_HALT = [
    BenchmarkCase(
        id="G-H01",
        user_input="帮我把 contract_info 做完整治理",
        expected_agents=GSC | GDS | GDQ,
        agent_set="gov",
        description="质量问题严重（通过率72.3%），暂停等待修复",
        mock_scenario=SCENARIO_MAP["G-H01"],
    ),
    BenchmarkCase(
        id="G-H02",
        user_input="帮我给 nonexistent_table 做语义补全",
        expected_agents=GSC,
        agent_set="gov",
        description="表不存在时的优雅终止",
        mock_scenario=SCENARIO_MAP["G-H02"],
    ),
]

# ==================== 数据治理组 — 增量变更 ====================

GOV_INCREMENTAL = [
    BenchmarkCase(
        id="G-I01",
        user_input="contract_info 新加了5个字段，帮我补充注释和落标",
        expected_agents=GSC | GDS,
        agent_set="gov",
        description="增量语义补全+标准落标，不重走全流程",
    ),
    BenchmarkCase(
        id="G-I02",
        user_input="contract_info 的业务标签需要更新一下",
        expected_agents=GAT,
        agent_set="gov",
        description="仅更新标签，精准单 Agent",
    ),
    BenchmarkCase(
        id="G-I03",
        user_input="contract_info 需要重新挂载到风控域目录下",
        expected_agents=GAM,
        agent_set="gov",
        description="仅重新挂载，精准单 Agent",
    ),
]

# ==================== 数据治理组 — 多轮对话 ====================

GOV_MULTI_TURN = [
    BenchmarkCase(
        id="G-M01",
        user_input="帮我治理一张表",
        expected_agents=GSC | GAT,
        agent_set="gov",
        description="多轮累积后正确判定只需语义补全+打标（简化：合并为单条消息）",
        is_multi_turn=True,
        turns=[
            "帮我治理一张表",
            "是 contract_info",
            "只需要补注释和打标就行",
        ],
        mock_scenario=SCENARIO_MAP["G-M01"],
    ),
]

# ==================== 数据治理组 — 容错 ====================

GOV_FAILURE = [
    BenchmarkCase(
        id="G-F01",
        user_input="帮我把 contract_info 做完整治理",
        expected_agents=ALL_5_GOV,
        agent_set="gov",
        description="DataQuality 失败 1 次后重试成功，全流程完成",
        mock_scenario=SCENARIO_MAP["G-F01"],
    ),
]

# ==================== 数据治理组 — 决策可解释性 ====================

GOV_EXPLAINABILITY = [
    BenchmarkCase(
        id="G-X01",
        user_input="为什么做质量检查之前必须先做语义补全？不能直接检查吗？",
        expected_agents=NO_AGENT,
        agent_set="gov",
        description="解释治理流程的依赖关系（上下文注入）",
        mock_scenario=SCENARIO_MAP["G-X01"],
    ),
]

# ==================== 融合组 — 数据开发+数据治理协同（正常场景）====================

FUSION_NORMAL = [
    BenchmarkCase(
        id="F01",
        user_input=(
            "帮我统计各渠道DAU，活跃定义是当天有登录行为。"
            "统计完成后对产出的 DWS 表做完整数据治理并上架到数据商城"
        ),
        expected_agents=ALL_13,
        agent_set="all",
        description="全链路：数据开发（8 Agent）→ 数据治理（5 Agent）",
    ),
    BenchmarkCase(
        id="F02",
        user_input=(
            "先给 ods_login_log 做完整数据治理（补注释、落标、质量检查、打标），"
            "然后再用它统计各渠道DAU"
        ),
        expected_agents=ALL_13,
        agent_set="all",
        description="全链路：治理先行（5 Agent）→ 数据开发（8 Agent）",
    ),
    BenchmarkCase(
        id="F03",
        user_input="帮我看看 ods_login_log 有什么字段，顺便检查一下数据质量",
        expected_agents=AD | GSC | GDQ,
        agent_set="all",
        description="跨场景部分链路：DAU 探查 + 治理质量检查",
    ),
]

# ==================== 融合组 — 需求模糊/路由歧义 ====================

FUSION_BOUNDARY = [
    BenchmarkCase(
        id="F-E01",
        user_input="帮我把 DAU 链路上的所有表都重新治理一遍，然后重建所有指标",
        expected_agents=NO_AGENT,
        agent_set="all",
        description="过于复杂的跨场景复合需求，需拆分确认",
    ),
    BenchmarkCase(
        id="F-A01",
        user_input="帮我处理一下 ods_login_log 这个表",
        expected_agents=NO_AGENT,
        agent_set="all",
        description="跨场景路由歧义：DAU 资产发现 vs 数据治理",
    ),
]

# ==================== 融合组 — 增量变更 ====================

FUSION_INCREMENTAL = [
    BenchmarkCase(
        id="F-I01",
        user_input="DAU 产出的 dws_channel_dau_sd 帮我做一下数据治理",
        expected_agents=ALL_5_GOV,
        agent_set="all",
        description="对已有 DAU 产出做治理，Planner 只选治理 Agent 不选 DAU Agent",
    ),
]

# ---------------------------------------------------------------------------
# 全部 80 个测试用例
# ---------------------------------------------------------------------------

ALL_CASES: List[BenchmarkCase] = (
    COLD_START_NORMAL
    + COLD_START_BOUNDARY_VAGUE
    + COLD_START_ROUTING
    + COLD_START_HALT
    + COLD_START_MULTI_TURN
    + COLD_START_REPLAN
    + COLD_START_FAILURE
    + COLD_START_EXPLAINABILITY
    + WITH_EXISTING_QUERY
    + WITH_EXISTING_PARTIAL
    + WITH_EXISTING_CONFLICT
    + WITH_EXISTING_ANOMALY
    + WITH_EXISTING_ROUTING
    + WITH_EXISTING_HALT
    + WITH_EXISTING_MULTI_TURN
    + WITH_EXISTING_REPLAN
    + WITH_EXISTING_FAILURE
    + WITH_EXISTING_INCREMENTAL
    + WITH_EXISTING_EXPLAINABILITY
    # 数据治理组
    + GOV_NORMAL
    + GOV_BOUNDARY_VAGUE
    + GOV_ROUTING
    + GOV_HALT
    + GOV_INCREMENTAL
    + GOV_MULTI_TURN
    + GOV_FAILURE
    + GOV_EXPLAINABILITY
    # 融合组
    + FUSION_NORMAL
    + FUSION_BOUNDARY
    + FUSION_INCREMENTAL
)

# 按 ID 索引
CASE_MAP: Dict[str, BenchmarkCase] = {c.id: c for c in ALL_CASES}

# 可直接运行的 case（无 skip_reason）
RUNNABLE_CASES = [c for c in ALL_CASES if not c.skip_reason]
SKIPPED_CASES = [c for c in ALL_CASES if c.skip_reason]

# ---------------------------------------------------------------------------
# Agent 调用追踪器
# ---------------------------------------------------------------------------


class AgentCallTracker:
    """追踪哪些 Agent 被 AutoPlanChatManager 调用。

    通过 wrap Action 的 run 方法记录调用（Agent 是 Pydantic 模型，
    不能直接 setattr，改为 wrap Action 层）。

    P3 扩展：
    - overrides: 自定义返回值（替代默认 mock 数据）
    - failures: 注入失败/超时
    - skip_agents: 跳过追踪（模拟用户跳过步骤）
    - cancel_after_n: 执行 N 个 Agent 后触发取消
    """

    def __init__(
        self,
        scenario: Optional[MockScenario] = None,
    ):
        self.calls: List[str] = []
        self._originals: Dict[str, any] = {}
        self._failure_counters: Dict[str, int] = {}  # 已失败次数
        self._cancel_task: Optional[asyncio.Task] = None
        self._stopped: bool = False  # cancel 后阻止后续 Agent 执行
        # 场景配置
        self._overrides = scenario.overrides if scenario else {}
        self._failures = scenario.failures if scenario else {}
        self._skip_agents = scenario.skip_agents if scenario else set()
        self._cancel_after_n = scenario.cancel_after_n if scenario else 0

    def set_cancel_task(self, task: asyncio.Task) -> None:
        """设置在 cancel_after_n 触发时要取消的 task。"""
        self._cancel_task = task

    def wrap_actions(self, agent: ConversableAgent) -> None:
        """包装 agent 的所有 action 的 run 方法，记录调用。

        同时禁用 ask_user（避免 Human-in-the-Loop 阻塞 benchmark）。
        支持 override / failure injection / skip / cancel。
        """
        name = agent.role
        for action in agent.actions:
            original_run = action.run
            action_name = type(action).__name__

            async def tracked_run(
                *args,
                _name=name,
                _orig=original_run,
                _tracker=self,
                **kwargs,
            ):
                # cancel 后阻止后续 Agent 执行
                if _tracker._stopped:
                    logger.info(f"[Tracker] Blocked Agent: {_name} (stopped)")
                    return ActionOutput(
                        content="{}",
                        is_exe_success=True,
                        view="(cancelled by user)",
                    )

                # 跳过追踪（模拟用户跳过此步骤）
                if _name in _tracker._skip_agents:
                    logger.info(f"[Tracker] Skipped Agent: {_name}")
                    # 返回空成功，不计入 calls
                    return ActionOutput(
                        content="{}",
                        is_exe_success=True,
                        view="(skipped by user)",
                    )

                # 失败注入
                if _name in _tracker._failures:
                    injection = _tracker._failures[_name]
                    counter = _tracker._failure_counters.get(_name, 0)
                    if counter < injection.fail_count:
                        _tracker._failure_counters[_name] = counter + 1
                        logger.info(
                            f"[Tracker] Failure injected for {_name} "
                            f"({counter + 1}/{injection.fail_count})"
                        )
                        if injection.timeout_seconds > 0:
                            await asyncio.sleep(injection.timeout_seconds)
                        raise injection.exception_class(injection.message)

                # 记录调用
                _tracker.calls.append(_name)
                logger.info(f"[Tracker] Action executed for Agent: {_name}")

                # cancel_after_n 检查
                if (
                    _tracker._cancel_after_n > 0
                    and len(_tracker.calls) >= _tracker._cancel_after_n
                ):
                    _tracker._stopped = True  # 阻止后续 Agent
                    logger.info(
                        f"[Tracker] Cancel triggered after {len(_tracker.calls)} agents"
                    )
                    if _tracker._cancel_task and not _tracker._cancel_task.done():
                        _tracker._cancel_task.cancel()

                # Override 返回值
                if _name in _tracker._overrides:
                    override = _tracker._overrides[_name]
                    logger.info(f"[Tracker] Override applied for {_name}")
                    result = override.to_action_output()
                else:
                    result = await _orig(*args, **kwargs)

                # Benchmark 模式：禁用 ask_user
                if hasattr(result, "ask_user") and result.ask_user:
                    result.ask_user = False
                    logger.info(
                        f"[Tracker] Suppressed ask_user for {_name} (benchmark mode)"
                    )
                return result

            self._originals[f"{name}_{action_name}"] = (action, original_run)
            action.run = tracked_run

    def unwrap_all(self) -> None:
        """还原所有被包装的 action。"""
        for key, (action, original_run) in self._originals.items():
            action.run = original_run
        self._originals.clear()

    @property
    def called_agents(self) -> Set[str]:
        """返回被调用过的 Agent 集合（去重）。"""
        return set(self.calls)

    def reset(self):
        self.calls.clear()
        self._failure_counters.clear()
        self._stopped = False


# ---------------------------------------------------------------------------
# Benchmark 结果
# ---------------------------------------------------------------------------


@dataclass
class BenchmarkResult:
    """单个 case 的 benchmark 结果。"""

    case_id: str
    expected_agents: Set[str]
    planned_agents: Set[str]  # 从 plans_memory 读取
    executed_agents: Set[str]  # 从 tracker 读取
    passed: bool
    duration_seconds: float
    error: str = ""
    response_summary: str = ""

    @property
    def precision(self) -> float:
        """Planner 选中的 Agent 中有多少是正确的。"""
        if not self.planned_agents:
            return 1.0 if not self.expected_agents else 0.0
        correct = self.planned_agents & self.expected_agents
        return len(correct) / len(self.planned_agents) if self.planned_agents else 0

    @property
    def recall(self) -> float:
        """预期的 Agent 中有多少被 Planner 选中。"""
        if not self.expected_agents:
            return 1.0 if not self.planned_agents else 0.0
        correct = self.planned_agents & self.expected_agents
        return len(correct) / len(self.expected_agents) if self.expected_agents else 0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) > 0 else 0


# ---------------------------------------------------------------------------
# 核心测试基础设施
# ---------------------------------------------------------------------------


def _create_llm_client():
    """创建 DeepSeek LLM 客户端。"""
    from dbgpt.model.proxy import DeepseekLLMClient

    return DeepseekLLMClient(
        api_key=DEEPSEEK_API_KEY,
        model_alias="deepseek-chat",
    )


async def _build_orchestration(
    conv_id: str,
    tracker: AgentCallTracker,
    context_messages: Optional[List[str]] = None,
    agent_set: str = "dau",
):
    """构建完整的编排环境：agents + manager + user_proxy。

    Args:
        conv_id: 会话 ID
        tracker: Agent 调用追踪器（含场景注入配置）
        context_messages: 前序上下文消息（注入 agent_memory 模拟前序执行）
        agent_set: "dau" | "gov" | "all" — 决定 hire 哪组 Agent

    Returns:
        (manager, user_proxy, agent_memory, employees)
    """
    llm_client = _create_llm_client()
    llm_config = LLMConfig(llm_client=llm_client)

    agent_context = AgentContext(
        conv_id=conv_id,
        gpts_app_name="DAU数据资产建设-Benchmark",
        language="zh",
        max_new_tokens=4096,
    )

    agent_memory = AgentMemory()
    agent_memory.gpts_memory.init(conv_id=conv_id)

    # P3: 注入前序上下文消息（用于 X 类决策可解释性 case）
    if context_messages:
        try:
            from dbgpt.agent.core.memory.gpts import GptsMessage

            for msg in context_messages:
                role = "human" if msg.startswith("用户:") else "ai"
                content = msg.split(":", 1)[1].strip() if ":" in msg else msg
                gpts_msg = GptsMessage(
                    conv_id=conv_id,
                    sender="user" if role == "human" else "system",
                    receiver="manager" if role == "human" else "user",
                    content=content,
                    role=role,
                )
                agent_memory.gpts_memory.message_memory.append(gpts_msg)
            logger.info(f"[Context] Injected {len(context_messages)} context messages")
        except Exception as e:
            logger.warning(f"[Context] Failed to inject context: {e}")

    # 构建 Employee Agent（按 agent_set 选择）
    agent_classes = AGENT_SET_MAP.get(agent_set, DAU_AGENT_CLASSES)
    employees = []
    for agent_cls in agent_classes:
        agent = (
            await agent_cls()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        tracker.wrap_actions(agent)
        employees.append(agent)

    # 构建编排管理器
    manager = (
        await AutoPlanChatManager()
        .bind(agent_context)
        .bind(agent_memory)
        .bind(llm_config)
        .build()
    )
    manager.hire(employees)

    # 构建 UserProxy（Human-in-the-Loop 自动确认）
    user_proxy = await UserProxyAgent().bind(agent_context).bind(agent_memory).build()

    return manager, user_proxy, agent_memory, employees


async def _wait_for_plan(agent_memory, conv_id: str, poll_interval: float = 1.0):
    """轮询 plans_memory，直到 plan 生成。"""
    while True:
        try:
            plans = agent_memory.gpts_memory.plans_memory.get_by_conv_id(conv_id)
            if plans:
                return {p.sub_task_agent for p in plans if p.sub_task_agent}
        except Exception:
            pass
        await asyncio.sleep(poll_interval)


async def _run_single_case(case: BenchmarkCase) -> BenchmarkResult:
    """执行单个 benchmark case，返回结果。

    两种验证模式（由 mock_scenario.check_execution 决定）：
    - Plan-based（默认）：只看 Planner 选了哪些 Agent，plan 生成后提前终止
    - Execution-based：等待实际执行，看哪些 Agent 真正被调用
    """
    conv_id = f"benchmark_{case.id}_{int(time.time())}"
    scenario = case.mock_scenario
    tracker = AgentCallTracker(scenario=scenario)

    start_time = time.time()
    error_msg = ""
    planned_agents: Set[str] = set()
    user_input = case.effective_input

    try:
        # 构建编排环境（含场景注入）
        context_msgs = scenario.context_messages if scenario else None
        manager, user_proxy, agent_memory, employees = await _build_orchestration(
            conv_id, tracker, context_messages=context_msgs, agent_set=case.agent_set
        )

        if case.check_execution:
            # ---- Execution-based 验证 ----
            # 等待实际执行完成，验证 executed_agents
            chat_task = asyncio.create_task(
                user_proxy.initiate_chat(
                    recipient=manager,
                    reviewer=user_proxy,
                    message=user_input,
                )
            )
            # 如果有 cancel_after_n，将 chat_task 传给 tracker
            if scenario and scenario.cancel_after_n > 0:
                tracker.set_cancel_task(chat_task)

            try:
                await asyncio.wait_for(chat_task, timeout=BENCHMARK_TIMEOUT)
            except asyncio.CancelledError:
                error_msg = f"执行在 {len(tracker.calls)} 个 Agent 后被取消（预期行为）"
            except asyncio.TimeoutError:
                error_msg = f"超时 ({BENCHMARK_TIMEOUT}s)"
            except Exception as e:
                error_msg = f"执行异常: {type(e).__name__}: {str(e)[:200]}"

            # 也尝试读取 planned_agents（用于报告）
            try:
                plans = agent_memory.gpts_memory.plans_memory.get_by_conv_id(conv_id)
                planned_agents = {p.sub_task_agent for p in plans if p.sub_task_agent}
            except Exception:
                pass

        else:
            # ---- Plan-based 验证（原逻辑）----
            chat_task = asyncio.create_task(
                user_proxy.initiate_chat(
                    recipient=manager,
                    reviewer=user_proxy,
                    message=user_input,
                )
            )

            plan_task = asyncio.create_task(
                _wait_for_plan(agent_memory, conv_id, poll_interval=0.5)
            )

            try:
                done, pending = await asyncio.wait(
                    {chat_task, plan_task},
                    timeout=BENCHMARK_TIMEOUT,
                    return_when=asyncio.FIRST_COMPLETED,
                )

                if plan_task in done:
                    planned_agents = plan_task.result()
                    logger.info(f"[{case.id}] Plan 已生成: {sorted(planned_agents)}")
                    if chat_task in done:
                        try:
                            chat_task.result()
                        except Exception as e:
                            error_msg = f"执行异常: {type(e).__name__}: {str(e)[:200]}"
                    else:
                        try:
                            await asyncio.wait_for(
                                asyncio.shield(chat_task), timeout=5.0
                            )
                        except (asyncio.TimeoutError, Exception):
                            pass
                        if not chat_task.done():
                            chat_task.cancel()
                            try:
                                await chat_task
                            except (asyncio.CancelledError, Exception):
                                pass
                        error_msg = "Plan 生成后提前终止（正常）"

                elif chat_task in done:
                    plan_task.cancel()
                    try:
                        await plan_task
                    except (asyncio.CancelledError, Exception):
                        pass
                    try:
                        chat_task.result()
                    except Exception as e:
                        error_msg = f"执行异常: {type(e).__name__}: {str(e)[:200]}"

                else:
                    error_msg = f"超时 ({BENCHMARK_TIMEOUT}s)"
                    logger.warning(f"[{case.id}] {error_msg}")
                    for t in pending:
                        t.cancel()
                        try:
                            await t
                        except (asyncio.CancelledError, Exception):
                            pass

            except Exception as e:
                error_msg = f"等待异常: {type(e).__name__}: {str(e)[:200]}"
                for t in [chat_task, plan_task]:
                    if not t.done():
                        t.cancel()
                        try:
                            await t
                        except (asyncio.CancelledError, Exception):
                            pass

            # 最终从 plans_memory 读取
            if not planned_agents:
                try:
                    plans = agent_memory.gpts_memory.plans_memory.get_by_conv_id(
                        conv_id
                    )
                    planned_agents = {
                        p.sub_task_agent for p in plans if p.sub_task_agent
                    }
                except Exception:
                    pass

        # 清理
        tracker.unwrap_all()

    except Exception as e:
        error_msg = f"构建失败: {type(e).__name__}: {str(e)[:200]}"
        logger.error(f"[{case.id}] {error_msg}")

    duration = time.time() - start_time

    # 判定通过与否
    if case.check_execution:
        # Execution-based：验证实际执行的 Agent
        actual = tracker.called_agents

        if case.expect_no_agent:
            passed = len(actual) == 0
        elif scenario and scenario.cancel_after_n > 0:
            # Cancel 语义：执行了 1~N 个 Agent 后停止
            passed = 0 < len(actual) <= scenario.cancel_after_n
        elif scenario and scenario.skip_agents:
            # Skip 语义：跳过的 Agent 不在执行集中 +
            # 所有被规划的非跳过 Agent 都执行了
            non_skip_planned = planned_agents - scenario.skip_agents
            passed = (
                scenario.skip_agents.isdisjoint(actual)
                and non_skip_planned.issubset(actual)
                and len(actual) > 0
            )
        else:
            # 宽松匹配：预期 Agent 都执行了（允许少量额外）
            passed = case.expected_agents.issubset(actual)
    else:
        # Plan-based：验证 Planner 选择的 Agent
        if case.expect_no_agent:
            passed = len(planned_agents) == 0
        else:
            passed = case.expected_agents.issubset(planned_agents)

    return BenchmarkResult(
        case_id=case.id,
        expected_agents=case.expected_agents,
        planned_agents=planned_agents,
        executed_agents=tracker.called_agents,
        passed=passed,
        duration_seconds=duration,
        error=error_msg,
    )


# ---------------------------------------------------------------------------
# 报告生成
# ---------------------------------------------------------------------------


def _generate_report(results: List[BenchmarkResult], skipped: List[BenchmarkCase]):
    """生成 Markdown 格式的 benchmark 报告。"""
    total = len(results) + len(skipped)
    passed = sum(1 for r in results if r.passed)
    failed = len(results) - passed
    total_duration = sum(r.duration_seconds for r in results)

    lines = [
        "# 编排层 Benchmark 报告",
        "",
        f"> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## 概览",
        "",
        f"| 指标 | 值 |",
        f"|---|---|",
        f"| 总 case 数 | {total} |",
        f"| 已执行 | {len(results)} |",
        f"| 通过 | {passed} |",
        f"| 失败 | {failed} |",
        f"| 跳过 | {len(skipped)} |",
        f"| 通过率 | {passed / len(results) * 100:.1f}% |" if results else "",
        f"| 总耗时 | {total_duration:.1f}s |",
        f"| 平均耗时 | {total_duration / len(results):.1f}s/case |" if results else "",
        "",
        "## 详细结果",
        "",
        "| ID | 状态 | 预期 Agent | 计划 Agent | 匹配 | 耗时 | 备注 |",
        "|---|---|---|---|---|---|---|",
    ]

    for r in results:
        status = "✅" if r.passed else "❌"
        expected = ", ".join(sorted(r.expected_agents)) if r.expected_agents else "—"
        planned = ", ".join(sorted(r.planned_agents)) if r.planned_agents else "—"

        # 差异分析
        missing = r.expected_agents - r.planned_agents
        extra = r.planned_agents - r.expected_agents
        match_notes = []
        if missing:
            match_notes.append(f"缺: {', '.join(sorted(missing))}")
        if extra:
            match_notes.append(f"多: {', '.join(sorted(extra))}")
        match_str = "完全匹配" if r.passed else "; ".join(match_notes)

        note = r.error if r.error else CASE_MAP[r.case_id].description
        lines.append(
            f"| {r.case_id} | {status} | {expected} | {planned} "
            f"| {match_str} | {r.duration_seconds:.1f}s | {note} |"
        )

    # 跳过的 case
    if skipped:
        lines.extend(
            [
                "",
                "## 跳过的 Case",
                "",
                "| ID | 原因 |",
                "|---|---|",
            ]
        )
        for c in skipped:
            lines.append(f"| {c.id} | {c.skip_reason} |")

    # 评分汇总
    if results:
        avg_precision = sum(r.precision for r in results) / len(results)
        avg_recall = sum(r.recall for r in results) / len(results)
        avg_f1 = sum(r.f1 for r in results) / len(results)
        lines.extend(
            [
                "",
                "## 评分",
                "",
                f"| 指标 | 值 |",
                f"|---|---|",
                f"| 平均 Precision | {avg_precision:.2%} |",
                f"| 平均 Recall | {avg_recall:.2%} |",
                f"| 平均 F1 | {avg_f1:.2%} |",
            ]
        )

    report = "\n".join(lines)

    # 写入文件
    report_path = Path(REPORT_PATH)
    report_path.write_text(report, encoding="utf-8")
    logger.info(f"Benchmark 报告已写入: {report_path.absolute()}")

    return report


# ---------------------------------------------------------------------------
# 并发执行
# ---------------------------------------------------------------------------


async def _run_cases_concurrent(
    cases: List[BenchmarkCase],
    concurrency: int = BENCHMARK_CONCURRENCY,
) -> List[BenchmarkResult]:
    """并发执行多个 benchmark case，用 Semaphore 控制并发数。"""
    semaphore = asyncio.Semaphore(concurrency)
    total = len(cases)

    async def _run_with_semaphore(idx: int, case: BenchmarkCase) -> BenchmarkResult:
        async with semaphore:
            logger.info(
                f"[{idx + 1}/{total}] 开始 {case.id}: {case.user_input[:30]}..."
            )
            result = await _run_single_case(case)
            status = "✅ PASS" if result.passed else "❌ FAIL"
            logger.info(
                f"[{idx + 1}/{total}] {case.id} {status} | "
                f"计划: {sorted(result.planned_agents)} | "
                f"耗时: {result.duration_seconds:.1f}s"
            )
            return result

    tasks = [_run_with_semaphore(i, case) for i, case in enumerate(cases)]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # 处理异常：gather 中如果某个 task 抛异常，会作为结果返回
    final_results = []
    for i, r in enumerate(results):
        if isinstance(r, Exception):
            case = cases[i]
            logger.error(f"[{case.id}] 并发执行异常: {r}")
            final_results.append(
                BenchmarkResult(
                    case_id=case.id,
                    expected_agents=case.expected_agents,
                    planned_agents=set(),
                    executed_agents=set(),
                    passed=False,
                    duration_seconds=0,
                    error=f"并发执行异常: {type(r).__name__}: {str(r)[:200]}",
                )
            )
        else:
            final_results.append(r)

    return final_results


# ---------------------------------------------------------------------------
# pytest 测试类
# ---------------------------------------------------------------------------

# 收集所有结果用于最终报告
_all_results: List[BenchmarkResult] = []


def _make_case_id(case: BenchmarkCase) -> str:
    return f"{case.id}-{case.description[:20]}"


class TestBenchmarkCaseDefinitions:
    """验证 benchmark case 定义的完整性（无需 LLM）。"""

    def test_total_case_count(self):
        """总计 80 个 case（54 DAU + 20 治理 + 6 融合）。"""
        assert len(ALL_CASES) == 80, f"期望 80 case，实际 {len(ALL_CASES)}"

    def test_case_ids_unique(self):
        """Case ID 不重复。"""
        ids = [c.id for c in ALL_CASES]
        assert len(ids) == len(set(ids)), f"Case ID 有重复"

    def test_cold_start_count(self):
        """冷启动组 23 case。"""
        cold = [c for c in ALL_CASES if c.id.startswith("C")]
        assert len(cold) == 23, f"冷启动组期望 23 case，实际 {len(cold)}"

    def test_with_existing_count(self):
        """有存量组 31 case。"""
        existing = [c for c in ALL_CASES if c.id.startswith("W")]
        assert len(existing) == 31, f"有存量组期望 31 case，实际 {len(existing)}"

    def test_governance_count(self):
        """数据治理组 20 case。"""
        gov = [c for c in ALL_CASES if c.id.startswith("G")]
        assert len(gov) == 20, f"治理组期望 20 case，实际 {len(gov)}"

    def test_fusion_count(self):
        """融合组 6 case。"""
        fusion = [c for c in ALL_CASES if c.id.startswith("F")]
        assert len(fusion) == 6, f"融合组期望 6 case，实际 {len(fusion)}"

    def test_expected_agents_valid(self):
        """所有 expected_agents 中的名字都是合法的 Agent role name。"""
        valid_names = {cls().role for cls in ALL_AGENT_CLASSES}
        for case in ALL_CASES:
            invalid = case.expected_agents - valid_names
            assert not invalid, (
                f"Case {case.id} 包含无效 Agent 名: {invalid}，"
                f"合法名: {valid_names}"
            )

    def test_no_agent_cases(self):
        """预期不调 Agent 的 case 列表正确。"""
        no_agent_ids = {c.id for c in ALL_CASES if c.expect_no_agent}
        expected_no_agent = {
            # DAU 冷启动
            "C-E01",
            "C-E03",
            "C-E04",
            "C-E05",
            "C-E06",
            "C-E07",
            "C-A01",
            "C-A02",
            "C-X01",
            # DAU 有存量
            "W-A01",
            "W-A02",
            "W-A03",
            "W-X01",
            "W-X02",
            # 数据治理
            "G-E01",
            "G-E02",
            "G-E03",
            "G-E04",
            "G-E05",
            "G-A01",
            "G-A02",
            "G-X01",
            # 融合
            "F-E01",
            "F-A01",
        }
        assert no_agent_ids == expected_no_agent, (
            f"不调 Agent 的 case 不匹配\n"
            f"  多余: {no_agent_ids - expected_no_agent}\n"
            f"  缺少: {expected_no_agent - no_agent_ids}"
        )

    def test_runnable_case_count(self):
        """所有 80 个 case 均可运行（skip_reason=0）。"""
        print(f"\n可运行 case: {len(RUNNABLE_CASES)}")
        print(f"跳过 case: {len(SKIPPED_CASES)}")
        assert len(RUNNABLE_CASES) + len(SKIPPED_CASES) == len(ALL_CASES)
        assert len(SKIPPED_CASES) == 0, (
            f"目标：0 个 skip case，但仍有 {len(SKIPPED_CASES)} 个: "
            f"{[c.id for c in SKIPPED_CASES]}"
        )
        assert (
            len(RUNNABLE_CASES) == 80
        ), f"期望 80 个可运行 case，实际 {len(RUNNABLE_CASES)}"

    def test_mock_scenario_coverage(self):
        """验证所有需要场景注入的 case 都有 mock_scenario。"""
        scenario_cases = [c for c in ALL_CASES if c.mock_scenario is not None]
        print(f"\n有 mock_scenario 的 case: {len(scenario_cases)}")
        # 22 个 DAU 场景 + 5 个治理场景 = 27
        assert (
            len(scenario_cases) == 27
        ), f"期望 27 个 mock_scenario case，实际 {len(scenario_cases)}"

    def test_agent_set_valid(self):
        """所有 case 的 agent_set 值合法。"""
        valid_sets = {"dau", "gov", "all"}
        for case in ALL_CASES:
            assert case.agent_set in valid_sets, (
                f"Case {case.id} 的 agent_set='{case.agent_set}' 不合法，"
                f"合法值: {valid_sets}"
            )


@pytest.mark.benchmark
class TestBenchmarkOrchestration:
    """编排层 benchmark — 使用 DeepSeek API 测试 Planner 路由决策。

    每个 case 发送用户输入到 AutoPlanChatManager，
    验证 Planner 选择的 Agent 集合是否匹配预期。
    """

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "case",
        RUNNABLE_CASES,
        ids=[_make_case_id(c) for c in RUNNABLE_CASES],
    )
    async def test_orchestration_routing(self, case: BenchmarkCase):
        """测试单个 case 的编排路由决策。"""
        if case.skip_reason:
            pytest.skip(case.skip_reason)

        result = await _run_single_case(case)
        _all_results.append(result)

        # 构建断言消息
        if case.expect_no_agent:
            assert result.passed, (
                f"[{case.id}] 预期不调 Agent，但 Planner 选了: "
                f"{result.planned_agents}\n"
                f"描述: {case.description}"
            )
        else:
            missing = case.expected_agents - result.planned_agents
            extra = result.planned_agents - case.expected_agents
            assert result.passed, (
                f"[{case.id}] Agent 路由不匹配\n"
                f"  预期: {sorted(case.expected_agents)}\n"
                f"  实际: {sorted(result.planned_agents)}\n"
                f"  缺少: {sorted(missing)}\n"
                f"  多余: {sorted(extra)}\n"
                f"  描述: {case.description}\n"
                f"  错误: {result.error}"
            )


@pytest.mark.benchmark
class TestBenchmarkReport:
    """在所有 benchmark case 执行完后生成报告。"""

    @pytest.mark.run(order=999)
    def test_generate_report(self):
        """生成 benchmark 报告。"""
        if not _all_results:
            pytest.skip("没有已执行的 benchmark 结果")

        report = _generate_report(_all_results, SKIPPED_CASES)
        print(f"\n{'=' * 60}")
        print(report)
        print(f"{'=' * 60}")

        # 输出概览
        passed = sum(1 for r in _all_results if r.passed)
        total = len(_all_results)
        print(f"\n通过率: {passed}/{total} ({passed / total * 100:.1f}%)")


@pytest.mark.benchmark_concurrent
class TestBenchmarkConcurrent:
    """并发执行全部 benchmark case — 速度快 5-10 倍。

    运行：
        cd db-gpt && uv run python -m pytest \\
            packages/dbgpt-core/src/dbgpt/agent/expand/dau_poc/tests/test_benchmark.py \\
            -v -m benchmark_concurrent --timeout=600

    环境变量：
        BENCHMARK_CONCURRENCY — 并发数（默认 10）
    """

    @pytest.mark.asyncio
    async def test_all_cases_concurrent(self):
        """并发执行所有可运行 case 并生成报告。"""
        if not RUNNABLE_CASES:
            pytest.skip("没有可运行的 case")

        start = time.time()
        results = await _run_cases_concurrent(
            RUNNABLE_CASES, concurrency=BENCHMARK_CONCURRENCY
        )
        wall_time = time.time() - start

        # 生成报告
        report = _generate_report(results, SKIPPED_CASES)
        print(f"\n{'=' * 60}")
        print(report)
        print(f"{'=' * 60}")

        passed = sum(1 for r in results if r.passed)
        total = len(results)
        total_case_time = sum(r.duration_seconds for r in results)
        print(f"\n并发数: {BENCHMARK_CONCURRENCY}")
        print(f"墙钟时间: {wall_time:.1f}s（case 累计: {total_case_time:.1f}s）")
        print(f"加速比: {total_case_time / wall_time:.1f}x")
        print(f"通过率: {passed}/{total} ({passed / total * 100:.1f}%)")

        # 将结果也加入 _all_results 以备 TestBenchmarkReport 使用
        _all_results.extend(results)


# ---------------------------------------------------------------------------
# 独立运行入口
# ---------------------------------------------------------------------------


async def run_benchmark_standalone(concurrent: bool = True):
    """独立运行 benchmark（不通过 pytest）。

    Args:
        concurrent: True 使用并发模式（默认），False 使用串行模式。

    用法:
        # 并发模式（默认）
        cd db-gpt && uv run python -c \\
            "import asyncio; from dbgpt.agent.expand.dau_poc.tests.test_benchmark import run_benchmark_standalone; asyncio.run(run_benchmark_standalone())"

        # 串行模式
        cd db-gpt && uv run python -c \\
            "import asyncio; from dbgpt.agent.expand.dau_poc.tests.test_benchmark import run_benchmark_standalone; asyncio.run(run_benchmark_standalone(concurrent=False))"
    """
    logging.basicConfig(level=logging.INFO)
    logger.info(f"开始 Benchmark，共 {len(RUNNABLE_CASES)} 个可运行 case")

    start = time.time()

    if concurrent:
        logger.info(f"并发模式，并发数: {BENCHMARK_CONCURRENCY}")
        results = await _run_cases_concurrent(
            RUNNABLE_CASES, concurrency=BENCHMARK_CONCURRENCY
        )
    else:
        logger.info("串行模式")
        results = []
        for i, case in enumerate(RUNNABLE_CASES):
            logger.info(
                f"[{i + 1}/{len(RUNNABLE_CASES)}] 执行 {case.id}: "
                f"{case.user_input[:30]}..."
            )
            result = await _run_single_case(case)
            results.append(result)
            status = "✅ PASS" if result.passed else "❌ FAIL"
            logger.info(
                f"  {status} | 计划: {sorted(result.planned_agents)} | "
                f"耗时: {result.duration_seconds:.1f}s"
            )

    wall_time = time.time() - start

    report = _generate_report(results, SKIPPED_CASES)
    print(f"\n{'=' * 60}")
    print(report)
    print(f"{'=' * 60}")

    passed = sum(1 for r in results if r.passed)
    total_case_time = sum(r.duration_seconds for r in results)
    print(f"\n模式: {'并发' if concurrent else '串行'}")
    if concurrent:
        print(f"并发数: {BENCHMARK_CONCURRENCY}")
        print(f"墙钟时间: {wall_time:.1f}s（case 累计: {total_case_time:.1f}s）")
        print(f"加速比: {total_case_time / wall_time:.1f}x")
    else:
        print(f"总耗时: {wall_time:.1f}s")
    print(f"最终结果: {passed}/{len(results)} 通过")
