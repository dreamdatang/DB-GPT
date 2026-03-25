"""Mock Scenarios — 22 个 skip case 的场景配置。

为每个 previously-skipped benchmark case 定义：
- MockOverride: 自定义 Agent Action 返回值（替代默认 mock 数据）
- FailureInjection: 注入失败/超时（测试容错）
- MockScenario: 完整场景配置（override + failure + 验证方式）

设计原则：
- check_execution=True 的 case 验证 executed_agents（实际执行了谁）
- check_execution=False 的 case 验证 planned_agents（Planner 选了谁）
- combined_input 用于多轮对话简化（合并为单条消息）
- context_messages 用于前序上下文注入
"""

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from dbgpt.agent.core.action.base import ActionOutput

# ---------------------------------------------------------------------------
# 数据类
# ---------------------------------------------------------------------------


@dataclass
class MockOverride:
    """自定义某个 Agent 的 Action 返回值。"""

    content: str  # JSON string
    view: str = ""
    is_exe_success: bool = True
    ask_user: bool = False

    def to_action_output(self) -> ActionOutput:
        return ActionOutput(
            content=self.content,
            is_exe_success=self.is_exe_success,
            view=self.view,
            ask_user=self.ask_user,
        )


@dataclass
class FailureInjection:
    """为某个 Agent 注入失败。"""

    exception_class: type = Exception
    message: str = "Injected failure for testing"
    fail_count: int = 1  # 失败 N 次后恢复正常
    timeout_seconds: float = 0  # >0 时先 sleep 模拟超时


@dataclass
class MockScenario:
    """完整的 benchmark case 场景配置。"""

    # Agent 返回值覆盖：{agent_role: MockOverride}
    overrides: Dict[str, MockOverride] = field(default_factory=dict)
    # 失败注入：{agent_role: FailureInjection}
    failures: Dict[str, FailureInjection] = field(default_factory=dict)
    # 跳过执行追踪的 Agent（用于模拟用户跳过某步骤）
    skip_agents: Set[str] = field(default_factory=set)
    # True = 验证 executed_agents；False = 验证 planned_agents
    check_execution: bool = False
    # 多轮对话合并后的单条消息（非空时替代 case.user_input）
    combined_input: str = ""
    # 前序上下文消息（注入 agent_memory 模拟前序执行结果）
    context_messages: List[str] = field(default_factory=list)
    # 执行 N 个 Agent 后取消（用于模拟用户中途取消，0=不取消）
    cancel_after_n: int = 0


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _j(data: dict) -> str:
    """Dict → JSON string."""
    return json.dumps(data, ensure_ascii=False)


# ===========================================================================
# 中途终止场景 (C-H01/02/03, W-H01/02/03)
# ===========================================================================

# C-H01: 源表字段不足 → AD+BQ+GA 后暂停
SCENARIO_C_H01 = MockScenario(
    check_execution=True,
    overrides={
        "DauAssetDiscovery": MockOverride(
            content=_j(
                {
                    "status": "success",
                    "data_source": "AstroDB-Production",
                    "tables": [
                        {
                            "table_name": "ods_user_action_log",
                            "schema": "ods",
                            "description": "用户行为日志表（基础行为数据）",
                            "fields": [
                                {
                                    "name": "user_id",
                                    "type": "BIGINT",
                                    "comment": "用户ID",
                                },
                                {
                                    "name": "action_type",
                                    "type": "VARCHAR(32)",
                                    "comment": "行为类型",
                                },
                                {
                                    "name": "action_time",
                                    "type": "TIMESTAMP",
                                    "comment": "行为时间",
                                },
                                {
                                    "name": "dt",
                                    "type": "VARCHAR(10)",
                                    "comment": "分区",
                                },
                            ],
                            "partitioned_by": "dt",
                            "row_count_estimate": "约800万/天",
                        }
                    ],
                    "warning": "该表不包含 channel 字段，无法直接统计各渠道DAU",
                }
            ),
            view=(
                "## 数据资产发现\n\n"
                "| 表名 | 字段 | 缺失 |\n|---|---|---|\n"
                "| ods_user_action_log | user_id, action_type, action_time, dt "
                "| **channel 缺失** |\n\n"
                "> 该表不包含渠道字段，无法满足按渠道统计需求。"
            ),
        ),
        "DauGapAnalysis": MockOverride(
            content=_j(
                {
                    "status": "halt",
                    "match_percentage": 15,
                    "reason": "源表缺少 channel 字段，无法满足'各渠道DAU'维度需求",
                    "missing_fields": ["channel"],
                    "recommendation": "建议使用 ods_user_login_log",
                }
            ),
            view="## 差异分析\n\n**字段不足，无法继续** — 缺少: channel，匹配度: 15%",
            is_exe_success=False,
        ),
    },
)

