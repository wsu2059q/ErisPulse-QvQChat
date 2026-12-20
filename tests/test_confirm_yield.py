"""聊天内确认的让路：回答挂起确认的消息不被认领，其余消息照常处理；
确认等待期间登记 (会话键, 用户 id)，等待结束即清除。"""

import asyncio

from fakes import FakeChatEvent, make_ctx
from test_aggregate import make_main

from QvQChat.Main import Main
from QvQChat.chat.inbox import CONFIRM_WORDS
from QvQChat.core.constants import CONFIRM_NO_WORDS


async def _private(main, text, user_id="u1"):
    ev = FakeChatEvent(text=text, group=False, user_id=user_id)
    await Main._on_message(main, ev)
    return ev


async def test_reply_to_pending_confirmation_is_not_claimed():
    main = make_main(aggregate_window=0.01)
    probe = FakeChatEvent(text="在吗", group=False, user_id="u1")
    main.rt.pending_confirms.add((main._chat_key_of(probe), "u1"))

    reply = await _private(main, "是")
    await asyncio.sleep(0.05)

    assert reply.claimed is False, "回答挂起确认的消息应让给框架的等待方"
    assert not main.captured


async def test_other_messages_are_still_claimed_while_a_confirmation_is_pending():
    main = make_main(aggregate_window=0.01)
    probe = FakeChatEvent(text="在吗", group=False, user_id="u1")
    main.rt.pending_confirms.add((main._chat_key_of(probe), "u1"))

    unrelated = await _private(main, "今天天气怎么样")
    from_other_user = await _private(main, "是", user_id="u2")

    assert unrelated.claimed and from_other_user.claimed


async def test_answers_pending_confirm_matches_yes_and_no_words_only():
    main = make_main()
    main.rt.pending_confirms.add(("k", "u1"))
    check = main._answers_pending_confirm

    assert check("k", "u1", " 是 ") and check("k", "u1", "不") and check("k", "u1", "NO")
    assert not check("k", "u1", "也许") and not check("k", "u2", "是") and not check("zz", "u1", "是")


class _Event:
    """记录 confirm / reply / wait_reply 调用的事件桩。"""

    def __init__(self, result=None, error=None, wait_reply_result=None, with_confirm=True):
        self.result = result
        self.error = error
        self.wait_reply_result = wait_reply_result
        self.calls = []
        self.replies = []
        if not with_confirm:
            self.confirm = None  # type: ignore[assignment]

    async def confirm(self, prompt=None, timeout=None, yes_words=None, no_words=None, **_):
        self.calls.append(("confirm", prompt, timeout, yes_words, no_words))
        if self.error is not None:
            raise self.error
        return self.result

    async def reply(self, content, method="Text", quote=False):
        self.replies.append(content)

    async def wait_reply(self, timeout=60):
        self.calls.append(("wait_reply", timeout))
        if self.error is not None:
            raise self.error
        return self.wait_reply_result


class _Reply:
    def __init__(self, text):
        self._text = text

    def get_alt_message(self):
        return self._text


async def _confirm(main, event, text="确认吗", timeout=7):
    ctx = make_ctx(main, event=event, chat_key="c1", user_id="u1")
    seen = []
    original = event.confirm if event.confirm else None

    async def observing_confirm(*args, **kwargs):
        seen.append(set(main.rt.pending_confirms))
        return await original(*args, **kwargs)

    if original is not None:
        event.confirm = observing_confirm  # type: ignore[assignment]
    result = await main._chat_confirmer(ctx, text, timeout)
    return result, seen


async def test_confirmer_uses_framework_confirm_with_module_word_lists():
    main = make_main()

    result, seen = await _confirm(main, _Event(result=True))

    assert result is True
    assert seen == [{("c1", "u1")}]
    assert main.rt.pending_confirms == set()


async def test_confirmer_declines_and_timeout_both_return_false():
    main = make_main()

    declined, _ = await _confirm(main, _Event(result=False))
    timed_out, _ = await _confirm(main, _Event(result=None))

    assert declined is False and timed_out is False
    assert main.rt.pending_confirms == set()


async def test_confirmer_falls_back_to_wait_reply_for_events_without_confirm():
    main = make_main()

    agreed, _ = await _confirm(main, _Event(wait_reply_result=_Reply(" 是 "), with_confirm=False))
    refused, _ = await _confirm(main, _Event(wait_reply_result=_Reply("不"), with_confirm=False))
    silent, _ = await _confirm(main, _Event(wait_reply_result=None, with_confirm=False))

    assert agreed is True and refused is False and silent is False
    assert main.rt.pending_confirms == set()


async def test_confirmer_failure_returns_false_and_clears_registration():
    main = make_main()

    result, _ = await _confirm(main, _Event(error=RuntimeError("adapter down")))

    assert result is False
    assert main.rt.pending_confirms == set()
    assert any("confirm failed" in " ".join(map(str, args)) for _, args in main.logger.records)


async def test_confirmer_without_event_object_returns_false():
    main = make_main()

    assert await main._chat_confirmer(make_ctx(main, event=None), "确认吗", 5) is False
    assert main.rt.pending_confirms == set()
