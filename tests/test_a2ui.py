"""A2UI：声明式界面校验、工具事件、实时流与消息持久化。"""

import asyncio

import pytest

from fakes import FakeMain, make_ctx
from QvQChat.agent.tools import ToolRegistry
from QvQChat.conversation.service import ConversationService
from QvQChat.core.a2ui import normalize_surface
from QvQChat.runtime.live import LiveRegistry, bind
from QvQChat.tools_builtin import a2ui
from QvQChat.agent.runner import AgentRunner
from QvQChat.runtime.services import ServiceMixin


def test_normalize_surface_builds_tree_with_defaults():
    surface = normalize_surface(
        {
            "title": "天气",
            "extra": "dropped",
            "components": [
                {
                    "type": "card",
                    "title": "北京",
                    "children": [
                        {"type": "row", "children": [{"type": "text", "text": "晴"}, {"type": "badge", "text": "22°C"}]},
                        {
                            "type": "table",
                            "columns": ["时段", "温度"],
                            "rows": [["上午", "20"], ["下午", "24"]],
                            "caption": "今日",
                        },
                        {"type": "button", "label": "刷新", "prompt": "刷新北京天气", "variant": "primary"},
                        {
                            "type": "form",
                            "fields": [
                                {"type": "input", "id": "city", "label": "城市", "required": True},
                                {"type": "select", "id": "unit", "options": ["C", {"label": "华氏", "value": "F"}]},
                                {"type": "checkbox", "id": "detail", "label": "详细"},
                            ],
                            "submit": {"label": "查询", "prompt": "查询 {{city}}，单位 {{unit}}"},
                        },
                    ],
                }
            ],
        }
    )
    assert surface["title"] == "天气"
    card = surface["components"][0]
    assert card["type"] == "card" and card["title"] == "北京"
    text, badge = card["children"][0]["children"]
    assert text == {"type": "text", "text": "晴", "variant": "body", "tone": "default"}
    assert badge == {"type": "badge", "text": "22°C", "tone": "default"}
    table = card["children"][1]
    assert table["columns"] == ["时段", "温度"] and table["caption"] == "今日"
    button = card["children"][2]
    assert button["variant"] == "primary" and button["disabled"] is False
    form = card["children"][3]
    assert [field["id"] for field in form["fields"]] == ["city", "unit", "detail"]
    assert form["fields"][1]["options"] == [{"label": "C", "value": "C"}, {"label": "华氏", "value": "F"}]
    assert form["submit"] == {"label": "查询", "prompt": "查询 {{city}}，单位 {{unit}}", "variant": "primary"}


@pytest.mark.parametrize(
    ("raw", "match"),
    [
        ({"components": []}, "non-empty"),
        ({"components": [{"type": "html", "text": "<b>x</b>"}]}, "type must be one of"),
        ({"components": [{"type": "button", "label": "x", "prompt": "{{missing}}"}]}, "unknown field"),
        ({"components": [{"type": "image", "src": "javascript:alert(1)"}]}, "must use http"),
        ({"components": [{"type": "image", "src": "//evil.example/x.png"}]}, "must use http"),
        ({"components": [{"type": "image", "src": "data:text/html;base64,PHNjcmlwdD4="}]}, "must use http"),
        ({"components": [{"type": "table", "columns": ["a", "b"], "rows": [["only-one"]]}]}, "2 cells"),
        (
            {
                "components": [
                    {
                        "type": "form",
                        "fields": [{"type": "input", "id": "city"}],
                        "submit": {"label": "go", "prompt": "go {{other}}"},
                    }
                ]
            },
            "unknown field",
        ),
        (
            {
                "components": [
                    {
                        "type": "form",
                        "fields": [{"type": "input", "id": "city"}, {"type": "input", "id": "city"}],
                        "submit": {"label": "go", "prompt": "go {{city}}"},
                    }
                ]
            },
            "duplicates field",
        ),
        (
            {"components": [{"type": "row", "children": [{"type": "row", "children": [
                {"type": "row", "children": [{"type": "row", "children": [{
                    "type": "row", "children": [{"type": "row", "children": [{"type": "divider"}]}]
                }]}]}
            ]}]}]},
            "nesting exceeds",
        ),
    ],
)
def test_normalize_surface_rejects_malformed_or_unsafe(raw, match):
    with pytest.raises(ValueError, match=match):
        normalize_surface(raw)


async def test_a2ui_tool_collects_surface_and_emits_ui_event():
    registry = ToolRegistry()
    a2ui.register(registry, FakeMain())
    ctx = make_ctx(origin="dashboard")
    events = []

    async def emit(evt):
        events.append(evt)

    ctx.on_tool_event = emit
    out = await registry.invoke("a2ui", {"title": "T", "components": [{"type": "text", "text": "hi"}]}, ctx)
    assert "A2UI" in out
    assert len(ctx.ui_surfaces) == 1
    assert ctx.ui_surfaces[0]["title"] == "T"
    assert events and events[0]["kind"] == "ui"
    assert events[0]["surface"] == ctx.ui_surfaces[0]
    tool = registry.get("a2ui")
    assert tool is not None and tool.access == "safe"

    meta: dict = {}
    bad = await registry.invoke("a2ui", {"components": [{"type": "unknown"}]}, ctx, meta=meta)
    assert "error" in bad.lower() or "failed" in bad.lower()
    assert meta.get("error") is True
    assert len(ctx.ui_surfaces) == 1


