"""Plan Action."""

import logging
from typing import List, Optional

from dbgpt._private.pydantic import BaseModel, Field
from dbgpt.vis.tags.vis_agent_plans import Vis, VisAgentPlans

from ...resource.base import AgentResource
from ..action.base import Action, ActionOutput
from ..agent import AgentContext
from ..memory.gpts.base import GptsPlan
from ..memory.gpts.gpts_memory import GptsPlansMemory
from ..schema import Status

logger = logging.getLogger(__name__)


class PlanInput(BaseModel):
    """Plan input model."""

    serial_number: int = Field(
        0,
        description="Number of sub-tasks",
    )
    agent: str = Field(..., description="The agent name to complete current task")
    content: str = Field(
        ...,
        description="The task content of current step, make sure it can by executed by"
        " agent",
    )
    rely: str = Field(
        ...,
        description="The rely task number(serial_number), e.g. 1,2,3, empty if no rely",
    )
    optional: str = Field(
        "",
        description="If this step is NOT strictly required by the user's explicit goal "
        "but could add value, briefly explain why it could be skipped. "
        "Empty string means this step is required.",
    )


class PlanAction(Action[List[PlanInput]]):
    """Plan action class."""

    def __init__(self, **kwargs):
        """Create a plan action."""
        super().__init__(**kwargs)
        self._render_protocol = VisAgentPlans()

    @property
    def render_protocol(self) -> Optional[Vis]:
        """Return the render protocol."""
        return self._render_protocol

    @property
    def out_model_type(self):
        """Output model type."""
        return List[PlanInput]

    async def run(
        self,
        ai_message: str,
        resource: Optional[AgentResource] = None,
        rely_action_out: Optional[ActionOutput] = None,
        need_vis_render: bool = True,
        **kwargs,
    ) -> ActionOutput:
        """Run the plan action."""
        context: AgentContext = kwargs["context"]
        plans_memory: GptsPlansMemory = kwargs["plans_memory"]
        try:
            param: List[PlanInput] = self._input_convert(ai_message, List[PlanInput])
        except Exception as e:
            logger.exception((str(e)))
            return ActionOutput(
                is_exe_success=False,
                content="The requested correctly structured answer could not be found.",
            )
        fail_reason = ""

        # ------------------------------------------------------------------
        # CLARIFY / REJECT: Planner 判断信息不足或超出能力边界时，
        # 输出 agent='CLARIFY' 或 'REJECT' 的单步计划。
        # 此时不写入 plans_memory，直接返回给用户。
        # ------------------------------------------------------------------
        _SPECIAL_AGENTS = {"CLARIFY", "REJECT"}
        if param and param[0].agent.upper() in _SPECIAL_AGENTS:
            action_type = param[0].agent.upper()
            message = param[0].content
            if action_type == "CLARIFY":
                view = f"🤔 需要进一步确认：\n\n{message}"
            else:
                view = f"⚠️ 该请求超出能力范围：\n\n{message}"
            logger.info(
                f"[PlanAction] {action_type} — not saving to plans_memory. "
                f"Message: {message[:100]}"
            )
            return ActionOutput(
                is_exe_success=True,
                content=ai_message,
                view=view,
                ask_user=True,
            )

        try:
            response_success = True
            plan_objects = []
            has_optional = False
            try:
                for item in param:
                    # Prefix optional step content with [可选] tag
                    task_content = item.content
                    optional_reason = getattr(item, "optional", "") or ""
                    if optional_reason:
                        task_content = f"[可选: {optional_reason}]{item.content}"
                        has_optional = True

                    plan = GptsPlan(
                        conv_id=context.conv_id,
                        sub_task_num=item.serial_number,
                        sub_task_content=task_content,
                    )
                    plan.resource_name = ""
                    plan.max_retry_times = context.max_retry_round
                    plan.sub_task_agent = item.agent
                    plan.sub_task_title = item.content
                    plan.rely = item.rely
                    plan.retry_times = 0
                    plan.state = Status.TODO.value
                    plan_objects.append(plan)

                plans_memory.remove_by_conv_id(context.conv_id)
                plans_memory.batch_save(plan_objects)

            except Exception as e:
                logger.exception(str(e))
                fail_reason = (
                    f"The generated plan cannot be stored, reason: {str(e)}."
                    f" Please check whether it is a problem with the plan content. "
                    f"If so, please regenerate the correct plan. If not, please return"
                    f" 'TERMINATE'."
                )
                response_success = False

            if response_success:
                plan_content = []
                mk_plans = []
                for item in param:
                    optional_reason = getattr(item, "optional", "") or ""
                    plan_content.append(
                        {
                            "name": item.content,
                            "num": item.serial_number,
                            "status": Status.TODO.value,
                            "agent": item.agent,
                            "rely": item.rely,
                            "markdown": "",
                        }
                    )
                    if optional_reason:
                        mk_plans.append(
                            f"- {item.serial_number}.{item.content}"
                            f"[{item.agent}] ⚠️ 可选: {optional_reason}"
                        )
                    else:
                        mk_plans.append(
                            f"- {item.serial_number}.{item.content}" f"[{item.agent}]"
                        )

                view = "\n".join(mk_plans)
                if has_optional:
                    view += (
                        "\n\n📋 以上计划包含可选步骤（⚠️ 标记），"
                        "请确认是否需要执行。\n"
                        "回复「确认」执行全部步骤，"
                        "或回复「去掉步骤X」跳过对应步骤。"
                    )
                return ActionOutput(
                    is_exe_success=True,
                    content=ai_message,
                    view=view,
                    ask_user=has_optional,
                )
            else:
                raise ValueError(fail_reason)
        except Exception as e:
            logger.exception("Plan Action Run Failed！")
            return ActionOutput(
                is_exe_success=False, content=f"Plan action run failed!{str(e)}"
            )
