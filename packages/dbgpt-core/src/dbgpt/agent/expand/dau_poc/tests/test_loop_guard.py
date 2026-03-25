"""Loop Guard 回归测试。

回归场景：会话 A 完成后，用户发确认类短消息（"没问题""方案确认"等），
系统应拦截而非创建新会话重新规划，避免 PipelinePlanning 无限循环。

Bug 复现条件：
1. 会话 _1 正常走完 → state=complete
2. 用户发"方案确认" → 被当成新需求 → 创建会话 _2
3. Planner 把确认消息当新需求 → 规划 PipelinePlanning + CodeGeneration
4. PipelinePlanning ask_user=True → 用户确认 → 创建 _3 → 死循环

修复：controller.agent_chat_v2 中加入 Loop Guard，拦截确认消息。
"""

import pytest


class TestConfirmationMessageDetection:
    """验证 _is_confirmation_message 的匹配准确性。"""

    @pytest.fixture(autouse=True)
    def _import_fn(self):
        # 延迟导入，避免 controller 模块初始化时拉起整个 app
        from dbgpt_serve.agent.agents.controller import _is_confirmation_message

        self.is_confirm = _is_confirmation_message

    # ── 应拦截的确认消息 ──

    @pytest.mark.parametrize(
        "msg",
        [
            "确认",
            "没问题",
            "方案没问题",
            "方案确认",
            "好的",
            "可以",
            "OK",
            "ok",
            "通过",
            "同意",
            "没有问题",
            "确定",
            "好",
            "是的",
            "行",
            "嗯",
            "对",
            "继续",
            "下一步",
            "proceed",
            "yes",
            "sure",
            "lgtm",
            "LGTM",
            "approved",
            "approve",
        ],
    )
    def test_should_intercept(self, msg):
        assert self.is_confirm(msg), f"应拦截确认消息: '{msg}'"

    @pytest.mark.parametrize(
        "msg",
        [
            "  确认  ",
            "  没问题\n",
            "\t好的\t",
        ],
    )
    def test_should_intercept_with_whitespace(self, msg):
        assert self.is_confirm(msg), f"带空白的确认消息应被拦截: '{msg}'"

    # ── 不应拦截的正常请求 ──

    @pytest.mark.parametrize(
        "msg",
        [
            "帮我统计昨天各渠道DAU",
            "我需要一个新的数据报表",
            "确认方案并开始执行数据治理全流程",
            "请把调度时间改成凌晨3点",
            "方案没问题，但是要加一个字段",
            "帮我查一下血缘关系",
            "",
            "这个方案我觉得还需要修改一下DWD层的字段设计",
        ],
    )
    def test_should_not_intercept(self, msg):
        assert not self.is_confirm(msg), f"正常请求不应被拦截: '{msg}'"

    def test_long_confirmation_not_intercepted(self):
        """超过 20 字符的确认消息不应被拦截（可能包含附加指令）。"""
        long_msg = "没问题，但是请把调度时间改成凌晨三点"
        assert not self.is_confirm(long_msg)


class TestLoopGuardIntegration:
    """验证 Loop Guard 在 agent_chat_v2 中的集成行为。

    通过 mock 数据库层，模拟会话完成后用户发确认消息的场景。
    """

    @pytest.fixture
    def mock_controller_deps(self):
        """构造最小化的 controller 依赖 mock。"""
        from unittest.mock import MagicMock

        from dbgpt.agent.core.schema import Status

        # 模拟 gpts_conversations DAO
        mock_conv_entity = MagicMock()
        mock_conv_entity.conv_id = "test-conv_1"
        mock_conv_entity.state = Status.COMPLETE.value
        mock_conv_entity.gpts_name = "test-app"

        mock_conv_dao = MagicMock()
        mock_conv_dao.get_like_conv_id_asc.return_value = [mock_conv_entity]

        return {
            "conv_entity": mock_conv_entity,
            "conv_dao": mock_conv_dao,
        }

    @pytest.mark.asyncio
    async def test_loop_guard_blocks_confirmation_after_complete(
        self, mock_controller_deps
    ):
        """会话 complete + 确认消息 → 应返回"已完成"提示，不创建新计划。"""
        from dbgpt_serve.agent.agents.controller import (
            MultiAgents,
            _format_vis_msg,
        )

        controller = MultiAgents.__new__(MultiAgents)
        controller.gpts_conversations = mock_controller_deps["conv_dao"]

        chunks = []
        async for item in controller.agent_chat_v2(
            conv_id="test-conv",
            new_order=2,
            gpts_name="test-app",
            user_query="没问题",
        ):
            chunks.append(item)

        # 应该返回 2 个 chunk：提示消息 + [DONE]
        assert len(chunks) == 2, f"Loop Guard 应返回 2 个 chunk，实际 {len(chunks)}"

        # 第一个 chunk 包含"已完成"提示
        _, msg_chunk, _ = chunks[0]
        assert "已全部完成" in msg_chunk, "应包含完成提示"

        # 第二个 chunk 是 [DONE]
        _, done_chunk, _ = chunks[1]
        assert "[DONE]" in done_chunk

    @pytest.mark.asyncio
    async def test_loop_guard_allows_real_request_after_complete(
        self, mock_controller_deps
    ):
        """会话 complete + 正常请求 → 不应被 Loop Guard 拦截。"""
        from unittest.mock import MagicMock

        from dbgpt_serve.agent.agents.controller import MultiAgents

        controller = MultiAgents.__new__(MultiAgents)
        controller.gpts_conversations = mock_controller_deps["conv_dao"]

        # 模拟 app_detail 返回
        mock_app = MagicMock()
        mock_app.team_mode = "auto_plan"
        mock_app.keep_start_rounds = 0
        mock_app.keep_end_rounds = 0
        controller.gpts_app = MagicMock()
        controller.gpts_app.app_detail.return_value = mock_app

        # 正常请求应该继续走创建新会话逻辑，
        # 会在 gpts_conversations.add() 之后因缺少完整环境报错，
        # 但至少说明没被 Loop Guard 拦截。
        with pytest.raises(Exception):
            async for _ in controller.agent_chat_v2(
                conv_id="test-conv",
                new_order=2,
                gpts_name="test-app",
                user_query="帮我统计昨天各渠道DAU",
            ):
                pass
        # 验证调了 app_detail（说明通过了 Loop Guard 进入新会话逻辑）
        controller.gpts_app.app_detail.assert_called_once()