async def test_a2ui_tool_only_renders_in_dashboard_origin():
    registry = ToolRegistry()
    a2ui.register(registry, FakeMain())
    ctx = make_ctx(origin="chat")
    out = await registry.invoke("a2ui", {"components": [{"type": "text", "text": "hi"}]}, ctx)
    assert "Dashboard" in out
    assert ctx.ui_surfaces == []


def test_live_bind_publishes_ui_surface_segment():
    reg = LiveRegistry()
    live = reg.start("s1")
    queue = asyncio.Queue()
    live.subscribers.add(queue)
    on_delta, on_reset, on_tool_event, on_reasoning = bind(live)
    surface = {"title": "T", "components": [{"type": "text", "text": "hi"}]}

    async def drive():
        await on_delta("先说一句")
        await on_tool_event({"phase": "start", "step_id": "s0", "name": "a2ui", "arguments": "{}"})
        await on_tool_event({"kind": "ui", "phase": "ui", "name": "a2ui", "surface": surface})
        await on_tool_event({"phase": "end", "step_id": "s0", "name": "a2ui", "output": "ok", "ms": 3})

    asyncio.run(drive())
    assert any(seg.get("type") == "ui" and seg.get("surface") == surface for seg in live.segments)
    events = []
    while not queue.empty():
        events.append(queue.get_nowait())
    assert ("ui", surface) in events
    text, _trace, _rounds = live.partial_record()
    assert text == "先说一句"


async def test_finalize_persists_ui_surface_meta():
    main = FakeMain()
    manager = ConversationService(main)
    key = "dashboard:private:s1"
    await manager.append_user(key, "给我一个卡片")
    surface = normalize_surface(
        {
            "title": "确认",
            "components": [
                {"type": "text", "text": "继续吗？"},
                {"type": "button", "label": "继续", "prompt": "继续"},
            ],
        }
    )
    await manager.finalize(key, "请看卡片", ui=[surface])
    entry = (await manager.get_contexts(key))[-1]
    assert entry["meta"]["a2ui"] == [surface]

    await manager.finalize(key, "没有卡片")
    entry2 = (await manager.get_contexts(key))[-1]
    assert "a2ui" not in (entry2.get("meta") or {})


async def test_dashboard_prompt_includes_a2ui_note():
    main = FakeMain()
    persona = {"id": "p1", "name": "测试", "system": "你是测试。"}
    dash = await main.sessions.build_system_parts(persona, chat_key="dashboard:private:abc")
    chat = await main.sessions.build_system_parts(persona, chat_key="onebot11:private:1")
    assert any(part.kind == "a2ui" for part in dash)
    assert all(part.kind != "a2ui" for part in chat)

class _ScriptedPool:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    async def chat(self, request, **kwargs):
        self.requests.append(request)
        return self.replies.pop(0)


async def test_dashboard_chat_tool_surface_is_persisted_and_streamed():
    from QvQChat.engine.base import ChatResponse, ToolCall

    main = FakeMain()
    a2ui.register(main.registry, main)
    pool = _ScriptedPool(
        [
            ChatResponse(
                content=None,
                tool_calls=[
                    ToolCall(
                        call_id="c1",
                        name="a2ui",
                        arguments={
                            "title": "确认",
                            "components": [
                                {"type": "text", "text": "继续吗？"},
                                {"type": "button", "label": "继续", "prompt": "继续"},
                            ],
                        },
                    )
                ],
            ),
            ChatResponse(content="已渲染卡片", model="mock"),
        ]
    )
    main.pool = pool
    main.runner = AgentRunner(pool, main.registry, main.cfg)
    main._lock_for = lambda chat_key, side=False: asyncio.Lock()
    events = []

    async def on_tool_event(evt):
        events.append(evt)

    key = "dashboard:private:abc"
    reply = await ServiceMixin.run_dashboard_chat(main, key, "给我一个确认卡片", on_tool_event=on_tool_event)
    assert reply == "已渲染卡片"
    last = (await main.sessions.get_contexts(key))[-1]
    assert last["role"] == "assistant"
    assert last["meta"]["a2ui"][0]["title"] == "确认"
    assert any(evt.get("kind") == "ui" for evt in events)


def test_normalize_surface_accepts_type_keyed_and_component_wrapped_nodes():
    surface = normalize_surface(
        {
            "components": [
                {
                    "card": {
                        "title": "进度",
                        "children": [
                            {"text": {"text": "第 3 题", "tone": "muted"}},
                            {"component": {"type": "badge", "badge": {"text": "5/9", "tone": "ok"}}},
                        ],
                    }
                }
            ]
        }
    )
    card = surface["components"][0]
    assert card["type"] == "card" and card["title"] == "进度"
    assert card["children"][0] == {"type": "text", "text": "第 3 题", "variant": "body", "tone": "muted"}
    assert card["children"][1] == {"type": "badge", "text": "5/9", "tone": "ok"}


def test_normalize_surface_reports_every_bad_sibling_with_a_flat_node_hint():
    with pytest.raises(ValueError) as info:
        normalize_surface(
            {"components": [{"text": {"text": "ok"}}, {"label": "x"}, {"type": "html"}]}
        )
    message = str(info.value)
    assert "components[0]" not in message
    assert "components[1] has no" in message and '"type":"text"' in message
    assert "components[2].type must be one of" in message


def test_a2ui_tool_description_states_flat_node_shape():
    registry = ToolRegistry()
    a2ui.register(registry, FakeMain())
    tool = registry.get("a2ui")
    assert tool is not None
    assert "flat object" in tool.description and '{"type":"card"' in tool.description
    assert tool.parameters["properties"]["components"]["items"]["properties"]["type"]["enum"][0] == "card"
