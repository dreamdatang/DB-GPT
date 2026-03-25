"""Astro POC Mock Agents — 供 DB-GPT Web UI 自动扫描注册。

包含两大场景：
1. DAU 场景 — 覆盖 2.2 用户故事全部 10 步，共 8 个 Skill Agent
2. 数据治理场景 — 一键式数据资产化治理，共 5 个 Skill Agent

放在 dbgpt.agent.expand.dau_poc 下，AgentManager.scan_agents()
会自动发现所有 ConversableAgent 子类并注册。
"""

from dbgpt.agent.core.base_agent import ConversableAgent
from dbgpt.agent.core.profile import DynConfig, ProfileConfig

from .mock_actions import (
    AssetDiscoveryAction,
    AssetMountingAction,
    AssetPublishAction,
    AssetTaggingAction,
    BloodlineBuilderAction,
    BloodlineQueryAction,
    CodeGenerationAction,
    DataQualityAction,
    DataStandardAction,
    GapAnalysisAction,
    PipelinePlanningAction,
    ScheduleAction,
    SemanticCompletionAction,
)


class DauAssetDiscoveryAgent(ConversableAgent):
    """数据资产发现 Agent - 查询数据源表，返回元数据（步骤 3）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "DauAssetDiscovery",
            category="agent",
            key="dbgpt_agent_expand_dau_asset_discovery_name",
        ),
        role=DynConfig(
            "DauAssetDiscovery",
            category="agent",
            key="dbgpt_agent_expand_dau_asset_discovery_role",
        ),
        goal=DynConfig(
            "根据用户描述的数据需求，查询数据源中的相关表，返回表名、字段、"
            "数据类型等元数据信息，并推荐适合的数据口径。",
            category="agent",
            key="dbgpt_agent_expand_dau_asset_discovery_goal",
        ),
        constraints=DynConfig(
            [
                "必须返回完整的表结构信息，包含字段名、类型和注释。",
                "推荐的口径需要有明确的去重逻辑和时间窗口定义。",
            ],
            category="agent",
            key="dbgpt_agent_expand_dau_asset_discovery_constraints",
        ),
        desc=DynConfig(
            "数据资产发现专家，擅长从数据源中定位相关表并分析元数据，"
            "为后续的数据建模提供基础。"
            "适用场景：用户需要查找、探索数据源或了解表结构时必须使用。",
            category="agent",
            key="dbgpt_agent_expand_dau_asset_discovery_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([AssetDiscoveryAction])


class DauBloodlineQueryAgent(ConversableAgent):
    """血缘查询 Agent - 查询存量血缘链路（步骤 4）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "DauBloodlineQuery",
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_query_name",
        ),
        role=DynConfig(
            "DauBloodlineQuery",
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_query_role",
        ),
        goal=DynConfig(
            "从候选源表出发，在血缘图谱中搜索下游链路，判断是否存在满足"
            "目标指标和维度条件的现有加工链路，避免重复建设。",
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_query_goal",
        ),
        constraints=DynConfig(
            [
                "必须从资产发现推荐的源表出发进行血缘搜索。",
                "返回结果需包含匹配度评估和链路路径描述。",
            ],
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_query_constraints",
        ),
        desc=DynConfig(
            "血缘查询专家，擅长在血缘图谱中检索存量链路并评估复用可能性。"
            "适用场景：资产发现完成后，需要检查是否有可复用的存量加工链路时使用。",
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_query_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([BloodlineQueryAction])


class DauGapAnalysisAgent(ConversableAgent):
    """差异分析 Agent - 评估需求与存量资产的缺口（步骤 4）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "DauGapAnalysis",
            category="agent",
            key="dbgpt_agent_expand_dau_gap_analysis_name",
        ),
        role=DynConfig(
            "DauGapAnalysis",
            category="agent",
            key="dbgpt_agent_expand_dau_gap_analysis_role",
        ),
        goal=DynConfig(
            "对比需求（指标+维度+口径）与血缘查询结果，识别可复用部分和需新建部分，"
            "计算匹配度百分比，为 Planner 决策（全新建/部分复用/链路复用）提供依据。",
            category="agent",
            key="dbgpt_agent_expand_dau_gap_analysis_goal",
        ),
        constraints=DynConfig(
            [
                "匹配度计算必须有明确的评判标准。",
                "缺口分析需列出每个缺失层级及其说明。",
                "策略建议需包含 full_new/partial_reuse/full_reuse 三选一。",
            ],
            category="agent",
            key="dbgpt_agent_expand_dau_gap_analysis_constraints",
        ),
        desc=DynConfig(
            "差异分析专家，擅长评估需求与存量资产的差距并给出建设策略建议。"
            "适用场景：血缘查询完成后，需要评估建设策略（全新建/部分复用/链路复用）时使用。",
            category="agent",
            key="dbgpt_agent_expand_dau_gap_analysis_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([GapAnalysisAction])


class DauPipelinePlanningAgent(ConversableAgent):
    """链路规划 Agent - 设计数仓分层链路方案（步骤 5）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "DauPipelinePlanning",
            category="agent",
            key="dbgpt_agent_expand_dau_pipeline_planning_name",
        ),
        role=DynConfig(
            "DauPipelinePlanning",
            category="agent",
            key="dbgpt_agent_expand_dau_pipeline_planning_role",
        ),
        goal=DynConfig(
            "基于 Planner 决策（全新建/部分复用），设计数仓分层链路（ODS→DWD→DWS），"
            "遵循 TDS 标准命名规范，为每层定义表名、字段、职责，规划调度依赖。",
            category="agent",
            key="dbgpt_agent_expand_dau_pipeline_planning_goal",
        ),
        constraints=DynConfig(
            [
                "必须遵循 TDS 数仓分层标准和命名规范。",
                "链路方案需包含各层表名、字段设计、核心职责。",
                "调度计划需包含依赖链和执行时间。",
                "方案需用户确认后才能继续执行后续步骤。",
            ],
            category="agent",
            key="dbgpt_agent_expand_dau_pipeline_planning_constraints",
        ),
        desc=DynConfig(
            "链路规划专家，擅长设计符合数仓规范的分层加工链路。"
            "适用场景：差异分析完成、Planner 决策建设策略后，"
            "需要设计具体的数仓分层方案时使用。",
            category="agent",
            key="dbgpt_agent_expand_dau_pipeline_planning_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([PipelinePlanningAction])


class DauCodeGenerationAgent(ConversableAgent):
    """SQL 代码生成 Agent - 生成 DWD/DWS 层 SQL（步骤 6）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "DauCodeGeneration",
            category="agent",
            key="dbgpt_agent_expand_dau_code_generation_name",
        ),
        role=DynConfig(
            "DauCodeGeneration",
            category="agent",
            key="dbgpt_agent_expand_dau_code_generation_role",
        ),
        goal=DynConfig(
            "根据链路规划方案和口径定义，生成 DWD 和 DWS 层的 SQL 代码，"
            "包括建表语句和数据加工逻辑。",
            category="agent",
            key="dbgpt_agent_expand_dau_code_generation_goal",
        ),
        constraints=DynConfig(
            [
                "SQL 必须符合 HiveSQL 语法规范。",
                "建表语句和 INSERT 语句必须完整可执行。",
                "使用 ${bizdate} 作为业务日期参数。",
            ],
            category="agent",
            key="dbgpt_agent_expand_dau_code_generation_constraints",
        ),
        desc=DynConfig(
            "SQL 代码生成专家，擅长编写高质量的数据仓库分层 SQL 代码，"
            "支持 DWD 宽表加工和 DWS 汇总统计。"
            "适用场景：链路规划方案确认后，需要生成建表语句或数据加工 SQL 时使用。",
            category="agent",
            key="dbgpt_agent_expand_dau_code_generation_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([CodeGenerationAction])


class DauScheduleAgent(ConversableAgent):
    """调度配置 Agent - 配置任务调度（步骤 7）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "DauScheduleConfig",
            category="agent",
            key="dbgpt_agent_expand_dau_schedule_config_name",
        ),
        role=DynConfig(
            "DauScheduleConfig",
            category="agent",
            key="dbgpt_agent_expand_dau_schedule_config_role",
        ),
        goal=DynConfig(
            "根据生成的 SQL 代码和表依赖关系，配置数据加工任务的调度策略，"
            "包括执行频率、依赖关系、超时和重试策略。",
            category="agent",
            key="dbgpt_agent_expand_dau_schedule_config_goal",
        ),
        constraints=DynConfig(
            [
                "调度依赖必须严格遵循数据加工的先后顺序。",
                "超时和重试策略必须合理，避免资源浪费。",
            ],
            category="agent",
            key="dbgpt_agent_expand_dau_schedule_config_constraints",
        ),
        desc=DynConfig(
            "调度配置专家，擅长设计数据任务的调度依赖和执行策略，"
            "确保数据及时产出。"
            "适用场景：1) 构建完整数据指标链路时（全新建或部分复用），"
            "代码生成后必须配置调度以实现数据自动化产出；"
            "2) 单独修改已有任务的调度参数时。",
            category="agent",
            key="dbgpt_agent_expand_dau_schedule_config_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([ScheduleAction])


class DauAssetPublishAgent(ConversableAgent):
    """资产发布 Agent - 登记数据资产到 Catalog（步骤 8）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "DauAssetPublish",
            category="agent",
            key="dbgpt_agent_expand_dau_asset_publish_name",
        ),
        role=DynConfig(
            "DauAssetPublish",
            category="agent",
            key="dbgpt_agent_expand_dau_asset_publish_role",
        ),
        goal=DynConfig(
            "将加工完成的数据表登记为数据资产，包括资产名称、业务域、"
            "安全等级、标签等元信息，发布到数据目录供业务方使用。",
            category="agent",
            key="dbgpt_agent_expand_dau_asset_publish_goal",
        ),
        constraints=DynConfig(
            [
                "资产信息必须完整，包含名称、层级、安全等级。",
                "标签需要能够被业务方通过搜索找到。",
            ],
            category="agent",
            key="dbgpt_agent_expand_dau_asset_publish_constraints",
        ),
        desc=DynConfig(
            "数据资产发布专家，擅长将数据表规范化登记到数据目录，"
            "确保资产可被发现和使用。"
            "适用场景：1) 构建完整数据指标链路时（全新建或部分复用），"
            "调度配置后必须发布资产以供业务方查找和使用；"
            "2) 单独更新已有资产的元信息（名称、标签、负责人等）时。",
            category="agent",
            key="dbgpt_agent_expand_dau_asset_publish_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([AssetPublishAction])


class DauBloodlineBuilderAgent(ConversableAgent):
    """血缘构建 Agent - 异步将新链路血缘入库（步骤 10）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "DauBloodlineBuilder",
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_builder_name",
        ),
        role=DynConfig(
            "DauBloodlineBuilder",
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_builder_role",
        ),
        goal=DynConfig(
            "解析新建链路的表依赖关系和字段级血缘，异步写入血缘图谱，"
            "供未来类似需求复用，不阻塞主流程。",
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_builder_goal",
        ),
        constraints=DynConfig(
            [
                "必须记录表级和字段级血缘关系。",
                "异步执行，不阻塞主对话流程。",
                "血缘入库后需返回确认信息。",
            ],
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_builder_constraints",
        ),
        desc=DynConfig(
            "血缘构建专家，擅长解析数据链路的依赖关系并写入血缘图谱。"
            "适用场景：构建完整数据指标链路时（全新建或部分复用），"
            "资产发布后必须异步构建血缘以供未来链路复用。"
            "此 Agent 异步执行，不阻塞用户对话。",
            category="agent",
            key="dbgpt_agent_expand_dau_bloodline_builder_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([BloodlineBuilderAction])


# =============================================================================
# 数据治理场景 Agents
# 流程：语义补全 → 数据标准落标 → 数据质量检查 → 资产打标 → 资产挂载上架
# =============================================================================


class GovSemanticCompletionAgent(ConversableAgent):
    """语义补全 Agent - 生成表注释和字段注释（数据治理第1步）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "GovSemanticCompletion",
            category="agent",
            key="dbgpt_agent_expand_gov_semantic_completion_name",
        ),
        role=DynConfig(
            "GovSemanticCompletion",
            category="agent",
            key="dbgpt_agent_expand_gov_semantic_completion_role",
        ),
        goal=DynConfig(
            "分析数据表的表名、字段名和采样数据，结合业务领域知识，"
            "自动生成表注释（中文名）和缺失字段的注释（中文名），推送至 TDS。",
            category="agent",
            key="dbgpt_agent_expand_gov_semantic_completion_goal",
        ),
        constraints=DynConfig(
            [
                "必须基于字段名语义和采样数据推理，不能凭空编造。",
                "生成的注释需符合银行业务术语规范。",
                "结果需包含推理依据，便于人工审核。",
            ],
            category="agent",
            key="dbgpt_agent_expand_gov_semantic_completion_constraints",
        ),
        desc=DynConfig(
            "语义补全专家，擅长分析数据表结构和采样数据，自动生成表和字段的中文注释。"
            "适用场景：数据表缺少注释或注释不完整时，需要自动补全语义信息。"
            "是数据治理全流程的第一步，后续 Agent 依赖其输出。",
            category="agent",
            key="dbgpt_agent_expand_gov_semantic_completion_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([SemanticCompletionAction])


class GovDataStandardAgent(ConversableAgent):
    """数据标准落标 Agent - 关联字段与数据标准（数据治理第2步）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "GovDataStandard",
            category="agent",
            key="dbgpt_agent_expand_gov_data_standard_name",
        ),
        role=DynConfig(
            "GovDataStandard",
            category="agent",
            key="dbgpt_agent_expand_gov_data_standard_role",
        ),
        goal=DynConfig(
            "对照《银行数据标准定义规范》，将数据表的每个字段与对应的数据标准进行关联，"
            "生成标准编号、标准名称和标准业务含义的映射关系，推送至 TDS。",
            category="agent",
            key="dbgpt_agent_expand_gov_data_standard_goal",
        ),
        constraints=DynConfig(
            [
                "必须依赖语义补全结果（字段注释）进行标准匹配。",
                "每个字段需关联唯一的标准编号。",
                "标准映射需包含标准业务含义，便于审核。",
            ],
            category="agent",
            key="dbgpt_agent_expand_gov_data_standard_constraints",
        ),
        desc=DynConfig(
            "数据标准落标专家，擅长将字段与企业数据标准进行关联匹配。"
            "适用场景：数据表未落标或标准关联不完整时，需要自动关联数据标准。"
            "依赖语义补全 Agent 的输出作为输入。",
            category="agent",
            key="dbgpt_agent_expand_gov_data_standard_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([DataStandardAction])


class GovDataQualityAgent(ConversableAgent):
    """数据质量检查 Agent - 生成质量规则并执行检查（数据治理第3步）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "GovDataQuality",
            category="agent",
            key="dbgpt_agent_expand_gov_data_quality_name",
        ),
        role=DynConfig(
            "GovDataQuality",
            category="agent",
            key="dbgpt_agent_expand_gov_data_quality_role",
        ),
        goal=DynConfig(
            "基于语义补全结果，自动生成数据质量规则（必填检查、格式检查、范围检查、"
            "一致性检查、逻辑检查），执行质量检查并生成问题报告。",
            category="agent",
            key="dbgpt_agent_expand_gov_data_quality_goal",
        ),
        constraints=DynConfig(
            [
                "质量规则必须基于字段语义和业务逻辑自动生成。",
                "发现质量问题时需暂停等待用户确认处理方式。",
                "检查报告需包含问题分布和修复建议。",
            ],
            category="agent",
            key="dbgpt_agent_expand_gov_data_quality_constraints",
        ),
        desc=DynConfig(
            "数据质量检查专家，擅长自动生成质量规则并执行数据质量评估。"
            "适用场景：数据表未执行过质量检查，或需要重新评估数据质量时使用。"
            "依赖语义补全 Agent 的输出，发现问题时触发 Human-in-the-Loop。",
            category="agent",
            key="dbgpt_agent_expand_gov_data_quality_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([DataQualityAction])


class GovAssetTaggingAgent(ConversableAgent):
    """资产打标 Agent - 推荐业务标签（数据治理第4步）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "GovAssetTagging",
            category="agent",
            key="dbgpt_agent_expand_gov_asset_tagging_name",
        ),
        role=DynConfig(
            "GovAssetTagging",
            category="agent",
            key="dbgpt_agent_expand_gov_asset_tagging_role",
        ),
        goal=DynConfig(
            "基于表注释、字段注释分析业务特征，对照《银行数据标签体系》"
            "匹配并推荐业务标签，包含业务域、业务线、敏感级别、数据层级、"
            "更新频率等多维度标签，推送至 TDS。",
            category="agent",
            key="dbgpt_agent_expand_gov_asset_tagging_goal",
        ),
        constraints=DynConfig(
            [
                "标签推荐必须基于表和字段的语义信息。",
                "每个标签需包含置信度和推荐理由。",
                "标签分类需覆盖业务域、敏感级别、数据层级等维度。",
            ],
            category="agent",
            key="dbgpt_agent_expand_gov_asset_tagging_constraints",
        ),
        desc=DynConfig(
            "资产打标专家，擅长分析数据表业务特征并推荐多维度业务标签。"
            "适用场景：数据表缺少业务标签，需要自动推荐标签以提升数据可发现性。"
            "依赖语义补全 Agent 的输出作为分析基础。",
            category="agent",
            key="dbgpt_agent_expand_gov_asset_tagging_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([AssetTaggingAction])


class GovAssetMountingAgent(ConversableAgent):
    """资产挂载上架 Agent - 匹配编目并触发上架流程（数据治理第5步）。"""

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "GovAssetMounting",
            category="agent",
            key="dbgpt_agent_expand_gov_asset_mounting_name",
        ),
        role=DynConfig(
            "GovAssetMounting",
            category="agent",
            key="dbgpt_agent_expand_gov_asset_mounting_role",
        ),
        goal=DynConfig(
            "基于表注释、业务标签分析表特征，对照《集团资产编目体系》匹配合适的"
            "资产目录，自动挂载并触发上架流程，同时汇总全流程治理结果生成完整报告。",
            category="agent",
            key="dbgpt_agent_expand_gov_asset_mounting_goal",
        ),
        constraints=DynConfig(
            [
                "编目匹配必须基于表注释和业务标签。",
                "挂载前需确认所有前置治理步骤已完成。",
                "需生成治理前后对比报告和质量评分。",
            ],
            category="agent",
            key="dbgpt_agent_expand_gov_asset_mounting_constraints",
        ),
        desc=DynConfig(
            "资产挂载上架专家，擅长匹配资产编目并完成上架流程。"
            "适用场景：数据表完成语义补全、标准落标、质量检查和打标后，"
            "需要挂载到资产目录并上架到数据商城。"
            "是数据治理全流程的最后一步，依赖所有前置 Agent 的输出。",
            category="agent",
            key="dbgpt_agent_expand_gov_asset_mounting_desc",
        ),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_actions([AssetMountingAction])
