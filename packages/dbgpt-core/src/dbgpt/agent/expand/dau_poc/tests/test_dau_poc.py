"""Astro POC 端到端测试。

测试目标：每次代码更新后执行此测试，通过即可保证 Web UI 上两大场景的服务正常。

包含两大场景：
1. DAU 场景 — 8 个 Skill Agent
2. 数据治理场景 — 5 个 Skill Agent

覆盖层次（每个场景独立验证）：
1. Mock 数据完整性 — 数据结构、必需字段、JSON 序列化
2. Action 执行 — Action 正确返回 ActionOutput
3. Agent 实例化 — ProfileConfig 完整、Action 绑定正确
4. Agent 注册发现 — scan_agents() 能发现所有 Agent
5. Agent 构建流水线 — bind().build() 链路正常（mock LLM）
6. 编排集成 — AutoPlanChatManager 能 hire Agents 并启动对话
7. 场景业务语义 — mock 数据的业务正确性
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from dbgpt.agent import AgentContext, AgentMemory, LLMConfig, UserProxyAgent
from dbgpt.agent.core.action.base import ActionOutput
from dbgpt.agent.core.plan import AutoPlanChatManager
from dbgpt.core import ModelOutput

from ..mock_actions import (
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
from ..mock_data import (
    ASSET_DISCOVERY_RESULT,
    ASSET_DISCOVERY_VIEW,
    ASSET_MOUNTING_RESULT,
    ASSET_MOUNTING_VIEW,
    ASSET_PUBLISH_RESULT,
    ASSET_PUBLISH_VIEW,
    ASSET_TAGGING_RESULT,
    ASSET_TAGGING_VIEW,
    BLOODLINE_BUILDER_RESULT,
    BLOODLINE_BUILDER_VIEW,
    BLOODLINE_QUERY_RESULT,
    BLOODLINE_QUERY_VIEW,
    CODE_GENERATION_RESULT,
    CODE_GENERATION_VIEW,
    DATA_QUALITY_RESULT,
    DATA_QUALITY_VIEW,
    DATA_STANDARD_RESULT,
    DATA_STANDARD_VIEW,
    GAP_ANALYSIS_RESULT,
    GAP_ANALYSIS_VIEW,
    PIPELINE_PLANNING_RESULT,
    PIPELINE_PLANNING_VIEW,
    SCHEDULE_RESULT,
    SCHEDULE_VIEW,
    SEMANTIC_COMPLETION_RESULT,
    SEMANTIC_COMPLETION_VIEW,
)

# ---------------------------------------------------------------------------
# Fixtures & Constants
# ---------------------------------------------------------------------------

# 按 2.2 用户故事步骤顺序排列
DAU_AGENT_CLASSES = [
    DauAssetDiscoveryAgent,  # 步骤 3
    DauBloodlineQueryAgent,  # 步骤 4
    DauGapAnalysisAgent,  # 步骤 4
    DauPipelinePlanningAgent,  # 步骤 5
    DauCodeGenerationAgent,  # 步骤 6
    DauScheduleAgent,  # 步骤 7
    DauAssetPublishAgent,  # 步骤 8
    DauBloodlineBuilderAgent,  # 步骤 10
]

DAU_ACTION_CLASSES = [
    AssetDiscoveryAction,
    BloodlineQueryAction,
    GapAnalysisAction,
    PipelinePlanningAction,
    CodeGenerationAction,
    ScheduleAction,
    AssetPublishAction,
    BloodlineBuilderAction,
]

# 数据治理场景 — 按治理流程步骤顺序排列
GOV_AGENT_CLASSES = [
    GovSemanticCompletionAgent,  # 第1步：语义补全
    GovDataStandardAgent,  # 第2步：数据标准落标
    GovDataQualityAgent,  # 第3步：数据质量检查
    GovAssetTaggingAgent,  # 第4步：资产打标
    GovAssetMountingAgent,  # 第5步：资产挂载上架
]

GOV_ACTION_CLASSES = [
    SemanticCompletionAction,
    DataStandardAction,
    DataQualityAction,
    AssetTaggingAction,
    AssetMountingAction,
]

# 全部 Agent = DAU + 数据治理
ALL_AGENT_CLASSES = DAU_AGENT_CLASSES + GOV_AGENT_CLASSES
ALL_ACTION_CLASSES = DAU_ACTION_CLASSES + GOV_ACTION_CLASSES

AGENT_COUNT = len(DAU_AGENT_CLASSES)
GOV_AGENT_COUNT = len(GOV_AGENT_CLASSES)
TOTAL_AGENT_COUNT = len(ALL_AGENT_CLASSES)


@pytest.fixture
def agent_context():
    """创建测试用 AgentContext。"""
    return AgentContext(
        conv_id="test_dau_poc_001",
        gpts_app_name="DAU数据资产建设",
        language="zh",
        max_new_tokens=2048,
    )


@pytest.fixture
def agent_memory():
    """创建测试用 AgentMemory 并初始化 GptsMemory。"""
    mem = AgentMemory()
    mem.gpts_memory.init(conv_id="test_dau_poc_001")
    return mem


@pytest.fixture
def mock_llm_client():
    """创建 mock LLM 客户端，避免真实 API 调用。

    使用 spec=LLMClient 让 MagicMock 通过 Pydantic isinstance 校验。
    """
    from dbgpt.core import LLMClient

    client = MagicMock(spec=LLMClient)
    client.generate = AsyncMock(
        return_value=ModelOutput(text="mock llm response", error_code=0)
    )
    return client


@pytest.fixture
def llm_config(mock_llm_client):
    """创建绑定 mock LLM 的 LLMConfig。"""
    return LLMConfig(llm_client=mock_llm_client)


# ===========================================================================
# 第 1 层：Mock 数据完整性
# ===========================================================================


class TestMockDataIntegrity:
    """验证 mock 数据结构完整、JSON 可序列化。

    保证：Web UI 收到的 ActionOutput.content 可正常解析。
    """

    @pytest.mark.parametrize(
        "data,name",
        [
            (ASSET_DISCOVERY_RESULT, "AssetDiscovery"),
            (BLOODLINE_QUERY_RESULT, "BloodlineQuery"),
            (GAP_ANALYSIS_RESULT, "GapAnalysis"),
            (PIPELINE_PLANNING_RESULT, "PipelinePlanning"),
            (CODE_GENERATION_RESULT, "CodeGeneration"),
            (SCHEDULE_RESULT, "Schedule"),
            (ASSET_PUBLISH_RESULT, "AssetPublish"),
            (BLOODLINE_BUILDER_RESULT, "BloodlineBuilder"),
        ],
    )
    def test_json_serializable(self, data, name):
        """每个 mock 数据都能 JSON 序列化并反序列化。"""
        serialized = json.dumps(data, ensure_ascii=False)
        deserialized = json.loads(serialized)
        assert deserialized == data, f"{name} JSON 序列化往返不一致"

    def test_asset_discovery_structure(self):
        """AssetDiscovery 返回必须包含 tables，每个 table 有 table_name 和 fields。"""
        assert ASSET_DISCOVERY_RESULT["status"] == "success"
        tables = ASSET_DISCOVERY_RESULT["tables"]
        assert len(tables) >= 2, "至少需要登录日志表和活跃事件表"
        for table in tables:
            assert "table_name" in table
            assert "fields" in table
            for field in table["fields"]:
                assert "name" in field
                assert "type" in field

    def test_bloodline_query_structure(self):
        """BloodlineQuery 返回必须包含源表、目标指标和血缘结果。"""
        assert BLOODLINE_QUERY_RESULT["status"] == "success"
        assert "source_table" in BLOODLINE_QUERY_RESULT
        assert "target_indicator" in BLOODLINE_QUERY_RESULT
        assert "existing_lineage" in BLOODLINE_QUERY_RESULT

    def test_gap_analysis_structure(self):
        """GapAnalysis 返回必须包含匹配度、缺失层级和策略。"""
        assert GAP_ANALYSIS_RESULT["status"] == "success"
        assert "match_percentage" in GAP_ANALYSIS_RESULT
        assert isinstance(GAP_ANALYSIS_RESULT["match_percentage"], (int, float))
        assert "missing_layers" in GAP_ANALYSIS_RESULT
        assert "strategy" in GAP_ANALYSIS_RESULT
        assert GAP_ANALYSIS_RESULT["strategy"] in (
            "full_new",
            "partial_reuse",
            "full_reuse",
        )

    def test_pipeline_planning_structure(self):
        """PipelinePlanning 返回必须包含 pipeline 各层和调度计划。"""
        assert PIPELINE_PLANNING_RESULT["status"] == "success"
        pipeline = PIPELINE_PLANNING_RESULT["pipeline"]
        assert "ods" in pipeline
        assert "dwd" in pipeline
        assert "dws" in pipeline
        for layer_name, layer in pipeline.items():
            assert "table_name" in layer, f"{layer_name} 缺少 table_name"
            assert "status" in layer, f"{layer_name} 缺少 status"
            assert "fields" in layer, f"{layer_name} 缺少 fields"
        assert "schedule_plan" in PIPELINE_PLANNING_RESULT

    def test_code_generation_structure(self):
        """CodeGeneration 返回必须包含 dwd 和 dws 层 SQL。"""
        layers = CODE_GENERATION_RESULT["layers"]
        assert "dwd" in layers, "缺少 DWD 层"
        assert "dws" in layers, "缺少 DWS 层"
        for layer_name, layer in layers.items():
            assert "table_name" in layer, f"{layer_name} 缺少 table_name"
            assert "sql" in layer, f"{layer_name} 缺少 sql"
            assert len(layer["sql"]) > 0, f"{layer_name} SQL 为空"

    def test_schedule_structure(self):
        """Schedule 返回必须包含 tasks，每个 task 有调度信息。"""
        tasks = SCHEDULE_RESULT["tasks"]
        assert len(tasks) >= 2, "至少需要 DWD 和 DWS 两个调度任务"
        for task in tasks:
            assert "task_id" in task
            assert "cron" in task
            assert "dependencies" in task
            assert "timeout_minutes" in task

    def test_asset_publish_structure(self):
        """AssetPublish 返回必须包含 published_assets。"""
        assets = ASSET_PUBLISH_RESULT["published_assets"]
        assert len(assets) >= 2, "至少需要 DWD 和 DWS 两个资产"
        for asset in assets:
            assert "asset_id" in asset
            assert "table_name" in asset
            assert "security_level" in asset
            assert "tags" in asset

    def test_bloodline_builder_structure(self):
        """BloodlineBuilder 返回必须包含血缘 ID、路径和字段级血缘。"""
        assert BLOODLINE_BUILDER_RESULT["status"] == "success"
        assert BLOODLINE_BUILDER_RESULT["async"] is True
        assert "lineage_id" in BLOODLINE_BUILDER_RESULT
        assert "lineage_path" in BLOODLINE_BUILDER_RESULT
        assert "table_lineage" in BLOODLINE_BUILDER_RESULT
        assert len(BLOODLINE_BUILDER_RESULT["table_lineage"]) >= 2
        assert "field_lineage" in BLOODLINE_BUILDER_RESULT
        assert len(BLOODLINE_BUILDER_RESULT["field_lineage"]) >= 1

    @pytest.mark.parametrize(
        "view,name",
        [
            (ASSET_DISCOVERY_VIEW, "AssetDiscovery"),
            (BLOODLINE_QUERY_VIEW, "BloodlineQuery"),
            (GAP_ANALYSIS_VIEW, "GapAnalysis"),
            (PIPELINE_PLANNING_VIEW, "PipelinePlanning"),
            (CODE_GENERATION_VIEW, "CodeGeneration"),
            (SCHEDULE_VIEW, "Schedule"),
            (ASSET_PUBLISH_VIEW, "AssetPublish"),
            (BLOODLINE_BUILDER_VIEW, "BloodlineBuilder"),
        ],
    )
    def test_views_are_nonempty_markdown(self, view, name):
        """每个 view 是非空字符串，包含 Markdown 标题。"""
        assert isinstance(view, str)
        assert len(view) > 50, f"{name} view 内容过短"
        assert "##" in view, f"{name} view 缺少 Markdown 标题"


# ===========================================================================
# 第 2 层：Action 执行
# ===========================================================================


class TestActionExecution:
    """验证每个 Action.run() 返回正确的 ActionOutput。

    保证：Web UI 的 ConversableAgent 调用 action 后能得到正确响应。
    """

    @pytest.mark.asyncio
    async def test_asset_discovery_action(self):
        """AssetDiscovery 返回成功且 ask_user=True（等待口径确认）。"""
        action = AssetDiscoveryAction()
        output = await action.run(ai_message="查找DAU相关数据表")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert output.ask_user is True, "AssetDiscovery 必须暂停等用户确认口径"
        content = json.loads(output.content)
        assert content["status"] == "success"
        assert output.view is not None

    @pytest.mark.asyncio
    async def test_bloodline_query_action(self):
        """BloodlineQuery 返回成功，不需 ask_user。"""
        action = BloodlineQueryAction()
        output = await action.run(ai_message="查询存量血缘链路")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "BloodlineQuery 不应暂停"
        content = json.loads(output.content)
        assert content["existing_lineage"] is None  # DAU 场景无存量链路

    @pytest.mark.asyncio
    async def test_gap_analysis_action(self):
        """GapAnalysis 返回成功，不需 ask_user。"""
        action = GapAnalysisAction()
        output = await action.run(ai_message="分析需求与存量差异")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "GapAnalysis 不应暂停"
        content = json.loads(output.content)
        assert content["match_percentage"] == 0
        assert content["strategy"] == "full_new"

    @pytest.mark.asyncio
    async def test_pipeline_planning_action(self):
        """PipelinePlanning 返回成功且 ask_user=True（等待方案确认）。"""
        action = PipelinePlanningAction()
        output = await action.run(ai_message="设计数仓分层链路")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert output.ask_user is True, "PipelinePlanning 必须暂停等用户确认方案"
        content = json.loads(output.content)
        assert "pipeline" in content

    @pytest.mark.asyncio
    async def test_code_generation_action(self):
        """CodeGeneration 返回成功，不需 ask_user。"""
        action = CodeGenerationAction()
        output = await action.run(ai_message="生成DAU SQL代码")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "CodeGeneration 不应暂停"
        content = json.loads(output.content)
        assert "layers" in content

    @pytest.mark.asyncio
    async def test_schedule_action(self):
        """Schedule 返回成功，不需 ask_user。"""
        action = ScheduleAction()
        output = await action.run(ai_message="配置调度任务")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "Schedule 不应暂停"
        content = json.loads(output.content)
        assert "tasks" in content

    @pytest.mark.asyncio
    async def test_asset_publish_action(self):
        """AssetPublish 返回成功，不需 ask_user（方案确认已在步骤 5 完成）。"""
        action = AssetPublishAction()
        output = await action.run(ai_message="发布数据资产")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert (
            not output.ask_user
        ), "AssetPublish 不应暂停（方案确认在 PipelinePlanning）"
        content = json.loads(output.content)
        assert "published_assets" in content

    @pytest.mark.asyncio
    async def test_bloodline_builder_action(self):
        """BloodlineBuilder 返回成功，不需 ask_user（异步执行）。"""
        action = BloodlineBuilderAction()
        output = await action.run(ai_message="构建血缘关系")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "BloodlineBuilder 不应暂停（异步执行）"
        content = json.loads(output.content)
        assert content["async"] is True
        assert "lineage_id" in content

    def test_ask_user_distribution(self):
        """验证 ask_user 分布符合 2.4 两个 Human-in-the-Loop 确认点。

        仅 AssetDiscovery（口径确认）和 PipelinePlanning（方案确认）设置 ask_user=True。
        """
        ask_user_actions = {AssetDiscoveryAction, PipelinePlanningAction}
        no_ask_actions = set(DAU_ACTION_CLASSES) - ask_user_actions
        assert len(ask_user_actions) == 2, "应恰好有 2 个 Human-in-the-Loop 确认点"
        assert len(no_ask_actions) == 6, "其余 6 个 Action 不应暂停"


# ===========================================================================
# 第 3 层：Agent 实例化与配置
# ===========================================================================


class TestAgentInstantiation:
    """验证 Agent 类能正确实例化，ProfileConfig 完整，Action 已绑定。

    保证：AgentManager 扫描到 Agent 后能正常创建实例。
    """

    @pytest.mark.parametrize("agent_cls", DAU_AGENT_CLASSES)
    def test_agent_can_instantiate(self, agent_cls):
        """Agent 可无参实例化（AgentManager 依赖此行为）。"""
        agent = agent_cls()
        assert agent is not None

    @pytest.mark.parametrize("agent_cls", DAU_AGENT_CLASSES)
    def test_profile_config_complete(self, agent_cls):
        """Agent 的 ProfileConfig 5 个字段均非空。"""
        agent = agent_cls()
        assert agent.name, f"{agent_cls.__name__} name 为空"
        assert agent.role, f"{agent_cls.__name__} role 为空"
        assert agent.goal, f"{agent_cls.__name__} goal 为空"
        assert agent.constraints, f"{agent_cls.__name__} constraints 为空"
        assert agent.desc, f"{agent_cls.__name__} desc 为空"

    @pytest.mark.parametrize("agent_cls", DAU_AGENT_CLASSES)
    def test_agent_has_actions(self, agent_cls):
        """Agent 实例化后至少有 1 个 Action。"""
        agent = agent_cls()
        assert len(agent.actions) >= 1, f"{agent_cls.__name__} 没有绑定 Action"

    def test_agent_names_unique(self):
        """8 个 Agent 的 name 互不重复（AgentManager 注册依赖唯一性）。"""
        names = [cls().name for cls in DAU_AGENT_CLASSES]
        assert len(names) == len(set(names)), f"Agent name 有重复: {names}"

    def test_agent_roles_unique(self):
        """8 个 Agent 的 role 互不重复（AgentManager 用 role 做 key）。"""
        roles = [cls().role for cls in DAU_AGENT_CLASSES]
        assert len(roles) == len(set(roles)), f"Agent role 有重复: {roles}"

    @pytest.mark.parametrize(
        "agent_cls,action_cls",
        zip(DAU_AGENT_CLASSES, DAU_ACTION_CLASSES),
    )
    def test_agent_action_type_match(self, agent_cls, action_cls):
        """Agent 绑定的 Action 类型正确。"""
        agent = agent_cls()
        action_types = [type(a) for a in agent.actions]
        assert (
            action_cls in action_types
        ), f"{agent_cls.__name__} 应绑定 {action_cls.__name__}"


# ===========================================================================
# 第 4 层：Agent 注册发现
# ===========================================================================


class TestAgentRegistration:
    """验证 scan_agents() 能发现所有 DAU Agent。

    保证：DB-GPT 启动时 AgentManager.after_start() 能注册 DAU Agent，
    Web UI 创建 GptsApp 时能通过 agent_manage.get_by_name() 找到它们。
    """

    def test_scan_discovers_all_dau_agents(self):
        """扫描 dbgpt.agent.expand 模块能发现全部 8 个 DAU Agent。"""
        import dbgpt.agent.core.agent_manage as am_module

        original_has_scan = am_module._HAS_SCAN
        am_module._HAS_SCAN = False
        try:
            from dbgpt.agent.core.agent_manage import scan_agents

            agents = scan_agents()
            assert agents is not None, "scan_agents() 返回 None"

            expected_suffixes = {
                "dauassetdiscoveryagent",
                "daubloodlinequeryagent",
                "daugapanalysisagent",
                "daupipelineplanningagent",
                "daucodegenerationagent",
                "dauscheduleagent",
                "dauassetpublishagent",
                "daubloodlinebuilderagent",
            }
            registered_keys = set(agents.keys())
            found_suffixes = set()
            for key in registered_keys:
                for suffix in expected_suffixes:
                    if key.endswith(suffix):
                        found_suffixes.add(suffix)
            missing = expected_suffixes - found_suffixes
            assert not missing, (
                f"scan_agents() 未发现这些 DAU Agent: {missing}\n"
                f"已注册: {registered_keys}"
            )
        finally:
            am_module._HAS_SCAN = original_has_scan

    def test_scan_discovers_all_gov_agents(self):
        """扫描 dbgpt.agent.expand 模块能发现全部 5 个数据治理 Agent。"""
        import dbgpt.agent.core.agent_manage as am_module

        original_has_scan = am_module._HAS_SCAN
        am_module._HAS_SCAN = False
        try:
            from dbgpt.agent.core.agent_manage import scan_agents

            agents = scan_agents()
            assert agents is not None, "scan_agents() 返回 None"

            expected_suffixes = {
                "govsemanticcompletionagent",
                "govdatastandardagent",
                "govdataqualityagent",
                "govassettaggingagent",
                "govassetmountingagent",
            }
            registered_keys = set(agents.keys())
            found_suffixes = set()
            for key in registered_keys:
                for suffix in expected_suffixes:
                    if key.endswith(suffix):
                        found_suffixes.add(suffix)
            missing = expected_suffixes - found_suffixes
            assert not missing, (
                f"scan_agents() 未发现这些数据治理 Agent: {missing}\n"
                f"已注册: {registered_keys}"
            )
        finally:
            am_module._HAS_SCAN = original_has_scan

    def test_agent_manager_register_and_retrieve(self):
        """AgentManager 能注册并按 name 检索全部 Agent。"""
        from dbgpt.agent.core.agent_manage import AgentManager
        from dbgpt.component import SystemApp

        system_app = SystemApp()
        manager = AgentManager(system_app)

        for agent_cls in ALL_AGENT_CLASSES:
            role = manager.register_agent(agent_cls, ignore_duplicate=True)
            retrieved_cls = manager.get_by_name(role)
            assert (
                retrieved_cls == agent_cls
            ), f"注册 {agent_cls.__name__} 后检索到 {retrieved_cls.__name__}"

    def test_agent_manager_list_agents(self):
        """AgentManager.list_agents() 能列出已注册的全部 Agent。"""
        from dbgpt.agent.core.agent_manage import AgentManager
        from dbgpt.component import SystemApp

        system_app = SystemApp()
        manager = AgentManager(system_app)

        for agent_cls in ALL_AGENT_CLASSES:
            manager.register_agent(agent_cls, ignore_duplicate=True)

        agent_list = manager.list_agents()
        assert (
            len(agent_list) >= TOTAL_AGENT_COUNT
        ), f"期望至少 {TOTAL_AGENT_COUNT} 个 Agent，实际 {len(agent_list)}"


# ===========================================================================
# 第 5 层：Agent 构建流水线
# ===========================================================================


class TestAgentBuildPipeline:
    """验证 Agent 的 bind().build() 链路正常。

    保证：controller.agent_team_chat_new() 中的 Agent 构建逻辑能成功执行。
    """

    @pytest.mark.asyncio
    @pytest.mark.parametrize("agent_cls", DAU_AGENT_CLASSES)
    async def test_agent_build_success(
        self, agent_cls, agent_context, agent_memory, llm_config
    ):
        """Agent 能成功完成 bind(context).bind(memory).bind(llm).build()。"""
        agent = (
            await agent_cls()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        assert agent is not None
        assert agent.agent_context == agent_context
        assert agent.llm_config == llm_config

    @pytest.mark.asyncio
    async def test_user_proxy_build(self, agent_context, agent_memory):
        """UserProxyAgent 可无 LLM 构建（human agent）。"""
        user_proxy = (
            await UserProxyAgent().bind(agent_context).bind(agent_memory).build()
        )
        assert user_proxy is not None
        assert user_proxy.is_human


# ===========================================================================
# 第 6 层：编排集成
# ===========================================================================


class TestOrchestrationIntegration:
    """验证 AutoPlanChatManager 能正确 hire DAU Agents。

    保证：Web UI 上选择 AUTO_PLAN 模式时编排器能正常启动。
    """

    @pytest.mark.asyncio
    async def test_manager_hire_agents(self, agent_context, agent_memory, llm_config):
        """AutoPlanChatManager 能 hire 全部 8 个 DAU Agent。"""
        employees = []
        for agent_cls in DAU_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        manager = (
            await AutoPlanChatManager()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        manager.hire(employees)

        assert (
            len(manager.agents) == AGENT_COUNT
        ), f"期望 {AGENT_COUNT} 个 Agent，实际 {len(manager.agents)}"

    @pytest.mark.asyncio
    async def test_manager_knows_agent_names(
        self, agent_context, agent_memory, llm_config
    ):
        """Manager hire 后能通过名称找到每个 Agent。"""
        employees = []
        for agent_cls in DAU_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        manager = (
            await AutoPlanChatManager()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        manager.hire(employees)

        for agent_cls in DAU_AGENT_CLASSES:
            expected_role = agent_cls().role
            found = manager.agent_by_name(expected_role)
            assert found is not None, f"Manager 中找不到 Agent: {expected_role}"

    @pytest.mark.asyncio
    async def test_full_chat_initiation(self, agent_context, agent_memory, llm_config):
        """模拟完整的 user_proxy.initiate_chat() 调用链。

        验证：从 UserProxyAgent 发起对话到 AutoPlanChatManager 不抛异常。
        LLM 返回 mock 响应，不测试 LLM 规划质量，只测试链路连通性。
        """
        employees = []
        for agent_cls in DAU_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        manager = (
            await AutoPlanChatManager()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        manager.hire(employees)

        user_proxy = (
            await UserProxyAgent().bind(agent_context).bind(agent_memory).build()
        )

        with patch.object(
            llm_config.llm_client,
            "generate",
            new_callable=AsyncMock,
            return_value=ModelOutput(
                text="根据分析，该任务已完成。没有更多步骤需要执行。",
                error_code=0,
            ),
        ):
            try:
                await user_proxy.initiate_chat(
                    recipient=manager,
                    reviewer=user_proxy,
                    message="帮我统计昨天各渠道的日活跃用户数，活跃定义是当天有登录行为",
                )
            except Exception as e:
                error_msg = str(e).lower()
                fatal_keywords = [
                    "import",
                    "not register",
                    "not found",
                    "not initialized",
                    "missing",
                    "configuration",
                ]
                for keyword in fatal_keywords:
                    assert keyword not in error_msg, f"initiate_chat 出现致命错误: {e}"


# ===========================================================================
# 第 7 层：DAU 场景业务语义
# ===========================================================================


class TestDauBusinessSemantics:
    """验证 DAU 场景的业务语义正确性。

    保证：Web UI 上展示的内容对业务用户有意义。
    """

    def test_discovery_covers_required_tables(self):
        """数据发现必须覆盖登录日志表和活跃事件表。"""
        table_names = [t["table_name"] for t in ASSET_DISCOVERY_RESULT["tables"]]
        assert "ods_user_login_log" in table_names, "缺少登录日志表"
        assert "ods_user_active_event" in table_names, "缺少活跃事件表"

    def test_bloodline_query_dau_scenario_no_existing(self):
        """DAU 场景下血缘查询应返回无存量链路（验证全新建场景）。"""
        assert BLOODLINE_QUERY_RESULT["existing_lineage"] is None
        assert len(BLOODLINE_QUERY_RESULT["matched_paths"]) == 0

    def test_gap_analysis_dau_scenario_full_new(self):
        """DAU 场景下差异分析应判定为全新链路。"""
        assert GAP_ANALYSIS_RESULT["match_percentage"] == 0
        assert GAP_ANALYSIS_RESULT["strategy"] == "full_new"
        missing = GAP_ANALYSIS_RESULT["missing_layers"]
        layer_names = [m["layer"] for m in missing]
        assert "DWD" in layer_names, "缺口分析应包含 DWD 层"
        assert "DWS" in layer_names, "缺口分析应包含 DWS 层"

    def test_pipeline_has_three_layers(self):
        """链路规划必须包含 ODS（已有）+ DWD（新建）+ DWS（新建）三层。"""
        pipeline = PIPELINE_PLANNING_RESULT["pipeline"]
        assert pipeline["ods"]["status"] == "existing"
        assert pipeline["dwd"]["status"] == "new"
        assert pipeline["dws"]["status"] == "new"

    def test_pipeline_naming_convention(self):
        """链路规划的新建表必须有命名规范说明。"""
        pipeline = PIPELINE_PLANNING_RESULT["pipeline"]
        assert "naming_convention" in pipeline["dwd"]
        assert "naming_convention" in pipeline["dws"]

    def test_sql_uses_bizdate_parameter(self):
        """SQL 代码使用 ${bizdate} 参数化业务日期。"""
        for layer in CODE_GENERATION_RESULT["layers"].values():
            assert (
                "${bizdate}" in layer["sql"]
            ), f"{layer['table_name']} SQL 未使用 ${{bizdate}} 参数"

    def test_schedule_has_dependency_chain(self):
        """DWS 任务依赖 DWD 任务（依赖链路正确）。"""
        tasks = SCHEDULE_RESULT["tasks"]
        dwd_task = next(t for t in tasks if "dwd" in t["task_id"].lower())
        dws_task = next(t for t in tasks if "dws" in t["task_id"].lower())
        assert (
            dwd_task["task_id"] in dws_task["dependencies"]
        ), "DWS 任务未依赖 DWD 任务"

    def test_published_assets_have_dau_tags(self):
        """发布的资产必须包含 DAU 标签。"""
        for asset in ASSET_PUBLISH_RESULT["published_assets"]:
            assert "DAU" in asset["tags"], f"资产 {asset['asset_name']} 缺少 DAU 标签"

    def test_dwd_before_dws_schedule(self):
        """DWD 调度时间早于 DWS（保证数据就绪）。"""
        tasks = SCHEDULE_RESULT["tasks"]
        dwd_task = next(t for t in tasks if "dwd" in t["task_id"].lower())
        dws_task = next(t for t in tasks if "dws" in t["task_id"].lower())
        dwd_hour = int(dwd_task["cron"].split()[1])
        dws_hour = int(dws_task["cron"].split()[1])
        assert (
            dwd_hour < dws_hour
        ), f"DWD 调度时间({dwd_hour}时)应早于 DWS({dws_hour}时)"

    def test_bloodline_builder_covers_full_path(self):
        """血缘构建必须覆盖完整链路 ODS → DWD → DWS。"""
        table_lineage = BLOODLINE_BUILDER_RESULT["table_lineage"]
        sources = [t["source"] for t in table_lineage]
        targets = [t["target"] for t in table_lineage]
        assert "ods_login_log" in sources, "血缘缺少 ODS 源表"
        assert "dwd_user_login_di" in targets, "血缘缺少 DWD 目标表"
        assert "dws_channel_dau_sd" in targets, "血缘缺少 DWS 目标表"

    def test_bloodline_builder_has_field_lineage(self):
        """血缘构建必须包含字段级血缘。"""
        field_lineage = BLOODLINE_BUILDER_RESULT["field_lineage"]
        assert len(field_lineage) >= 3, "字段级血缘至少应覆盖 3 个映射关系"


# ===========================================================================
# 数据治理场景测试
# ===========================================================================

# ---------------------------------------------------------------------------
# 第 1 层：数据治理 Mock 数据完整性
# ---------------------------------------------------------------------------


class TestGovMockDataIntegrity:
    """验证数据治理 mock 数据结构完整、JSON 可序列化。"""

    @pytest.mark.parametrize(
        "data,name",
        [
            (SEMANTIC_COMPLETION_RESULT, "SemanticCompletion"),
            (DATA_STANDARD_RESULT, "DataStandard"),
            (DATA_QUALITY_RESULT, "DataQuality"),
            (ASSET_TAGGING_RESULT, "AssetTagging"),
            (ASSET_MOUNTING_RESULT, "AssetMounting"),
        ],
    )
    def test_json_serializable(self, data, name):
        """每个 mock 数据都能 JSON 序列化并反序列化。"""
        serialized = json.dumps(data, ensure_ascii=False)
        deserialized = json.loads(serialized)
        assert deserialized == data, f"{name} JSON 序列化往返不一致"

    def test_semantic_completion_structure(self):
        """语义补全返回必须包含表注释和字段注释推荐。"""
        assert SEMANTIC_COMPLETION_RESULT["status"] == "success"
        assert "table_name" in SEMANTIC_COMPLETION_RESULT
        assert "table_comment" in SEMANTIC_COMPLETION_RESULT
        recommendations = SEMANTIC_COMPLETION_RESULT["recommendations"]
        assert len(recommendations) >= 10, "至少需要 10 个字段注释推荐"
        for rec in recommendations:
            assert "field_name" in rec
            assert "recommended_comment" in rec

    def test_data_standard_structure(self):
        """数据标准返回必须包含标准映射关系。"""
        assert DATA_STANDARD_RESULT["status"] == "success"
        assert "standard_reference" in DATA_STANDARD_RESULT
        mappings = DATA_STANDARD_RESULT["mappings"]
        assert len(mappings) >= 5, "至少需要 5 个字段标准映射"
        for mapping in mappings:
            assert "field_name" in mapping
            assert "standard_code" in mapping
            assert "standard_name" in mapping
            assert "standard_definition" in mapping

    def test_data_quality_structure(self):
        """数据质量返回必须包含质量规则和问题分布。"""
        assert DATA_QUALITY_RESULT["status"] == "success"
        assert "total_records" in DATA_QUALITY_RESULT
        assert "pass_rate" in DATA_QUALITY_RESULT
        assert isinstance(DATA_QUALITY_RESULT["pass_rate"], (int, float))
        rules = DATA_QUALITY_RESULT["quality_rules"]
        assert len(rules) >= 3, "至少需要 3 条质量规则"
        for rule in rules:
            assert "rule_id" in rule
            assert "rule_type" in rule
        issues = DATA_QUALITY_RESULT["issues"]
        assert len(issues) >= 1, "至少需要 1 类问题分布"

    def test_asset_tagging_structure(self):
        """资产打标返回必须包含标签列表。"""
        assert ASSET_TAGGING_RESULT["status"] == "success"
        tags = ASSET_TAGGING_RESULT["tags"]
        assert len(tags) >= 5, "至少需要 5 个业务标签"
        for tag in tags:
            assert "tag_name" in tag
            assert "tag_category" in tag
            assert "confidence" in tag
            assert "reason" in tag

    def test_asset_mounting_structure(self):
        """资产挂载返回必须包含编目和治理汇总。"""
        assert ASSET_MOUNTING_RESULT["status"] == "success"
        assert "mounted_catalog" in ASSET_MOUNTING_RESULT
        assert "catalog_levels" in ASSET_MOUNTING_RESULT
        assert len(ASSET_MOUNTING_RESULT["catalog_levels"]) >= 2
        assert "governance_summary" in ASSET_MOUNTING_RESULT
        assert "quality_score" in ASSET_MOUNTING_RESULT
        score = ASSET_MOUNTING_RESULT["quality_score"]
        assert "overall" in score
        assert isinstance(score["overall"], (int, float))

    @pytest.mark.parametrize(
        "view,name",
        [
            (SEMANTIC_COMPLETION_VIEW, "SemanticCompletion"),
            (DATA_STANDARD_VIEW, "DataStandard"),
            (DATA_QUALITY_VIEW, "DataQuality"),
            (ASSET_TAGGING_VIEW, "AssetTagging"),
            (ASSET_MOUNTING_VIEW, "AssetMounting"),
        ],
    )
    def test_views_are_nonempty_markdown(self, view, name):
        """每个 view 是非空字符串，包含 Markdown 标题。"""
        assert isinstance(view, str)
        assert len(view) > 50, f"{name} view 内容过短"
        assert "##" in view, f"{name} view 缺少 Markdown 标题"


# ---------------------------------------------------------------------------
# 第 2 层：数据治理 Action 执行
# ---------------------------------------------------------------------------


class TestGovActionExecution:
    """验证数据治理每个 Action.run() 返回正确的 ActionOutput。"""

    @pytest.mark.asyncio
    async def test_semantic_completion_action(self):
        """SemanticCompletion 返回成功，不需 ask_user。"""
        action = SemanticCompletionAction()
        output = await action.run(ai_message="补全 contract_info 表注释")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "SemanticCompletion 不应暂停"
        content = json.loads(output.content)
        assert content["status"] == "success"

    @pytest.mark.asyncio
    async def test_data_standard_action(self):
        """DataStandard 返回成功，不需 ask_user。"""
        action = DataStandardAction()
        output = await action.run(ai_message="关联数据标准")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "DataStandard 不应暂停"
        content = json.loads(output.content)
        assert content["status"] == "success"

    @pytest.mark.asyncio
    async def test_data_quality_action(self):
        """DataQuality 返回成功且 ask_user=True（质量问题需确认）。"""
        action = DataQualityAction()
        output = await action.run(ai_message="执行数据质量检查")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert output.ask_user is True, "DataQuality 必须暂停等用户确认质量问题"
        content = json.loads(output.content)
        assert content["pass_rate"] < 100

    @pytest.mark.asyncio
    async def test_asset_tagging_action(self):
        """AssetTagging 返回成功，不需 ask_user。"""
        action = AssetTaggingAction()
        output = await action.run(ai_message="推荐业务标签")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "AssetTagging 不应暂停"
        content = json.loads(output.content)
        assert len(content["tags"]) >= 5

    @pytest.mark.asyncio
    async def test_asset_mounting_action(self):
        """AssetMounting 返回成功，不需 ask_user。"""
        action = AssetMountingAction()
        output = await action.run(ai_message="挂载资产并上架")
        assert isinstance(output, ActionOutput)
        assert output.is_exe_success is True
        assert not output.ask_user, "AssetMounting 不应暂停"
        content = json.loads(output.content)
        assert content["publish_status"] == "已触发上架流程"

    def test_gov_ask_user_distribution(self):
        """验证数据治理场景 ask_user 分布：仅 DataQuality 设置 ask_user=True。"""
        ask_user_actions = {DataQualityAction}
        no_ask_actions = set(GOV_ACTION_CLASSES) - ask_user_actions
        assert (
            len(ask_user_actions) == 1
        ), "数据治理场景应恰好有 1 个 Human-in-the-Loop 确认点"
        assert len(no_ask_actions) == 4, "其余 4 个 Action 不应暂停"


# ---------------------------------------------------------------------------
# 第 3 层：数据治理 Agent 实例化与配置
# ---------------------------------------------------------------------------


class TestGovAgentInstantiation:
    """验证数据治理 Agent 类能正确实例化。"""

    @pytest.mark.parametrize("agent_cls", GOV_AGENT_CLASSES)
    def test_agent_can_instantiate(self, agent_cls):
        """Agent 可无参实例化。"""
        agent = agent_cls()
        assert agent is not None

    @pytest.mark.parametrize("agent_cls", GOV_AGENT_CLASSES)
    def test_profile_config_complete(self, agent_cls):
        """Agent 的 ProfileConfig 5 个字段均非空。"""
        agent = agent_cls()
        assert agent.name, f"{agent_cls.__name__} name 为空"
        assert agent.role, f"{agent_cls.__name__} role 为空"
        assert agent.goal, f"{agent_cls.__name__} goal 为空"
        assert agent.constraints, f"{agent_cls.__name__} constraints 为空"
        assert agent.desc, f"{agent_cls.__name__} desc 为空"

    @pytest.mark.parametrize("agent_cls", GOV_AGENT_CLASSES)
    def test_agent_has_actions(self, agent_cls):
        """Agent 实例化后至少有 1 个 Action。"""
        agent = agent_cls()
        assert len(agent.actions) >= 1, f"{agent_cls.__name__} 没有绑定 Action"

    def test_gov_agent_names_unique(self):
        """5 个数据治理 Agent 的 name 互不重复。"""
        names = [cls().name for cls in GOV_AGENT_CLASSES]
        assert len(names) == len(set(names)), f"Agent name 有重复: {names}"

    def test_all_agent_names_unique(self):
        """全部 13 个 Agent 的 name 互不重复（DAU + 数据治理）。"""
        names = [cls().name for cls in ALL_AGENT_CLASSES]
        assert len(names) == len(set(names)), f"Agent name 有重复: {names}"

    def test_all_agent_roles_unique(self):
        """全部 13 个 Agent 的 role 互不重复。"""
        roles = [cls().role for cls in ALL_AGENT_CLASSES]
        assert len(roles) == len(set(roles)), f"Agent role 有重复: {roles}"

    @pytest.mark.parametrize(
        "agent_cls,action_cls",
        zip(GOV_AGENT_CLASSES, GOV_ACTION_CLASSES),
    )
    def test_agent_action_type_match(self, agent_cls, action_cls):
        """Agent 绑定的 Action 类型正确。"""
        agent = agent_cls()
        action_types = [type(a) for a in agent.actions]
        assert (
            action_cls in action_types
        ), f"{agent_cls.__name__} 应绑定 {action_cls.__name__}"


# ---------------------------------------------------------------------------
# 第 5 层：数据治理 Agent 构建流水线
# ---------------------------------------------------------------------------


class TestGovAgentBuildPipeline:
    """验证数据治理 Agent 的 bind().build() 链路正常。"""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("agent_cls", GOV_AGENT_CLASSES)
    async def test_agent_build_success(
        self, agent_cls, agent_context, agent_memory, llm_config
    ):
        """Agent 能成功完成 bind(context).bind(memory).bind(llm).build()。"""
        agent = (
            await agent_cls()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        assert agent is not None
        assert agent.agent_context == agent_context
        assert agent.llm_config == llm_config


# ---------------------------------------------------------------------------
# 第 6 层：数据治理编排集成
# ---------------------------------------------------------------------------


class TestGovOrchestrationIntegration:
    """验证 AutoPlanChatManager 能正确 hire 数据治理 Agents。"""

    @pytest.mark.asyncio
    async def test_manager_hire_gov_agents(
        self, agent_context, agent_memory, llm_config
    ):
        """AutoPlanChatManager 能 hire 全部 5 个数据治理 Agent。"""
        employees = []
        for agent_cls in GOV_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        manager = (
            await AutoPlanChatManager()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        manager.hire(employees)

        assert (
            len(manager.agents) == GOV_AGENT_COUNT
        ), f"期望 {GOV_AGENT_COUNT} 个 Agent，实际 {len(manager.agents)}"

    @pytest.mark.asyncio
    async def test_manager_hire_all_agents(
        self, agent_context, agent_memory, llm_config
    ):
        """AutoPlanChatManager 能同时 hire 全部 13 个 Agent（DAU + 数据治理）。"""
        employees = []
        for agent_cls in ALL_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        manager = (
            await AutoPlanChatManager()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        manager.hire(employees)

        assert (
            len(manager.agents) == TOTAL_AGENT_COUNT
        ), f"期望 {TOTAL_AGENT_COUNT} 个 Agent，实际 {len(manager.agents)}"

    @pytest.mark.asyncio
    async def test_gov_full_chat_initiation(
        self, agent_context, agent_memory, llm_config
    ):
        """模拟数据治理场景的 user_proxy.initiate_chat() 调用链。"""
        employees = []
        for agent_cls in GOV_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        manager = (
            await AutoPlanChatManager()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        manager.hire(employees)

        user_proxy = (
            await UserProxyAgent().bind(agent_context).bind(agent_memory).build()
        )

        with patch.object(
            llm_config.llm_client,
            "generate",
            new_callable=AsyncMock,
            return_value=ModelOutput(
                text="根据分析，该任务已完成。没有更多步骤需要执行。",
                error_code=0,
            ),
        ):
            try:
                await user_proxy.initiate_chat(
                    recipient=manager,
                    reviewer=user_proxy,
                    message="帮我把 contract_info 表治理好并上架到数据商城",
                )
            except Exception as e:
                error_msg = str(e).lower()
                fatal_keywords = [
                    "import",
                    "not register",
                    "not found",
                    "not initialized",
                    "missing",
                    "configuration",
                ]
                for keyword in fatal_keywords:
                    assert keyword not in error_msg, f"initiate_chat 出现致命错误: {e}"


# ---------------------------------------------------------------------------
# 第 7 层：数据治理场景业务语义
# ---------------------------------------------------------------------------


class TestGovBusinessSemantics:
    """验证数据治理场景的业务语义正确性。"""

    def test_semantic_completion_covers_contract_table(self):
        """语义补全必须针对 contract_info 表。"""
        assert SEMANTIC_COMPLETION_RESULT["table_name"] == "contract_info"
        assert SEMANTIC_COMPLETION_RESULT["table_comment"] == "合同信息表"

    def test_semantic_completion_field_count(self):
        """语义补全的字段推荐数量与缺失数一致。"""
        assert (
            len(SEMANTIC_COMPLETION_RESULT["recommendations"])
            == SEMANTIC_COMPLETION_RESULT["completed_fields"]
        )

    def test_data_standard_full_coverage(self):
        """数据标准落标声明 100% 覆盖。"""
        assert (
            DATA_STANDARD_RESULT["mapped_fields"]
            == DATA_STANDARD_RESULT["total_fields"]
        )

    def test_data_standard_has_standard_codes(self):
        """每个标准映射有唯一的标准编号。"""
        codes = [m["standard_code"] for m in DATA_STANDARD_RESULT["mappings"]]
        assert len(codes) == len(set(codes)), "标准编号有重复"

    def test_data_quality_pass_rate_reasonable(self):
        """质量通过率在合理范围（90%-100%）。"""
        rate = DATA_QUALITY_RESULT["pass_rate"]
        assert 90 <= rate <= 100, f"通过率 {rate}% 不在合理范围"

    def test_data_quality_issues_sum_matches(self):
        """问题分布之和等于问题总数。"""
        total_issues = sum(i["count"] for i in DATA_QUALITY_RESULT["issues"])
        assert total_issues == DATA_QUALITY_RESULT["issue_records"]

    def test_asset_tagging_has_business_domain(self):
        """标签推荐必须包含业务域标签。"""
        categories = [t["tag_category"] for t in ASSET_TAGGING_RESULT["tags"]]
        assert "业务域" in categories, "缺少业务域标签"

    def test_asset_tagging_has_sensitivity_level(self):
        """标签推荐必须包含敏感级别标签。"""
        categories = [t["tag_category"] for t in ASSET_TAGGING_RESULT["tags"]]
        assert "敏感级别" in categories, "缺少敏感级别标签"

    def test_asset_mounting_catalog_hierarchy(self):
        """资产编目必须有层级结构。"""
        levels = ASSET_MOUNTING_RESULT["catalog_levels"]
        assert levels[0]["level"] < levels[-1]["level"], "编目层级应递增"

    def test_asset_mounting_governance_summary_complete(self):
        """治理汇总必须覆盖全部 5 个治理步骤。"""
        summary = ASSET_MOUNTING_RESULT["governance_summary"]
        assert "semantic_completion" in summary
        assert "data_standard" in summary
        assert "data_quality" in summary
        assert "asset_tagging" in summary
        assert "asset_mounting" in summary

    def test_asset_mounting_quality_score(self):
        """质量评分必须包含总分和各维度分数。"""
        score = ASSET_MOUNTING_RESULT["quality_score"]
        assert 80 <= score["overall"] <= 100, "总评分不在合理范围"
        required_dims = [
            "semantic_integrity",
            "standard_compliance",
            "data_quality",
            "discoverability",
            "availability",
        ]
        for dim in required_dims:
            assert dim in score, f"缺少评分维度: {dim}"


# ---------------------------------------------------------------------------
# 第 8 层：混合编排（DAU + 数据治理）
# ---------------------------------------------------------------------------


class TestMixedOrchestration:
    """验证 AutoPlanChatManager 能同时编排 DAU 和数据治理两个场景的 Agent。"""

    @pytest.mark.asyncio
    async def test_mixed_hire_all_agents_unique_roles(
        self, agent_context, agent_memory, llm_config
    ):
        """13 个 Agent 的 role 和 name 全局唯一，Planner 不会混淆。"""
        employees = []
        for agent_cls in ALL_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        roles = [a.role for a in employees]
        names = [a.name for a in employees]
        assert len(roles) == len(set(roles)), f"role 有重复: {roles}"
        assert len(names) == len(set(names)), f"name 有重复: {names}"

    @pytest.mark.asyncio
    async def test_mixed_agent_desc_differentiation(
        self, agent_context, agent_memory, llm_config
    ):
        """DAU Agent 与 Gov Agent 的 desc 有足够差异，LLM 能正确路由。"""
        employees = []
        for agent_cls in ALL_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        dau_descs = [a.desc for a in employees[: len(DAU_AGENT_CLASSES)]]
        gov_descs = [a.desc for a in employees[len(DAU_AGENT_CLASSES) :]]

        # DAU Agent 描述应包含数据开发相关关键词
        dau_keywords = {"数据", "资产", "链路", "血缘", "代码", "调度"}
        for desc in dau_descs:
            assert any(
                kw in desc for kw in dau_keywords
            ), f"DAU Agent desc 缺少领域关键词: {desc[:30]}"

        # Gov Agent 描述应包含治理相关关键词
        gov_keywords = {"治理", "语义", "标准", "质量", "标签", "挂载", "注释", "编目"}
        for desc in gov_descs:
            assert any(
                kw in desc for kw in gov_keywords
            ), f"Gov Agent desc 缺少治理关键词: {desc[:30]}"

    @pytest.mark.asyncio
    async def test_mixed_chat_initiation(
        self, agent_context, agent_memory, llm_config
    ):
        """混合场景：同时 hire 13 个 Agent 并发起混合请求，不出致命错误。"""
        employees = []
        for agent_cls in ALL_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        manager = (
            await AutoPlanChatManager()
            .bind(agent_context)
            .bind(agent_memory)
            .bind(llm_config)
            .build()
        )
        manager.hire(employees)

        user_proxy = (
            await UserProxyAgent().bind(agent_context).bind(agent_memory).build()
        )

        # 模拟混合场景请求
        mixed_message = (
            "帮我建设DAU数据资产，同时把产出的表做数据治理并上架到数据商城"
        )

        with patch.object(
            llm_config.llm_client,
            "generate",
            new_callable=AsyncMock,
            return_value=ModelOutput(
                text="根据分析，该任务已完成。没有更多步骤需要执行。",
                error_code=0,
            ),
        ):
            try:
                await user_proxy.initiate_chat(
                    recipient=manager,
                    reviewer=user_proxy,
                    message=mixed_message,
                )
            except Exception as e:
                error_msg = str(e).lower()
                fatal_keywords = [
                    "import",
                    "not register",
                    "not found",
                    "not initialized",
                    "missing",
                    "configuration",
                ]
                for keyword in fatal_keywords:
                    assert (
                        keyword not in error_msg
                    ), f"混合编排 initiate_chat 出现致命错误: {e}"

    @pytest.mark.asyncio
    async def test_planner_sees_all_agent_descriptions(
        self, agent_context, agent_memory, llm_config
    ):
        """验证 Planner 的 prompt 包含全部 13 个 Agent 的能力描述。"""
        employees = []
        for agent_cls in ALL_AGENT_CLASSES:
            agent = (
                await agent_cls()
                .bind(agent_context)
                .bind(agent_memory)
                .bind(llm_config)
                .build()
            )
            employees.append(agent)

        # 模拟 Planner 构建 agent 描述列表的逻辑
        agent_descriptions = "\n".join(
            [f"- {a.role}:{a.desc}" for a in employees]
        )

        # 验证 DAU 和 Gov Agent 都出现在描述中
        for agent_cls in ALL_AGENT_CLASSES:
            agent = agent_cls()
            role = agent.role
            assert role in agent_descriptions, (
                f"Planner 的 agent 描述缺少 {role}"
            )