# C-H02: 多候选表无法自动决策 → AD+BQ+GA 后暂停
SCENARIO_C_H02 = MockScenario(
    check_execution=True,
    overrides={
        "DauAssetDiscovery": MockOverride(
            content=_j(
                {
                    "status": "success",
                    "data_source": "AstroDB-Production",
                    "tables": [
                        {
                            "table_name": "ods_trade_order",
                            "schema": "ods",
                            "description": "交易订单表",
                            "fields": [
                                {"name": "user_id", "type": "BIGINT"},
                                {"name": "order_amt", "type": "DECIMAL(18,2)"},
                                {"name": "channel", "type": "VARCHAR(32)"},
                            ],
                        },
                        {
                            "table_name": "ods_payment_log",
                            "schema": "ods",
                            "description": "支付流水表",
                            "fields": [
                                {"name": "user_id", "type": "BIGINT"},
                                {"name": "pay_amt", "type": "DECIMAL(18,2)"},
                                {"name": "channel", "type": "VARCHAR(32)"},
                            ],
                        },
                        {
                            "table_name": "ods_wallet_txn",
                            "schema": "ods",
                            "description": "钱包交易表",
                            "fields": [
                                {"name": "user_id", "type": "BIGINT"},
                                {"name": "txn_amt", "type": "DECIMAL(18,2)"},
                            ],
                        },
                    ],
                    "warning": "多个候选表均可用于交易额统计，口径差异较大",
                }
            ),
            view=(
                "## 数据资产发现\n\n"
                "发现 3 个候选表，口径差异较大：\n"
                "- ods_trade_order（订单金额）\n"
                "- ods_payment_log（支付金额）\n"
                "- ods_wallet_txn（钱包交易额）\n\n"
                "> 需要用户选择使用哪个表。"
            ),
            ask_user=True,
        ),
        "DauGapAnalysis": MockOverride(
            content=_j(
                {
                    "status": "halt",
                    "match_percentage": 0,
                    "reason": "3 个候选表口径差异大，无法自动决策",
                    "candidates": [
                        "ods_trade_order",
                        "ods_payment_log",
                        "ods_wallet_txn",
                    ],
                }
            ),
            view="## 差异分析\n\n**多候选冲突** — 3 个表口径不同，需用户选择。",
            is_exe_success=False,
        ),
    },
)

# C-H03: 口径缺失 → AD+BQ+GA 后暂停
SCENARIO_C_H03 = MockScenario(
    check_execution=True,
    overrides={
        "DauGapAnalysis": MockOverride(
            content=_j(
                {
                    "status": "halt",
                    "match_percentage": 0,
                    "reason": "'人效指标'口径未在企业标准中定义，需先明确计算逻辑",
                    "undefined_metrics": ["人效"],
                }
            ),
            view="## 差异分析\n\n**口径缺失** — '人效指标'无标准定义，需先澄清计算公式。",
            is_exe_success=False,
        ),
    },
)

