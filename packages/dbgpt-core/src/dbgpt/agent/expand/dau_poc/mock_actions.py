"""Astro POC Mock Actions — Web UI 版本。

包含两大场景：
1. DAU 场景 — 覆盖 2.2 用户故事全部 10 步，共 8 个 Action
2. 数据治理场景 — 一键式数据资产化治理，共 5 个 Action

每个 Action 返回预设的 Mock 数据。
Human-in-the-Loop 通过 ActionOutput(ask_user=True) 实现，
Web UI Controller 会将对话状态设为 WAITING，等待用户在界面上回复。

ask_user 分布：
DAU 场景：
- AssetDiscoveryAction:   ask_user=True  → 口径确认（步骤 2-3）
- PipelinePlanningAction: ask_user=True  → 方案确认（步骤 5）

数据治理场景：
- DataQualityAction:      ask_user=True  → 质量问题确认（第3步）
"""

import json
import logging
from typing import Optional

from dbgpt.agent.core.action.base import Action, ActionOutput
from dbgpt.agent.resource.base import AgentResource

from .mock_data import (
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

logger = logging.getLogger("dau_poc")


class AssetDiscoveryAction(Action[None]):
    """查询数据源表，返回元数据信息。

    返回结果后通过 ask_user=True 暂停等用户确认口径（步骤 2-3）。
    """

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[AssetDiscovery] 返回数据源表元数据，等待用户确认口径")
        return ActionOutput(
            content=json.dumps(ASSET_DISCOVERY_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=ASSET_DISCOVERY_VIEW,
            ask_user=True,  # Web UI 暂停：等用户确认口径
        )


class BloodlineQueryAction(Action[None]):
    """查询存量血缘，检查是否有可复用的加工链路（步骤 4）。"""

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[BloodlineQuery] 查询存量血缘链路")
        return ActionOutput(
            content=json.dumps(BLOODLINE_QUERY_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=BLOODLINE_QUERY_VIEW,
        )


class GapAnalysisAction(Action[None]):
    """差异分析，对比需求与存量资产的缺口（步骤 4）。

    输出匹配度百分比，为 Planner 决策提供依据。
    """

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[GapAnalysis] 差异分析完成，匹配度 0%，策略：全新链路")
        return ActionOutput(
            content=json.dumps(GAP_ANALYSIS_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=GAP_ANALYSIS_VIEW,
        )


class PipelinePlanningAction(Action[None]):
    """链路规划，设计数仓分层方案（步骤 5）。

    返回结果后通过 ask_user=True 暂停等用户确认方案。
    """

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[PipelinePlanning] 返回链路规划方案，等待用户确认")
        return ActionOutput(
            content=json.dumps(PIPELINE_PLANNING_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=PIPELINE_PLANNING_VIEW,
            ask_user=True,  # Web UI 暂停：等用户确认方案（步骤 5）
        )


class CodeGenerationAction(Action[None]):
    """生成 DWD/DWS SQL 代码（步骤 6）。"""

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[CodeGeneration] 返回 DWD/DWS SQL 代码")
        return ActionOutput(
            content=json.dumps(CODE_GENERATION_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=CODE_GENERATION_VIEW,
        )


class ScheduleAction(Action[None]):
    """配置调度任务（步骤 7）。"""

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[Schedule] 返回调度配置")
        return ActionOutput(
            content=json.dumps(SCHEDULE_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=SCHEDULE_VIEW,
        )


class AssetPublishAction(Action[None]):
    """登记数据资产到 Catalog（步骤 8）。"""

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[AssetPublish] 返回资产发布结果")
        return ActionOutput(
            content=json.dumps(ASSET_PUBLISH_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=ASSET_PUBLISH_VIEW,
        )


class BloodlineBuilderAction(Action[None]):
    """异步构建血缘关系（步骤 10）。

    不阻塞主流程，异步将新链路血缘入库。
    """

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[BloodlineBuilder] 异步构建血缘关系入库")
        return ActionOutput(
            content=json.dumps(BLOODLINE_BUILDER_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=BLOODLINE_BUILDER_VIEW,
        )


# =============================================================================
# 数据治理场景 Actions
# =============================================================================


class SemanticCompletionAction(Action[None]):
    """语义补全，生成表注释和字段注释（数据治理第1步）。"""

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[SemanticCompletion] 生成表注释和字段注释，推送至 TDS")
        return ActionOutput(
            content=json.dumps(SEMANTIC_COMPLETION_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=SEMANTIC_COMPLETION_VIEW,
        )


class DataStandardAction(Action[None]):
    """数据标准落标，关联字段与数据标准（数据治理第2步）。"""

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[DataStandard] 字段标准落标完成，推送至 TDS")
        return ActionOutput(
            content=json.dumps(DATA_STANDARD_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=DATA_STANDARD_VIEW,
        )


class DataQualityAction(Action[None]):
    """数据质量检查，生成质量规则并执行检查（数据治理第3步）。

    发现质量问题时通过 ask_user=True 暂停等用户确认处理方式。
    """

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[DataQuality] 质量检查完成，发现问题待确认")
        return ActionOutput(
            content=json.dumps(DATA_QUALITY_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=DATA_QUALITY_VIEW,
            ask_user=True,  # Web UI 暂停：质量问题需用户确认处理方式
        )


class AssetTaggingAction(Action[None]):
    """资产打标，推荐业务标签（数据治理第4步）。"""

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[AssetTagging] 业务标签推荐完成，推送至 TDS")
        return ActionOutput(
            content=json.dumps(ASSET_TAGGING_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=ASSET_TAGGING_VIEW,
        )


class AssetMountingAction(Action[None]):
    """资产挂载上架，匹配编目并触发上架流程（数据治理第5步）。"""

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        logger.info("[AssetMounting] 资产挂载上架完成")
        return ActionOutput(
            content=json.dumps(ASSET_MOUNTING_RESULT, ensure_ascii=False),
            is_exe_success=True,
            view=ASSET_MOUNTING_VIEW,
        )
