"""聊天命令树与卡片渲染测试。"""

from __future__ import annotations

import asyncio

from fakes import FakeChatEvent, FakeMain
from QvQChat.chat.card_ui import Card, CardRenderer, CardViews
from QvQChat.chat.commands.registry import COMMANDS
from QvQChat.chat.commands.router import CommandRouterMixin
from QvQChat.chat.commands.spec import Access


class RouterHost(CommandRouterMixin, FakeMain):
    def __init__(self):
        super().__init__()
        self.cards = []

    async def _send_card(self, event, card):
        self.cards.append(card)


def _event(user_id: str = "u1") -> FakeChatEvent:
    return FakeChatEvent(text="", group=True, group_id="1", user_id=user_id)


def _group(key: str):
    from QvQChat.chat.commands.registry import GROUPS

    return next(group for group in GROUPS if group.key == key)


def test_member_group_hides_admin_commands():
    host = RouterHost()
    event = _event()
    asyncio.run(host._command_group(event, _group("session")))
    text = CardRenderer().text(host.cards[0])
    assert "/qvq session status" in text
    assert "/qvq session rewind" in text
    for hidden in ("/qvq session reset", "/qvq session compact", "/qvq session takeover", "/qvq session mute"):
        assert hidden not in text


def test_admin_group_shows_admin_commands():
    host = RouterHost()
    host.cfg.admins = ["u1"]
    event = _event()
    asyncio.run(host._command_group(event, _group("session")))
    text = CardRenderer().text(host.cards[0])
    assert "/qvq session reset" in text
    assert "/qvq session takeover" in text


def test_router_permission_checks_admin_and_master():
    host = RouterHost()
    event = _event()
    by_path = {spec.path: spec for spec in COMMANDS}
    assert host._command_allowed(by_path[("session", "status")], event)
    assert not host._command_allowed(by_path[("session", "reset")], event)
    assert not host._command_allowed(by_path[("memory", "clear", "profile")], event)
    host.cfg.admins = ["u1"]
    assert host._command_allowed(by_path[("session", "reset")], event)


def test_router_resolves_longest_path():
    host = RouterHost()
    spec, args = host._command_resolve(["memory", "clear", "facts", "confirm"])
    assert spec is not None and spec.path == ("memory", "clear", "facts")
    assert args == ["confirm"]
    spec, args = host._command_resolve(["session", "reset"])
    assert spec is not None and spec.path == ("session", "reset")
    assert args == []


def test_trigger_set_and_profile_clear_are_privileged():
    by_path = {spec.path: spec for spec in COMMANDS}
    assert by_path[("trigger", "set")].access is Access.ADMIN
    assert by_path[("listen",)].access is Access.ADMIN
    assert by_path[("memory", "clear", "profile")].access is Access.MASTER
    assert by_path[("memory", "clear", "facts")].access is Access.MASTER
    assert by_path[("memory", "clear", "chat")].access is Access.ADMIN


def test_card_renderer_escapes_user_text():
    card = CardViews.detail(eyebrow="test", title="<unsafe>", rows=())
    html = CardRenderer().render(card)
    assert "&lt;unsafe&gt;" in html
    assert "<unsafe>" not in html
    assert "<unsafe>" in CardRenderer().text(card)


def test_policy_commands_are_admin_gated():
    by_path = {spec.path: spec for spec in COMMANDS}
    assert by_path[("policy",)].access is Access.MEMBER
    assert by_path[("policy", "priority")].access is Access.ADMIN
    assert by_path[("policy", "lowtoken")].access is Access.ADMIN
    assert by_path[("policy", "budget")].access is Access.ADMIN


def test_home_card_lists_all_groups():
    host = RouterHost()
    event = _event()
    asyncio.run(host._command_home(event))
    text = CardRenderer().text(host.cards[0])
    for group in ("session", "agent", "automation", "system"):
        assert f"/qvq help {group}" in text
