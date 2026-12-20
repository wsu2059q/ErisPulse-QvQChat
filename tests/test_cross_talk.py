"""bot 互聊（拟人化）：兄弟 bot 的消息默认可参与对话（连锁 3 轮收口）；
关闭开关只旁听；同账户重复投递去重不影响跨账户各回各的。"""

import asyncio

from QvQChat.Main import Main

from fakes import FakeChatEvent


def make_main(**overrides):
    from test_aggregate import make_main as base

    overrides.setdefault("aggregate_window", 0.01)
    return base(**overrides)


def _setup_bots(main):
    main.sdk.adapter.bots = {"amer": {"status": "running"}, "iris": {"status": "running"}}


async def _send(main, account, user_id, text, at=True):
    ev = FakeChatEvent(
        text=text, group=True, group_id="1", user_id=user_id,
        user_name=user_id, at=at, account=account,
    )
    await Main._on_message(main, ev)
    await asyncio.sleep(0.3)
    return ev


async def test_sibling_mention_triggers_reply():
    """用户 @ amer → amer 回；之后 iris（兄弟 bot）@ amer → 互聊触发。"""
    main = make_main()
    _setup_bots(main)
    await _send(main, "amer", "user1", "都出来玩", at=True)
    assert len(main.captured) == 1
    await _send(main, "amer", "iris", "带我一个喵", at=True)
    assert len(main.captured) == 2


async def test_chain_cap_after_three_rounds():
    """连续兄弟 bot 触发超过 3 轮：收口不回，等真人发言重置。"""
    main = make_main()
    _setup_bots(main)
    await _send(main, "amer", "user1", "开工", at=True)  # 真人
    for i in range(3):
        await _send(main, "amer", "iris", f"聊第{i}句", at=True)
    assert len(main.captured) == 4  # 真人 1 + 兄弟 3
    await _send(main, "amer", "iris", "第四句还想聊", at=True)
    assert len(main.captured) == 4  # 第 4 轮被收口
    await _send(main, "amer", "user1", "我来啦", at=True)  # 真人重置
    assert len(main.captured) == 5


async def test_cross_talk_off_lurks_siblings():
    main = make_main(bot_cross_talk=False)
    _setup_bots(main)
    await _send(main, "amer", "user1", "开工", at=True)
    n = len(main.captured)
    await _send(main, "amer", "iris", "带我玩", at=True)
    assert len(main.captured) == n  # 兄弟 bot 消息只旁听


async def test_observe_payload_marks_sibling():
    main = make_main()
    _setup_bots(main)
    await _send(main, "amer", "iris", "在吗", at=True)
    payload = next(d for e, d in main.sdk.lifecycle.emitted if e == "qvq.observe")
    assert payload["sender_is_bot"] is True


def test_self_event_matches_stable_self_user_id_with_account_name():
    from QvQChat.chat.inbox_parts.common import is_self_event

    class EchoEvent(FakeChatEvent):
        def get_self_user_id(self):
            return "643319481"

        def get_self_account_id(self):
            return "Amer"

    main = make_main()
    ev = EchoEvent(text="回声", group=True, group_id="1", user_id="643319481", account="Amer")
    assert is_self_event(main.cfg, main.sdk, ev) is True


async def test_same_account_duplicate_dropped():
    main = make_main()
    _setup_bots(main)
    await _send(main, "amer", "user1", "查个角色", at=True)
    n = len(main.captured)
    ev2 = FakeChatEvent(text="查个角色", group=True, group_id="1", user_id="user1",
                        at=True, account="amer")
    ev2.get = lambda key, default=None: {"message_id": "M123"}.get(key, default)
    await Main._on_message(main, ev2)  # 同 message_id：适配器重试，丢弃
    assert len(main.captured) == n
# 新 message_id + 新文本 = 人类新消息：正常回答（同文本 6 秒内会被既有重复保护拦截，属预期）
    ev3 = FakeChatEvent(text="查个角色第二章", group=True, group_id="1", user_id="user1",
                        at=True, account="amer")
    ev3.get = lambda key, default=None: {"message_id": "M124"}.get(key, default)
    await Main._on_message(main, ev3)
    await asyncio.sleep(0.3)
    assert len(main.captured) == n + 1, main.logger.records[-6:]


async def test_two_accounts_each_reply():
    """两个账户各收一份各自回（预期行为，不互相压制）。"""
    main = make_main()
    _setup_bots(main)
    await _send(main, "amer", "user1", "都来查这个角色", at=True)
    await _send(main, "iris", "user1", "都来查这个角色", at=True)
    assert len(main.captured) == 2, main.logger.records[-6:]


async def test_sibling_bot_message_is_marked_as_bot_in_history_and_scene():
    from QvQChat import texts

    main = make_main()
    _setup_bots(main)
    await _send(main, "amer", "user1", "开工", at=True)
    await _send(main, "amer", "iris", "带我一个喵", at=True)
    contexts = await main.sessions.get_contexts("onebot11:group:1@amer")
    bot_msg = [c for c in contexts if c.get("role") == "user" and c.get("sender") == "iris"][-1]
    assert bot_msg.get("sender_is_bot") is True
    assert "iris(iris)[bot]:" in str(bot_msg.get("content"))
    second = main.captured[-1]
    assert "iris(iris)[bot]" in second["messages"][-1]["content"]
    assert texts.t("scene_current_bot", name="iris", id="iris") in second["system"]


async def test_scene_self_identity_uses_self_nickname_not_sender_nickname():
    from QvQChat import texts

    class SelfEvent(FakeChatEvent):
        def get_self_user_id(self):
            return "643319481"

        def get_self_account_id(self):
            return "Amer"

        def get_self_info(self):
            return {"user_id": "643319481", "account_id": "Amer", "nickname": "小喵"}

    main = make_main()
    main.sdk.adapter.bots = {"643319481": {"status": "running"}, "1325859446": {"status": "running"}}
    ev = SelfEvent(
        text="在吗", group=True, group_id="1", user_id="user1",
        user_name="小eris的专属铲屎官", at=True, account="Amer",
    )
    await Main._on_message(main, ev)
    await asyncio.sleep(0.3)
    system = main.captured[0]["system"]
    assert texts.t("scene_self_identity", user_id="643319481", nickname="小喵", account="Amer") in system
    assert "昵称：小eris的专属铲屎官" not in system


async def test_scene_mentions_identify_self_and_sibling_bot():
    from QvQChat import texts

    class MentionEvent(FakeChatEvent):
        def get_self_user_id(self):
            return "643319481"

        def get_self_account_id(self):
            return "Amer"

        def get_self_info(self):
            return {"user_id": "643319481", "account_id": "Amer", "nickname": "小喵"}

        def get_message(self):
            return [
                {"type": "mention", "data": {"user_id": "643319481"}},
                {"type": "mention", "data": {"user_id": "1325859446"}},
                {"type": "text", "data": {"text": "在吗"}},
            ]

    main = make_main()
    main.sdk.adapter.bots = {
        "643319481": {"status": "running", "info": {"nickname": "小喵"}},
        "1325859446": {"status": "running", "info": {"nickname": "小eris"}},
    }
    ev = MentionEvent(
        text="在吗", group=True, group_id="1", user_id="user1",
        user_name="群友", at=True, account="Amer",
    )
    await Main._on_message(main, ev)
    await asyncio.sleep(0.3)
    system = main.captured[0]["system"]
    assert texts.t("scene_mention_self", id="643319481") in system
    assert "@小eris(1325859446)[bot]" in system