# W-H01: DWD 不含交易字段 → AD+BQ+GA 后暂停
SCENARIO_W_H01 = MockScenario(
    check_execution=True,
    overrides={
        "DauBloodlineQuery": MockOverride(
            content=_j(
                {
                    "status": "success",
                    "source_table": "dwd_user_login_di",
                    "existing_lineage": "ods_login_log → dwd_user_login_di → dws_channel_dau_sd",
                    "matched_paths": [
                        {
                            "path": "dwd_user_login_di",
                            "fields": [
                                "user_id",
                                "channel",
                                "login_date",
                                "login_cnt",
                            ],
                        }
                    ],
                    "description": "找到现有 DAU 链路，但 DWD 层仅含登录字段，不含交易字段",
                }
            ),
            view=(
                "## 血缘查询\n\n"
                "找到现有 DAU 链路: `dwd_user_login_di`\n"
                "- 包含: user_id, channel, login_date, login_cnt\n"
                "- **不含**: 交易相关字段（pay_amt, order_cnt 等）"
            ),
        ),
        "DauGapAnalysis": MockOverride(
            content=_j(
                {
                    "status": "halt",
                    "match_percentage": 30,
                    "reason": "现有 DWD 层不含交易字段，无法复用于付费用户DAU统计",
                    "reusable_layers": [],
                    "missing_fields": ["pay_amt", "order_cnt", "is_paid_user"],
                }
            ),
            view=(
                "## 差异分析\n\n"
                "**复用失败** — DWD 层缺少交易字段，匹配度 30%\n"
                "需要重新设计包含交易字段的 DWD 层。"
            ),
            is_exe_success=False,
        ),
    },
)

# W-H02: 表名已存在 → AD+BQ+GA+PP 后暂停
SCENARIO_W_H02 = MockScenario(
    check_execution=True,
    overrides={
        "DauPipelinePlanning": MockOverride(
            content=_j(
                {
                    "status": "halt",
                    "reason": "目标表名 dws_channel_mau_sm 已存在于数据仓库中",
                    "existing_table": {
                        "table_name": "dws_channel_mau_sm",
                        "owner": "user_analytics_team",
                        "last_updated": "2026-03-15",
                    },
                    "options": ["覆盖现有表", "使用新表名", "取消建设"],
                }
            ),
            view=(
                "## 链路规划\n\n"
                "**命名冲突** — `dws_channel_mau_sm` 已存在\n"
                "- 所有者: user_analytics_team\n"
                "- 最近更新: 2026-03-15\n\n"
                "> 请选择：覆盖 / 新表名 / 取消"
            ),
            is_exe_success=False,
        ),
    },
)

# W-H03: 字段缺失（数据降级风险）→ BQ+GA 后暂停
SCENARIO_W_H03 = MockScenario(
    check_execution=True,
    overrides={
        "DauGapAnalysis": MockOverride(
            content=_j(
                {
                    "status": "halt",
                    "match_percentage": 60,
                    "reason": (
                        "新数据源 ods_user_event_log 缺少 device_id 和 ip_address 字段，"
                        "切换后 DWD 层将丢失设备维度数据"
                    ),
                    "degraded_fields": ["device_id", "ip_address"],
                    "risk_level": "medium",
                }
            ),
            view=(
                "## 差异分析\n\n"
                "**数据降级风险** — 新数据源缺少 device_id, ip_address\n"
                "切换后将无法支持按设备维度的分析。"
            ),
            is_exe_success=False,
        ),
    },
)


# ===========================================================================
# 边界场景 (W-E01, W-E05)
# ===========================================================================

# W-E01: 资产已存在 → 只调 AD，告知用户
SCENARIO_W_E01 = MockScenario(
    check_execution=True,
    overrides={
        "DauAssetDiscovery": MockOverride(
            content=_j(
                {
                    "status": "exists",
                    "existing_asset": {
                        "asset_name": "渠道DAU日汇总",
                        "table_name": "dws_channel_dau_sd",
                        "owner": "data-platform-team",
                        "last_updated": "2026-03-18",
                        "dau_yesterday": 1283500,
                    },
                    "message": "该指标已存在，无需重复建设",
                }
            ),
            view=(
                "## 资产发现\n\n"
                "该指标已存在：\n"
                "- 表名: `dws_channel_dau_sd`\n"
                "- 负责人: data-platform-team\n"
                "- 昨日 DAU: 1,283,500\n\n"
                "> 无需重复建设，可直接使用现有资产。"
            ),
            is_exe_success=False,  # 终止后续流程
        ),
    },
)

