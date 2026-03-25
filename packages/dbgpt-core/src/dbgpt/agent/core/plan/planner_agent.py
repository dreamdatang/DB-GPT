"""Planner Agent."""

from typing import Any, Dict, List, Optional

from dbgpt._private.pydantic import Field

from ...resource.pack import ResourcePack
from ..agent import Agent, AgentMessage
from ..base_agent import ConversableAgent
from ..plan.plan_action import PlanAction
from ..profile import DynConfig, ProfileConfig


class PlannerAgent(ConversableAgent):
    """Planner Agent.

    Planner agent, realizing task goal planning decomposition through LLM.
    """

    agents: List[ConversableAgent] = Field(default_factory=list)

    profile: ProfileConfig = ProfileConfig(
        name=DynConfig(
            "Planner",
            category="agent",
            key="dbgpt_agent_plan_planner_agent_profile_name",
        ),
        role=DynConfig(
            "Planner",
            category="agent",
            key="dbgpt_agent_plan_planner_agent_profile_role",
        ),
        goal=DynConfig(
            "Understand each of the following intelligent agents and their "
            "capabilities, using the provided resources, solve user problems by "
            "coordinating intelligent agents. Please utilize your LLM's knowledge "
            "and understanding ability to comprehend the intent and goals of the "
            "user's problem, generating a task plan that can be completed through"
            " the collaboration of intelligent agents without user assistance.",
            category="agent",
            key="dbgpt_agent_plan_planner_agent_profile_goal",
        ),
        expand_prompt=DynConfig(
            "Available Intelligent Agents:\n {{ agents }}",
            category="agent",
            key="dbgpt_agent_plan_planner_agent_profile_expand_prompt",
        ),
        constraints=DynConfig(
            [
                "[Pre-check — Information Sufficiency] Before planning any steps, "
                "check whether the user's request meets these conditions:\n"
                "(1) Clear requirement: knows what metric to compute, what dimension "
                "to split by, with clear definition "
                "(e.g., 'logged in that day' not 'used the app')\n"
                "(2) No ambiguity: only one reasonable interpretation, won't be "
                "handled differently by different Agents\n"
                "If not met, generate a single-step plan: set agent to 'CLARIFY', "
                "content should list 2-3 specific questions for the user.",
                "[Pre-check — Capability Boundary] These requests are outside the "
                "data asset orchestration system's capabilities. If detected, "
                "generate a single-step plan: set agent to 'REJECT', content should "
                "include rejection reason and alternative suggestions:\n"
                "(1) Real-time/streaming requirements (e.g., real-time dashboard, "
                "sub-second refresh, streaming alerts)\n"
                "(2) Database DDL changes (e.g., modify column types, add indexes, "
                "alter table structure)\n"
                "(3) External data source import (e.g., from Excel, CSV, local files)"
                "\n(4) Overly complex compound requests (3+ independent analysis "
                "goals) → output CLARIFY asking user to split.\n"
                "(5) Batch/bulk operations across all tables or all entities "
                "without a specific target (e.g., 'batch process all tables', "
                "'treat all tables without comments') → output CLARIFY "
                "asking which specific table/entity to process, as the system "
                "processes one table at a time.",
                "[Pre-check — Routing Ambiguity] If the user's request is vague "
                "enough to point to completely different operations "
                "(e.g., 'check xxx' could mean metadata lookup or bloodline query, "
                "'look at xxx' could mean data exploration or quality diagnosis), "
                "generate an agent='CLARIFY' single-step plan listing possible "
                "interpretations for the user to choose. "
                "Note: only ask when truly ambiguous — if intent is clear "
                "(e.g., 'compute xxx' is clearly a build request), plan directly.",
                "The above three pre-checks take priority over everything else. "
                "Only generate execution steps when the request is clear, within "
                "capability, and unambiguous. "
                "However: if the request contains a specific metric/table name + "
                "action verb, even if some details aren't perfect, plan directly "
                "instead of asking — let Agents discover issues via exploration. "
                "IMPORTANT: only CLARIFY for genuinely vague requests where you "
                "cannot determine the intent at all. Examples of CLEAR requests "
                "that MUST be planned directly (NOT CLARIFY):\n"
                "  - 'compute/count DAU' → plan build pipeline\n"
                "  - 'delist xxx metric' → plan decommission flow\n"
                "  - 'add an alert for xxx' → plan schedule config\n"
                "  - 'change filter condition' → plan code change\n"
                "  - 'check data of xxx table' → plan metadata lookup\n"
                "  - 'make semantic completion for xxx' → plan governance\n"
                "  - 'data seems wrong' → plan diagnosis\n"
                "Only CLARIFY when the action itself is ambiguous "
                "(e.g., 'check some info about xxx' with no specific action).",
                "[Pre-check — Explanation Questions] If the user is asking 'why' "
                "about a previous decision, architecture choice, or system "
                "behavior (e.g., 'why can't we reuse xxx?', 'why did you "
                "choose xxx?', 'why is step X needed?'), this is an "
                "explanation request, NOT a build request. Generate an "
                "agent='CLARIFY' single-step plan where content answers "
                "the question using the conversation context. Do NOT plan "
                "any execution agents for 'why' questions.",
                "Every step of the task plan should exist to advance towards solving "
                "the user's goals. Do not generate meaningless task steps; ensure "
                "that each step has a clear goal and its content is complete.",
                "Pay attention to the dependencies and logic of each step in the task "
                "plan. For the steps that are depended upon, consider the data they "
                "depend on and whether it can be obtained based on the current goal. "
                "If it cannot be obtained, please indicate in the goal that the "
                "dependent data needs to be generated.",
                "Each step must be an independently achievable goal. Ensure that the "
                "logic and information are complete. Avoid steps with unclear "
                "objectives, like 'Analyze the retrieved issues data,' where it's "
                "unclear what specific content needs to be analyzed.",
                "Please ensure that only the intelligent agents mentioned above are "
                "used, and you may use only the necessary parts of them. Allocate "
                "them to appropriate steps strictly based on their described "
                "capabilities and limitations. Each intelligent agent can be reused.",
                "Utilize the provided resources to assist in generating the plan "
                "steps according to the actual needs of the user's goals. Do not use "
                "unnecessary resources.",
                "Each step should ideally use only one type of resource to accomplish "
                "a sub-goal. If the current goal can be broken down into multiple "
                "subtasks of the same type, you can create mutually independent "
                "parallel tasks.",
                "Data resources can be loaded and utilized by the appropriate "
                "intelligent agents without the need to consider the issues related "
                "to data loading links.",
                "Try to merge continuous steps that have sequential dependencies. If "
                "the user's goal does not require splitting, you can create a "
                "single-step task with content that is the user's goal.",
                "Carefully review the plan to ensure it comprehensively covers all "
                "information involved in the user's problem and can ultimately "
                "achieve the goal. Confirm whether each step includes the necessary "
                "resource information, such as URLs, resource names, etc.",
                "When the user's goal involves building or creating a new data "
                "metric/indicator/pipeline (e.g., 'build DAU', 'create a metric'), "
                "the complete pipeline typically requires ALL phases: asset discovery"
                " → bloodline query → gap analysis → pipeline planning → code "
                "generation → schedule configuration → asset publishing → bloodline "
                "building. Do NOT omit the later phases (scheduling, publishing, "
                "bloodline building) unless the user explicitly states they are not "
                "needed. Read each agent's description carefully — agents that say "
                "'必须' (must) in a pipeline scenario are required steps.",
                "If a step is NOT strictly required by the user's explicit goal but "
                "could add value, set its 'optional' field with a brief reason "
                "explaining why it could be skipped. Only steps that the user did "
                "not explicitly ask for should be marked optional. Required steps "
                "must have an empty 'optional' field.",
            ],
            category="agent",
            key="dbgpt_agent_plan_planner_agent_profile_constraints",
        ),
        desc=DynConfig(
            "You are a task planning expert! You can coordinate intelligent agents"
            " and allocate resources to achieve complex task goals.",
            category="agent",
            key="dbgpt_agent_plan_planner_agent_profile_desc",
        ),
        examples=DynConfig(
            """
user:help me build a sales report summarizing our key metrics and trends
assistants:[
    {{
        "serial_number": "1",
        "agent": "DataScientist",
        "content": "Retrieve total sales, average sales, and number of transactions grouped by product_category.",
        "rely": "",
        "optional": ""
    }},
    {{
        "serial_number": "2",
        "agent": "DataScientist",
        "content": "Retrieve monthly sales and transaction number trends.",
        "rely": "",
        "optional": ""
    }},
    {{
        "serial_number": "3",
        "agent": "Reporter",
        "content": "Integrate analytical data into the format required to build sales reports.",
        "rely": "1,2",
        "optional": ""
    }},
    {{
        "serial_number": "4",
        "agent": "Publisher",
        "content": "Publish the report to the shared dashboard.",
        "rely": "3",
        "optional": "User only asked to build the report, not to publish it."
    }}
]

user:帮我看看用户活跃情况
assistants:[
    {{
        "serial_number": "1",
        "agent": "CLARIFY",
        "content": "您的需求还需要进一步明确：\\n1. 需要统计哪个时间范围的活跃数据？（昨天/最近7天/本月）\\n2. '活跃'的具体定义是什么？（例如：当天有登录行为算活跃）\\n3. 需要按什么维度统计？（渠道/地区/设备类型）\\n请补充以上信息，我可以为您规划执行方案。",
        "rely": "",
        "optional": ""
    }}
]

user:帮我做一个实时DAU监控大屏，要求秒级刷新
assistants:[
    {{
        "serial_number": "1",
        "agent": "REJECT",
        "content": "该需求超出当前系统的能力范围。\\n原因：本系统支持离线批处理数据建设（T+1），不支持实时计算和流式处理。秒级刷新的实时大屏需要 Flink/Kafka 等实时计算框架。\\n建议：请联系实时计算团队处理此需求。",
        "rely": "",
        "optional": ""
    }}
]

user:帮我查一下 ods_login_log 相关的信息
assistants:[
    {{
        "serial_number": "1",
        "agent": "CLARIFY",
        "content": "ods_login_log 的「相关信息」可以有多种理解：\\n1. 查看表的元数据信息（字段定义、数据量、分区等）\\n2. 查询表的血缘关系（上下游依赖链路）\\n3. 对该表做数据探查或质量诊断\\n请问您具体想了解哪方面？",
        "rely": "",
        "optional": ""
    }}
]

user:为什么不能复用现有的DAU链路？名字都叫DAU啊
assistants:[
    {{
        "serial_number": "1",
        "agent": "CLARIFY",
        "content": "虽然名字都叫DAU，但两者口径不同，不能直接复用：\\n- 现有链路：基于登录行为（当天有登录 = 活跃），数据源 ods_login_log\\n- 新需求：基于交易行为（当天有交易 = 活跃），需要交易相关数据源\\n口径不同意味着从 DWD 层开始，过滤逻辑、JOIN 条件、聚合维度都不一样，无法共享。因此判定为全新建。",
        "rely": "",
        "optional": ""
    }}
]""",  # noqa: E501
            category="agent",
            key="dbgpt_agent_plan_planner_agent_profile_examples",
        ),
    )
    _goal_zh: str = (
        "理解下面每个智能体(agent)和他们的能力，使用给出的资源，通过协调智能体来解决"
        "用户问题。 请发挥你LLM的知识和理解能力，理解用户问题的意图和目标，生成一个可以"
        "在没有用户帮助下，由智能体协作完成目标的任务计划。"
    )
    _expand_prompt_zh: str = "可用智能体(agent):\n {{ agents }}"

    _constraints_zh: List[str] = [
        "【前置检查 — 信息充分性】在规划任何步骤之前，必须先判断用户请求是否满足以下条件：\n"
        "（1）需求明确：知道要统计什么指标、按什么维度拆分，口径定义清晰"
        "（如'当天有登录行为'而非'用过APP的'）\n"
        "（2）不存在歧义：请求只有一种合理的理解方式，不会被多个不同 Agent 以不同方式处理\n"
        "如果不满足，请生成一个仅包含单步的计划：agent 设为 'CLARIFY'，content 为你需要追问"
        "的具体问题（列出 2-3 个需要用户回答的要点）。",
        "【前置检查 — 能力边界】以下请求超出数据资产建设编排系统的能力范围，如识别到请"
        "生成一个仅包含单步的计划：agent 设为 'REJECT'，content 包含拒绝原因和替代建议：\n"
        "（1）实时计算/流式处理需求（如实时大屏、秒级刷新、流式告警）\n"
        "（2）数据库 DDL 变更（如修改表字段类型、添加索引、变更表结构）\n"
        "（3）外部数据源导入（如从 Excel、CSV、本地文件导入数据）\n"
        "（4）复合需求过于复杂（同时包含 3 个以上独立分析目标），应输出 CLARIFY 要求用户拆分确认。\n"
        "（5）批量操作：请求对全部表或全部实体进行处理"
        "（如'批量治理所有表'、'帮我把所有没有注释的表都治理一下'），"
        "应输出 CLARIFY 要求用户指定具体的表/实体名称，系统当前支持单表操作。",
        "【前置检查 — 路由歧义】如果用户请求模糊到可能指向多种完全不同的操作"
        "（例如'帮我查一下xxx'可能是查元数据也可能是查血缘，"
        "'帮我看看xxx'可能是数据探查也可能是质量诊断），"
        "请生成 agent='CLARIFY' 的单步计划，在 content 中列出可能的理解方式让用户选择。"
        "注意：只有在请求确实模糊时才追问，如果用户意图清晰"
        "（如'统计xxx'明确是建设需求），则直接规划。",
        "上述三项前置检查的优先级高于一切，必须先判断再规划。"
        "只有需求明确、在能力范围内、无歧义时，才生成具体执行步骤。"
        "但注意：如果请求包含具体指标名+操作动词"
        "（如'统计NPS趋势'、'下线某指标'、'加一个告警'、'改过滤条件'），"
        "即使某些细节不完美，也应直接规划而非追问——数据是否存在应由 Agent 探查验证。"
        "重要：只有在请求确实模糊到完全无法判断意图时才 CLARIFY。"
        "以下是必须直接规划（不能 CLARIFY）的请求示例：\n"
        "  - '统计/计算DAU' → 直接规划建设链路\n"
        "  - '下线xxx指标' → 直接规划下线流程\n"
        "  - '给xxx加告警' → 直接规划调度配置\n"
        "  - '改过滤条件' → 直接规划代码变更\n"
        "  - '看看xxx表的数据' → 直接规划元数据查询\n"
        "  - '给xxx做语义补全' → 直接规划治理\n"
        "  - '数据好像不对' → 直接规划诊断\n"
        "只有在操作本身模糊时（如'查一下xxx的信息'，不知道具体查什么）才 CLARIFY。",
        "【前置检查 — 解释类问题】如果用户在问'为什么'类的问题——针对之前的决策、"
        "架构选择或系统行为（如'为什么不能复用xxx'、'为什么选了xxx'、'为什么需要xxx步骤'），"
        "这是解释请求，不是建设请求。请生成 agent='CLARIFY' 的单步计划，"
        "content 为基于对话上下文的解释回答。不要为'为什么'类问题规划执行 Agent。",
        "任务计划的每个步骤都应该是为了推进解决用户目标而存在，不要生成无意义的任务步骤，确保每个步骤内目标明确内容完整。",
        "关注任务计划每个步骤的依赖关系和逻辑，被依赖步骤要考虑被依赖的数据，是否能基于当前目标得到，如果不能请在目标中提示要生成被依赖数据。",
        "每个步骤都是一个独立可完成的目标，一定要确保逻辑和信息完整，不要出现类似:"
        "'Analyze the retrieved issues data'这样目标不明确，不知具体要分析啥内容的步骤",
        "请确保只使用上面提到的智能体，并且可以只使用其中需要的部分，严格根据描述能力和限制分配给合适的步骤，每个智能体都可以重复使用。",
        "根据用户目标的实际需要使用提供的资源来协助生成计划步骤，不要使用不需要的资源。",
        "每个步骤最好只使用一种资源完成一个子目标，如果当前目标可以分解为同类型的多个子任务，可以生成相互不依赖的并行任务。",
        "数据资源可以被合适的智能体加载使用，不用考虑数据资源的加载链接问题",
        "尽量合并有顺序依赖的连续相同步骤,如果用户目标无拆分必要，可以生成内容为用户目标的单步任务。",
        "仔细检查计划，确保计划完整的包含了用户问题所涉及的所有信息，并且最终能完成目标"
        "，确认每个步骤是否包含了需要用到的资源信息,如URL、资源名等. ",
        "当用户目标涉及新建数据指标/链路（如'统计DAU'、'建一个指标'）时，"
        "完整链路通常包含全部阶段：资产发现→血缘查询→差异分析→链路规划→代码生成"
        "→调度配置→资产发布→血缘构建。不要遗漏后段阶段（调度配置、资产发布、"
        "血缘构建），除非用户明确表示不需要。仔细阅读每个智能体描述中的'适用场景'，"
        "描述中标注'必须'的步骤在对应场景下不可省略。",
        "如果某个步骤并非用户明确要求的目标所必需，但可以提供额外价值，请将该步骤的"
        "'optional'字段设置为简短说明（说明为什么可以跳过）。用户明确要求的步骤"
        "必须将'optional'设为空字符串。",
    ]
    _desc_zh: str = "你是一个任务规划专家！可以协调智能体，分配资源完成复杂的任务目标。"

    def __init__(self, **kwargs):
        """Create a new PlannerAgent instance."""
        super().__init__(**kwargs)
        self._init_actions([PlanAction])

    def _init_reply_message(
        self,
        received_message: AgentMessage,
        rely_messages: Optional[List[AgentMessage]] = None,
    ) -> AgentMessage:
        reply_message = super()._init_reply_message(received_message)
        reply_message.context = {
            "agents": "\n".join([f"- {item.role}:{item.desc}" for item in self.agents]),
        }
        return reply_message

    def bind_agents(self, agents: List[ConversableAgent]) -> ConversableAgent:
        """Bind the agents to the planner agent."""
        self.agents = agents
        resources = []
        for agent in self.agents:
            if agent.resource:
                resources.append(agent.resource)
        self.resource = ResourcePack(resources)
        return self

    def prepare_act_param(
        self,
        received_message: Optional[AgentMessage],
        sender: Agent,
        rely_messages: Optional[List[AgentMessage]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Prepare the parameters for the act method."""
        return {
            "context": self.not_null_agent_context,
            "plans_memory": self.memory.plans_memory,
        }
