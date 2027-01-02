"""聊天卡片：控制台同源视觉渲染、结构化列表项与命令卡片内容。"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from fakes import FakeChatEvent, FakeMain
from QvQChat.chat.card_ui import Card, CardItem, CardMetric, CardRenderer, CardRow, CardSection, CardViews
from QvQChat.chat.commands.handlers import CommandHandlersMixin
from QvQChat.shared import texts


class HandlerHost(CommandHandlersMixin, FakeMain):
    def __init__(self):
        super().__init__()
        self.cards = []

    async def _send_card(self, event, card):
        self.cards.append(card)


def test_renderer_outputs_glass_surfaces_and_escapes_every_field():
    card = Card(
        eyebrow="QvQChat",
        title="状态 <b>",
        subtitle="onebot11:group:1",
        badge="管理员",
        badge_tone="accent",
        sections=(
            CardSection(
                title="概览",
                metrics=(CardMetric("tokens", "128,430", hint="/ 1,000,000", progress=12.8),),
                rows=(CardRow("低 token", "", badge="开启", badge_tone="ok"),),
                items=(CardItem(title="<unsafe>", body="正文", meta="t_1", badge="待办"),),
                note="提示 <i>",
            ),
        ),
        footer="页脚",
    )
    html = CardRenderer().render(card)
    for token in (
        "radial-gradient(",
        "linear-gradient(180deg,#ffffff 0%,#fbfbfd 100%)",
        "border-radius:24px",
        "&lt;unsafe&gt;",
        "&lt;b&gt;",
        "开启",
        "待办",
        "border-radius:999px;background:linear-gradient(180deg,#7fb4ff",
    ):
        assert token in html, token
    for raw in ("<unsafe>", "<b>", "<i>", ">Q</div>"):
        assert raw not in html, raw
    assert html.count("QvQChat") == 1

    labeled = CardRenderer().render(
        Card(eyebrow="命令帮助", title="会话", badge="管理员", badge_tone="accent", sections=())
    )
    assert ">QvQChat</span>" in labeled and "·" in labeled and "命令帮助" in labeled and ">管理员</span>" in labeled

    text = CardRenderer().text(card)
    assert "[开启]" in text and "[待办]" in text
    assert "  正文" in text and "  t_1" in text
    assert "128,430（/ 1,000,000）" in text


def test_home_card_uses_group_items_with_help_hint_and_count():
    card = CardViews.home([("session", "会话", "当前会话的触发、人格、策略与任务。", 8)], "管理员")
    item = card.sections[0].items[0]
    assert item.meta == "/qvq help session" and item.body
    assert item.badge == texts.t("cmd_home_group_count", count=8)
    assert "/qvq help session" in CardRenderer().text(card)


def test_result_card_badge_follows_tone():
    ok = CardViews.result("重置会话", "已重置。")
    warn = CardViews.result("没有这个命令", "输入 /qvq。", tone="warn")
    assert ok.badge == texts.t("cmd_result_done") and ok.badge_tone == "ok"
    assert warn.badge == texts.t("cmd_result_notice") and warn.badge_tone == "warn"


class _AsyncTodos:
    def __init__(self, items):
        self._items = items
        self.replaced_with: list | None = None

    async def items(self, chat_key: str):
        return list(self._items)

    async def update(self, chat_key: str, todo_id: str, status: str = ""):
        for item in self._items:
            if item.get("id") == todo_id:
                item["status"] = status
                return item
        return None

    async def replace(self, chat_key: str, contents: list):
        self.replaced_with = list(contents)
        self._items = []
        return []


def _todo_host():
    host = HandlerHost()
    host._chat_key_of = lambda event: "onebot11:group:1"
    host.sessions = SimpleNamespace(
        todos=_AsyncTodos(
            [
                {"id": "t1", "content": "整理周报", "status": "in_progress"},
                {"id": "t2", "content": "检查任务", "status": "completed"},
                {"id": "t3", "content": "回消息", "status": "pending"},
            ]
        )
    )
    return host


def test_todo_card_awaits_store_and_renders_status_items():
    host = _todo_host()
    asyncio.run(host._h_todo(FakeChatEvent(text="", group=True, group_id="1", user_id="u1"), []))
    card = host.cards[0]
    marks = [(item.badge_tone, item.title) for item in card.sections[0].items]
    assert marks == [("accent", "整理周报"), ("ok", "检查任务"), ("neutral", "回消息")]
    assert all(item.meta for item in card.sections[0].items)


def test_todo_done_updates_then_rereads_list():
    host = _todo_host()
    event = FakeChatEvent(text="", group=True, group_id="1", user_id="u1")
    asyncio.run(host._h_todo_done(event, ["t3"]))
    card = host.cards[-1]
    assert next(item for item in card.sections[0].items if item.meta == "t3").badge_tone == "ok"


def test_todo_clear_requires_confirm_then_clears():
    host = _todo_host()
    event = FakeChatEvent(text="", group=True, group_id="1", user_id="u1")
    asyncio.run(host._h_todo_clear(event, []))
    assert host.cards[-1].badge_tone == "warn"
    asyncio.run(host._h_todo_clear(event, ["confirm"]))
    assert host.sessions.todos.replaced_with == []
    assert host.cards[-1].badge_tone == "ok"


def test_job_item_maps_status_to_tone_and_label():
    item = CommandHandlersMixin._job_item({"status": "error", "task": "抓取", "error": "timeout", "sub_key": "s1"})
    assert (item.badge_tone, item.badge, item.body, item.meta) == (
        "err",
        texts.t("card_job_error"),
        "timeout",
        "s1",
    )
    paused = CommandHandlersMixin._task_item({"name": "晨报", "prompt": "推送", "next_run": 0, "enabled": False})
    assert paused.title == "晨报" and paused.badge == texts.t("card_paused")