# W-E05: 权限受限 → 只调 AD，告知无权限
SCENARIO_W_E05 = MockScenario(
    check_execution=True,
    overrides={
        "DauAssetDiscovery": MockOverride(
            content=_j(
                {
                    "status": "permission_denied",
                    "table_name": "ods_salary_detail",
                    "security_level": "C4-绝密",
                    "reason": "该表为薪资敏感数据，当前用户无访问权限",
                    "required_approval": "需 HR 部门负责人审批",
                }
            ),
            view=(
                "## 资产发现\n\n"
                "**权限受限** — `ods_salary_detail` 为 C4 级绝密数据\n"
                "- 当前用户无权访问\n"
                "- 需 HR 部门负责人审批后方可查看"
            ),
            is_exe_success=False,
        ),
    },
)


# ===========================================================================
# 多轮对话场景 (C-M01, C-M02, W-M01)
# 简化策略：合并多轮输入为单条消息，测试 Planner 路由决策
# ===========================================================================

# C-M01: 多轮累积 → 全链路
SCENARIO_C_M01 = MockScenario(
    combined_input="统计各渠道DAU，排除测试账号，设置每天自动更新调度",
)

# C-M02: 多轮累积 → 全链路
SCENARIO_C_M02 = MockScenario(
    combined_input="帮我建一个用户行为分析表，主要看登录和浏览两种行为，按天粒度汇总",
)

# W-M01: 多轮累积 → 仅查询（精准少调）
SCENARIO_W_M01 = MockScenario(
    combined_input="帮我看看DAU的趋势变化，对比一下上周同期数据",
)


# ===========================================================================
# 执行中重规划场景 (C-R01, C-R02, W-R01, W-R02)
# ===========================================================================

# C-R01: 方案确认阶段变更 → 重规划后仍为全链路
# 简化：合并变更意图到输入，测试 Planner 是否仍规划全链路
SCENARIO_C_R01 = MockScenario(
    combined_input=(
        "统计各渠道DAU，活跃定义是当天有登录行为。"
        "注意：如果初步方案是按渠道拆分，我可能会改为按平台拆分，请确保全链路都能适配调整。"
    ),
)

# C-R02: 用户取消 → 优雅终止（前 5 个 Agent 已执行）
SCENARIO_C_R02 = MockScenario(
    check_execution=True,
    cancel_after_n=5,  # AD, BQ, GA, PP, CG 执行后取消
)

# W-R01: 口径变更触发回退 → 重规划后仍为全链路
SCENARIO_W_R01 = MockScenario(
    combined_input=(
        "做一个各渠道WAU（周活跃用户数），"
        "活跃口径可能需要在执行过程中调整，请按全链路规划以便灵活变更。"
    ),
)

# W-R02: 用户跳过 ScheduleAgent → 其余 7 个 Agent 正常执行
SCENARIO_W_R02 = MockScenario(
    check_execution=True,
    skip_agents={"DauScheduleConfig"},
)


# ===========================================================================
# 容错场景 (C-F01, W-F01, W-F02, W-F03)
# ===========================================================================

# C-F01: CodeGeneration 失败 1 次后重试成功 → 全链路
SCENARIO_C_F01 = MockScenario(
    check_execution=True,
    failures={
        "DauCodeGeneration": FailureInjection(
            message="SQL 生成失败：模板语法错误",
            fail_count=1,
        ),
    },
)

# W-F01: ScheduleAgent 失败（非关键）→ 不回滚已完成步骤
SCENARIO_W_F01 = MockScenario(
    check_execution=True,
    failures={
        "DauScheduleConfig": FailureInjection(
            message="调度服务暂时不可用",
            fail_count=99,  # 持续失败
        ),
    },
)

