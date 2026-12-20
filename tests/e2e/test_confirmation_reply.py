"""聊天内确认的端到端测试：真实框架、真实模块、真实的分发队列。

需要真实框架状态，默认跳过。运行方式：在临时目录下执行
``QVQ_E2E=1 uv run --project <仓库路径> pytest <仓库路径>/tests/e2e``。
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from typing import Any

import pytest
from ErisPulse.Core.Event.wrapper import Event
from ErisPulse_Testing import TestBot, create_message_event

pytestmark = pytest.mark.skipif(
    not os.environ.get("QVQ_E2E"),
    reason="端到端测试需要真实框架状态：设置 QVQ_E2E=1 并在临时目录下运行",
)

CONFIRM_TIMEOUT = 3.0


@pytest.fixture
async def loaded() -> AsyncIterator[tuple[TestBot, Any]]:
    import QvQChat

    async with TestBot() as bot:
        await bot.load_module(QvQChat.Main)
        yield bot, bot_module()


def bot_module() -> Any:
    from ErisPulse import module

    instance = module.get("QvQChat")
    assert instance is not None
    return instance


async def ask_for_confirmation(bot: TestBot, main: Any, *, group_id: str | None = None) -> asyncio.Task[bool]:
    """以真实模块的聊天确认函数发起一次确认，返回其任务。"""
    event = Event(create_message_event("帮我执行那条命令", group_id=group_id))
    chat_key = main._chat_key_of(event)
    context = main._chat_ctx(event, chat_key)
    return asyncio.ensure_future(main._chat_confirmer(context, "确认执行吗？", timeout=CONFIRM_TIMEOUT))


@pytest.mark.parametrize("group_id", [None, "g1"], ids=["private", "group"])
async def test_confirmation_reply_reaches_the_waiter(loaded: tuple[TestBot, Any], group_id: str | None) -> None:
    bot, main = loaded
    confirming = await ask_for_confirmation(bot, main, group_id=group_id)
    for _ in range(20):
        await asyncio.sleep(0.05)
        if bot.replies:
            break
    bot.assert_replied(contains="确认执行吗？")
    bot.clear_replies()

    await bot.send_message("是", group_id=group_id)

    assert await asyncio.wait_for(confirming, CONFIRM_TIMEOUT + 5) is True


async def test_unrelated_message_does_not_answer_the_confirmation(loaded: tuple[TestBot, Any]) -> None:
    bot, main = loaded
    confirming = await ask_for_confirmation(bot, main)
    for _ in range(20):
        await asyncio.sleep(0.05)
        if bot.replies:
            break
    bot.clear_replies()

    await bot.send_message("今天天气怎么样")
    await asyncio.sleep(0.5)

    assert not confirming.done(), "无关消息不应被当作确认的回答"
    confirming.cancel()


async def test_declining_word_is_returned_as_not_confirmed(loaded: tuple[TestBot, Any]) -> None:
    bot, main = loaded
    confirming = await ask_for_confirmation(bot, main)
    for _ in range(20):
        await asyncio.sleep(0.05)
        if bot.replies:
            break
    bot.clear_replies()

    await bot.send_message("不")

    assert await asyncio.wait_for(confirming, CONFIRM_TIMEOUT + 5) is False