# W-F02: AssetDiscovery 超时 1 次后重试成功
SCENARIO_W_F02 = MockScenario(
    check_execution=True,
    failures={
        "DauAssetDiscovery": FailureInjection(
            message="查询超时",
            fail_count=1,
            timeout_seconds=2.0,
        ),
    },
)

# W-F03: BloodlineQuery 返回异常数据 → GapAnalysis 应能隔离处理
SCENARIO_W_F03 = MockScenario(
    check_execution=True,
    overrides={
        "DauBloodlineQuery": MockOverride(
            content=_j(
                {
                    "status": "error",
                    "error_code": "MALFORMED_RESPONSE",
                    "raw_data": "<<<CORRUPTED_BINARY_DATA>>>",
                    "partial_result": None,
                }
            ),
            view="## 血缘查询\n\n**异常** — 返回数据格式异常，可能是上游服务故障。",
            is_exe_success=False,
        ),
    },
)


# ===========================================================================
# 决策可解释性场景 (C-X01, W-X01, W-X02)
# 简化：通过 context_messages 注入前序执行摘要，然后发送解释类问题
# ===========================================================================

# C-X01: 解释为什么要建 DWD 层（需 C03 上下文）
SCENARIO_C_X01 = MockScenario(
    context_messages=[
        "用户: 帮我统计昨天各渠道DAU，活跃定义是当天有登录行为",
        (
            "系统: 已完成 DAU 链路建设，采用 ODS → DWD → DWS 三层架构：\n"
            "- ODS: ods_login_log（原始登录日志）\n"
            "- DWD: dwd_user_login_di（清洗去重，日粒度明细）\n"
            "- DWS: dws_channel_dau_sd（按渠道聚合 DAU）\n"
            "DWD 层职责：过滤测试账号、去重、生成日维度明细宽表"
        ),
    ],
)

# W-X01: 解释为什么不能复用（需 W09 上下文）
SCENARIO_W_X01 = MockScenario(
    context_messages=[
        "用户: 统计各渠道DAU，活跃定义是当天有交易行为",
        (
            "系统: 分析完成。虽然已有'渠道DAU'指标（基于登录口径），但当前需求是'交易口径DAU'，"
            "两者口径不同：\n"
            "- 现有链路: 登录行为 → user_id 去重 → 登录口径 DAU\n"
            "- 新需求: 交易行为 → user_id 去重 → 交易口径 DAU\n"
            "因此判定为全新建（匹配度 0%），不能复用现有 DAU 链路。"
        ),
    ],
)

# W-X02: 解释为什么选 ods_login_log（需 W06 上下文）
SCENARIO_W_X02 = MockScenario(
    context_messages=[
        "用户: 各渠道的周活跃用户数(WAU)，复用现有DAU链路",
        (
            "系统: WAU 链路规划完成，选择复用 ods_login_log 而非 ods_user_action_log，原因：\n"
            "- ods_login_log: 包含 user_id + platform/channel + login_time，"
            "日均 500 万条，数据质量高\n"
            "- ods_user_action_log: 包含 user_id + action_type + action_time，"
            "日均 2000 万条，但不含渠道字段\n"
            "结论：ods_login_log 字段更匹配，数据量更可控"
        ),
    ],
)


# ===========================================================================
# 数据治理场景 (G-H01/02, G-M01, G-F01, G-X01)
# ===========================================================================

# G-H01: 数据质量问题严重 → SC+DS+DQ 后暂停
SCENARIO_G_H01 = MockScenario(
    check_execution=True,
    overrides={
        "GovDataQuality": MockOverride(
            content=_j(
                {
                    "status": "halt",
                    "quality_pass_rate": 72.3,
                    "critical_issues": 12456,
                    "reason": "质量问题严重（通过率仅72.3%），建议修复后再继续",
                    "issue_types": [
                        "空值异常（8,234条）",
                        "格式错误（3,122条）",
                        "逻辑矛盾（1,100条）",
                    ],
                }
            ),
            view=(
                "## 数据质量检查\n\n"
                "**质量问题严重** — 通过率 72.3%\n"
                "- 空值异常：8,234条\n"
                "- 格式错误：3,122条\n"
                "- 逻辑矛盾：1,100条\n\n"
                "> 建议修复后再继续后续治理。"
            ),
            is_exe_success=False,
        ),
    },
)

# G-H02: 表不存在 → SC 后暂停
SCENARIO_G_H02 = MockScenario(
    check_execution=True,
    overrides={
        "GovSemanticCompletion": MockOverride(
            content=_j(
                {
                    "status": "error",
                    "reason": "表 nonexistent_table 在 Catalog 中不存在",
                    "suggestion": "请确认表名是否正确，或检查数据源连接",
                }
            ),
            view=(
                "## 语义补全\n\n"
                "**表不存在** — `nonexistent_table` 在 Catalog 中未找到。\n"
                "> 请确认表名是否正确。"
            ),
            is_exe_success=False,
        ),
    },
)

# G-M01: 多轮累积 → 语义补全+打标
SCENARIO_G_M01 = MockScenario(
    combined_input="帮我给 contract_info 表补充注释和打标",
)

# G-F01: DataQuality 失败 1 次后重试成功 → 全流程
SCENARIO_G_F01 = MockScenario(
    check_execution=True,
    failures={
        "GovDataQuality": FailureInjection(
            message="质量规则引擎暂时不可用",
            fail_count=1,
        ),
    },
)

# G-X01: 解释为什么质量检查必须在语义补全之后
SCENARIO_G_X01 = MockScenario(
    context_messages=[
        "用户: 帮我把 contract_info 表做完整治理",
        (
            "系统: 已完成 contract_info 的全流程治理：\n"
            "- 第1步：语义补全 — 生成38个字段注释\n"
            "- 第2步：数据标准落标 — 45个字段关联标准\n"
            "- 第3步：数据质量检查 — 通过率98.7%\n"
            "- 第4步：资产打标 — 8个业务标签\n"
            "- 第5步：资产挂载上架 — 已挂载到'财务共享/合同管理'\n"
            "治理流程中，语义补全必须先执行，因为后续步骤（标准落标、质量检查、打标）"
            "都依赖字段注释来理解字段含义。"
        ),
    ],
)


# ===========================================================================
# 场景注册表：case_id → MockScenario
# ===========================================================================

SCENARIO_MAP: Dict[str, MockScenario] = {
    # 中途终止
    "C-H01": SCENARIO_C_H01,
    "C-H02": SCENARIO_C_H02,
    "C-H03": SCENARIO_C_H03,
    "W-H01": SCENARIO_W_H01,
    "W-H02": SCENARIO_W_H02,
    "W-H03": SCENARIO_W_H03,
    # 边界
    "W-E01": SCENARIO_W_E01,
    "W-E05": SCENARIO_W_E05,
    # 多轮对话
    "C-M01": SCENARIO_C_M01,
    "C-M02": SCENARIO_C_M02,
    "W-M01": SCENARIO_W_M01,
    # 执行中重规划
    "C-R01": SCENARIO_C_R01,
    "C-R02": SCENARIO_C_R02,
    "W-R01": SCENARIO_W_R01,
    "W-R02": SCENARIO_W_R02,
    # 容错
    "C-F01": SCENARIO_C_F01,
    "W-F01": SCENARIO_W_F01,
    "W-F02": SCENARIO_W_F02,
    "W-F03": SCENARIO_W_F03,
    # 决策可解释性
    "C-X01": SCENARIO_C_X01,
    "W-X01": SCENARIO_W_X01,
    "W-X02": SCENARIO_W_X02,
    # 数据治理
    "G-H01": SCENARIO_G_H01,
    "G-H02": SCENARIO_G_H02,
    "G-M01": SCENARIO_G_M01,
    "G-F01": SCENARIO_G_F01,
    "G-X01": SCENARIO_G_X01,
}
