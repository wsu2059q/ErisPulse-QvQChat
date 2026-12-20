"""智能工具注入、工具目录检索与 tool_search 动态激活。"""

from __future__ import annotations

import json
from types import SimpleNamespace

from QvQChat.agent.runner import AgentRunner
from QvQChat.agent.toolcatalog import (
    TOOL_SEARCH_NAME,
    ToolSearchIndex,
    schema_name,
    schema_tokens,
    summarize_tool,
    tokenize,
)
from QvQChat.agent.toolinject import (
    ToolInjector,
    model_looks_small,
    model_matches_patterns,
    parse_search_matches,
)
from QvQChat.agent.tools import Tool, ToolRegistry
from QvQChat.engine.base import ChatResponse, ToolCall
from QvQChat.tools_builtin import toolsearch

from fakes import FakeMain, make_ctx


def schema(name: str, description: str, props: dict | None = None, required: list[str] | None = None) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": props or {},
                "required": required or [],
            },
        },
    }


def make_tool(name: str, description: str = "test tool", access: str = "safe") -> Tool:
    async def handler(ctx, **kwargs):
        return f"ran:{name}:{json.dumps(kwargs, ensure_ascii=False)}"

    return Tool(
        name=name,
        description=description,
        parameters={"type": "object", "properties": {}, "required": []},
        handler=handler,
        access=access,
    )


class InsightPool:
    """带 resolve_model 的假池：用于验证按模型自适应注入。"""

    def __init__(self, model_info: dict | None = None, responses: list[ChatResponse] | None = None):
        self.model_info = dict(model_info or {})
        self.responses = list(responses or [])
        self.requests: list = []

    def resolve_model(self, model_id=None, needs=None):
        if self.model_info:
            return dict(self.model_info)
        raise RuntimeError("no models")

    async def chat(self, request, **kwargs):
        self.requests.append(request)
        if self.responses:
            return self.responses.pop(0)
        return ChatResponse(content="final", usage={})


def catalog_of(registry: ToolRegistry) -> list[dict]:
    return [s for s in registry.llm_schemas() if schema_name(s) != TOOL_SEARCH_NAME]


# ==================== 目录检索 ====================


def test_catalog_search_hits_english_and_chinese_queries():
    schemas = [
        schema("read_file", "Read a text file from the host machine within allowed directories."),
        schema("web_search", "Search the web and return result snippets."),
        schema(
            "eco_QvQComputer_screenshot",
            "Capture the desktop screen to a PNG file; returns path.",
            {"monitor": {"type": "integer", "description": "display monitor index"}},
            ["monitor"],
        ),
        schema("send_message", "Send a message to any platform user or group."),
    ]
    index = ToolSearchIndex(schemas)
    assert schema_name(index.search("screenshot", 1)[0]) == "eco_QvQComputer_screenshot"
    assert schema_name(index.search("截图", 1)[0]) == "eco_QvQComputer_screenshot"
    assert schema_name(index.search("读取文件", 1)[0]) == "read_file"
    assert schema_name(index.search("发送消息", 1)[0]) == "send_message"
    assert index.search("zzzqqq vvvwww", 5) == []
    assert index.find("web_search") is not None
    assert "screenshot" in tokenize("eco_QvQComputer_screenshot")


def test_summarize_tool_is_compact_and_marks_required_params():
    long_desc = "Capture the screen " + "detail " * 80
    item = summarize_tool(
        schema(
            "eco_QvQComputer_screenshot",
            long_desc,
            {"monitor": {"type": "integer"}, "region": {"type": "string"}},
            ["monitor"],
        )
    )
    assert item["name"] == "eco_QvQComputer_screenshot"
    assert item["source"] == "eco"
    assert item["parameters"] == ["monitor*", "region"]
    assert len(item["summary"]) <= 141 and item["summary"].endswith("…")
    assert "parameters" not in item or isinstance(item["parameters"], list)


async def test_tool_search_handler_returns_matches_and_clamps_limit():
    main = FakeMain(tool_search_max_results=3)
    ctx = make_ctx(main, admins=["1"])
    ctx.tool_catalog = [
        schema("eco_QvQComputer_screenshot", "Capture the desktop screen to PNG"),
        schema("web_search", "Search the web for pages"),
        schema(TOOL_SEARCH_NAME, "meta"),
    ]
    out = json.loads(await toolsearch.tool_search(ctx, query="screenshot", limit=99))
    assert [item["name"] for item in out["matches"]] == ["eco_QvQComputer_screenshot"]
    assert out["total"] == 1 and out["note"]

    empty = json.loads(await toolsearch.tool_search(ctx, query="zzz-unknown", limit=5))
    assert empty["matches"] == [] and empty["total"] == 0 and empty["note"]
    blank = json.loads(await toolsearch.tool_search(make_ctx(main), query="x"))
    assert blank["matches"] == []


def test_parse_search_matches_tolerates_shapes():
    output = json.dumps({"matches": [{"name": "a"}, {"name": "a"}, "b", {"nope": 1}], "total": 2})
    assert parse_search_matches(output) == ["a", "b"]
    assert parse_search_matches("not json") == []
    assert parse_search_matches(json.dumps({"matches": "bad"})) == []


# ==================== 智能注入策略 ====================


async def test_plan_full_injection_when_under_threshold():
    main = FakeMain(tool_inject_mode="intelligent", tool_inject_threshold=5)
    registry = ToolRegistry()
    for name in ("alpha", "beta", "gamma"):
        registry.register(make_tool(name))
    runner = AgentRunner(SimpleNamespace(sdk=main.sdk), registry, main.cfg)
    plan = await runner.injector.plan(
        catalog_of(registry), system="", contexts=[], ctx=make_ctx(main, admins=["1"]), query="anything"
    )
    assert plan.reason == "under-threshold"
    assert {schema_name(s) for s in plan.active} == {"alpha", "beta", "gamma"}
    assert plan.meta_schema is None and plan.hidden == []


async def test_plan_retrieval_pins_core_system_mentions_and_loads_tool_search():
    names = ["send_message", "recall", "load_skill", "eco_QvQComputer_screenshot"] + [f"tool_{i}" for i in range(8)]
    main = FakeMain(tool_inject_mode="retrieval", tool_inject_threshold=3, tool_inject_top_k=2)
    registry = ToolRegistry()
    descriptions = {
        "send_message": "Send a message to a chat",
        "recall": "Recall the bot's last message",
        "load_skill": "Load full instructions for a skill",
        "eco_QvQComputer_screenshot": "Capture the desktop screen to a PNG file",
    }
    for name in names:
        registry.register(make_tool(name, descriptions.get(name, f"generic helper {name}")))
    toolsearch.register(registry, main)
    runner = AgentRunner(SimpleNamespace(sdk=main.sdk), registry, main.cfg)
    plan = await runner.injector.plan(
        catalog_of(registry),
        system="Use load_skill when a skill matches.",
        contexts=[],
        ctx=make_ctx(main, admins=["1"]),
        query="please capture a desktop screenshot",
    )
    active = {schema_name(s) for s in plan.active}
    assert plan.reason == "retrieval"
    assert {"send_message", "recall", "load_skill"} <= active
    assert "eco_QvQComputer_screenshot" in plan.selected
    assert TOOL_SEARCH_NAME in active and plan.meta_schema is not None
    assert plan.hidden and "eco_QvQComputer_screenshot" not in plan.hidden
    assert plan.injected_tokens > 0


async def test_plan_always_include_patterns_and_recent_tools():
    names = ["eco_Special_draw", "alpha", "beta"]
    main = FakeMain(
        tool_inject_mode="retrieval",
        tool_inject_threshold=1,
        tool_inject_top_k=1,
        tool_select_always_include=["eco_Special_*"],
    )
    registry = ToolRegistry()
    for name in names:
        registry.register(make_tool(name, "helper"))
    toolsearch.register(registry, main)
    runner = AgentRunner(SimpleNamespace(sdk=main.sdk), registry, main.cfg)
    contexts = [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "alpha", "arguments": "{}"}}],
        },
        {"role": "user", "content": "continue"},
    ]
    plan = await runner.injector.plan(
        catalog_of(registry), system="", contexts=contexts, ctx=make_ctx(main, admins=["1"]), query=""
    )
    active = {schema_name(s) for s in plan.active}
    assert {"eco_Special_draw", "alpha"} <= active
    assert "beta" in plan.hidden


async def test_plan_budget_limits_selected_tools():
    names = [f"tool_{i}" for i in range(6)]
    descriptions = [f"long description number {i} " + ("detail " * 120) for i in range(6)]
    main = FakeMain(
        tool_inject_mode="retrieval", tool_inject_threshold=1, tool_inject_top_k=10, tool_inject_budget_tokens=100
    )
    registry = ToolRegistry()
    for name, description in zip(names, descriptions):
        registry.register(make_tool(name, description))
    toolsearch.register(registry, main)
    runner = AgentRunner(SimpleNamespace(sdk=main.sdk), registry, main.cfg)
    schemas = catalog_of(registry)
    assert all(schema_tokens(item) > 100 for item in schemas)
    plan = await runner.injector.plan(
        schemas,
        system="",
        contexts=[],
        ctx=make_ctx(main, admins=["1"]),
        query="long description number",
    )
    non_meta = [s for s in plan.active if schema_name(s) != TOOL_SEARCH_NAME]
    assert len(non_meta) == 1  # 预算只容得下一个（首样本仍保留一个，避免空工具集）
    assert len(plan.selected) == 1


async def test_plan_within_budget_injects_all_for_intelligent_mode():
    names = [f"tool_{i}" for i in range(8)]
    main = FakeMain(
        tool_inject_mode="intelligent",
        tool_inject_threshold=2,
        tool_inject_budget_tokens=1_000_000,
    )
    registry = ToolRegistry()
    for name in names:
        registry.register(make_tool(name, "short helper"))
    toolsearch.register(registry, main)
    runner = AgentRunner(SimpleNamespace(sdk=main.sdk), registry, main.cfg)
    plan = await runner.injector.plan(
        catalog_of(registry), system="", contexts=[], ctx=make_ctx(main, admins=["1"]), query="helper"
    )
    assert plan.reason == "within-budget"
    assert {schema_name(s) for s in plan.active} == set(names)
    assert plan.meta_schema is None


async def test_smart_plan_full_injection_for_weak_or_listed_models():
    names = [f"tool_{i}" for i in range(8)]
    main = FakeMain(tool_inject_mode="intelligent", tool_inject_threshold=2, tool_inject_budget_tokens=10)
    registry = ToolRegistry()
    for name in names:
        registry.register(make_tool(name, "very long description " + ("x" * 400)))
    toolsearch.register(registry, main)
    weak_pool = InsightPool({"id": "ollama:qwen2.5:3b", "model": "qwen2.5:3b"})
    runner = AgentRunner(weak_pool, registry, main.cfg)
    plan = await runner.injector.plan(
        catalog_of(registry), system="", contexts=[], ctx=make_ctx(main, admins=["1"]), query="tool"
    )
    assert plan.reason == "weak-model"
    assert {schema_name(s) for s in plan.active} == set(names)
    assert plan.meta_schema is None

    # 显式名单（即使不在弱模型启发式里）也全量注入
    main2 = FakeMain(
        tool_inject_mode="retrieval",
        tool_inject_threshold=2,
        tool_inject_budget_tokens=10,
        tool_full_inject_models=["vendor:*-stable"],
    )
    listed_pool = InsightPool({"id": "vendor:chat-stable", "model": "chat-stable"})
    runner2 = AgentRunner(listed_pool, registry, main2.cfg)
    plan2 = await runner2.injector.plan(
        catalog_of(registry), system="", contexts=[], ctx=make_ctx(main2, admins=["1"]), query="tool"
    )
    assert plan2.reason == "model-list"
    assert {schema_name(s) for s in plan2.active} == set(names)


def test_model_heuristics():
    assert model_looks_small(None, {"id": "ollama:qwen2.5:3b", "model": "qwen2.5:3b"})
    assert model_looks_small(None, {"id": "p:gpt-4o-mini", "model": "gpt-4o-mini"})
    assert model_looks_small(None, {"id": "p:gemini-2.0-flash-lite", "model": "gemini-2.0-flash-lite"})
    assert not model_looks_small(None, {"id": "p:gemini-2.0-flash", "model": "gemini-2.0-flash"})
    assert not model_looks_small(None, {"id": "p:deepseek-chat", "model": "deepseek-chat"})
    assert model_matches_patterns(None, {"id": "vendor:chat-stable"}, ["vendor:*"])
    assert model_matches_patterns(None, {"id": "vendor:chat-stable"}, ["*-stable"])
    assert not model_matches_patterns(None, {"id": "vendor:chat-stable"}, ["other:*"])


# ==================== runner 集成 ====================


def register_tools(registry: ToolRegistry, entries: list[tuple[str, str]]) -> None:
    for name, description in entries:
        registry.register(make_tool(name, description))


async def test_runner_tool_search_activates_matches_next_round():
    main = FakeMain(
        tool_inject_mode="retrieval",
        tool_inject_threshold=2,
        tool_inject_top_k=1,
        tool_inject_budget_tokens=0,
    )
    registry = ToolRegistry()
    register_tools(
        registry,
        [
            ("send_message", "Send a message to a chat"),
            ("alpha", "generic helper alpha"),
            ("beta", "generic helper beta"),
            ("eco_QvQComputer_screenshot", "Capture the desktop screen to a PNG file"),
        ],
    )
    toolsearch.register(registry, main)
    responses = [
        ChatResponse(
            content="",
            tool_calls=[ToolCall(call_id="c1", name=TOOL_SEARCH_NAME, arguments={"query": "screenshot"})],
            usage={},
        ),
        ChatResponse(
            content="",
            tool_calls=[ToolCall(call_id="c2", name="eco_QvQComputer_screenshot", arguments={})],
            usage={},
        ),
        ChatResponse(content="done", usage={}),
    ]
    pool = InsightPool(responses=responses)
    runner = AgentRunner(pool, registry, main.cfg)
    result = await runner.run(
        system="sys", messages=[{"role": "user", "content": "hello"}], ctx=make_ctx(main, admins=["1"])
    )
    assert result.text == "done"
    first_tools = {s["function"]["name"] for s in (pool.requests[0].tools or [])}
    assert TOOL_SEARCH_NAME in first_tools and "eco_QvQComputer_screenshot" not in first_tools
    second_tools = {s["function"]["name"] for s in (pool.requests[1].tools or [])}
    assert "eco_QvQComputer_screenshot" in second_tools
    assert result.tool_trace[-1]["tool"] == "eco_QvQComputer_screenshot"
    assert "eco_QvQComputer_screenshot" in result.tool_injection.get("activated", [])
    assert result.tool_injection.get("tool_search") is True


async def test_runner_direct_call_to_hidden_catalog_tool_executes_and_activates_it():
    main = FakeMain(
        tool_inject_mode="retrieval",
        tool_inject_threshold=1,
        tool_inject_top_k=1,
        tool_inject_budget_tokens=0,
    )
    registry = ToolRegistry()
    register_tools(
        registry,
        [
            ("send_message", "Send a message"),
            ("alpha", "generic helper alpha"),
            ("beta", "generic helper beta"),
        ],
    )
    toolsearch.register(registry, main)
    responses = [
        ChatResponse(content="", tool_calls=[ToolCall(call_id="c1", name="alpha", arguments={})], usage={}),
        ChatResponse(content="finished", usage={}),
    ]
    pool = InsightPool(responses=responses)
    runner = AgentRunner(pool, registry, main.cfg)
    result = await runner.run(
        system="sys", messages=[{"role": "user", "content": "hello there"}], ctx=make_ctx(main, admins=["1"])
    )
    assert result.text == "finished"
    assert result.tool_trace[0]["tool"] == "alpha" and "ran:alpha" in result.tool_trace[0]["output"]
    second_tools = {s["function"]["name"] for s in (pool.requests[1].tools or [])}
    assert "alpha" in second_tools


async def test_runner_blocks_disabled_or_unknown_tool_calls_and_keeps_search_hidden():
    main = FakeMain(
        tool_inject_mode="retrieval",
        tool_inject_threshold=1,
        tool_inject_top_k=1,
        tool_inject_budget_tokens=0,
        disabled_tools=["beta"],
    )
    registry = ToolRegistry()
    register_tools(
        registry,
        [
            ("send_message", "Send a message"),
            ("alpha", "generic helper alpha"),
            ("beta", "generic helper beta"),
            ("secret_tool", "secret admin helper"),
        ],
    )
    registry.register(make_tool("secret_admin", "hidden admin tool", access="admin"))
    toolsearch.register(registry, main)
    responses = [
        ChatResponse(
            content="",
            tool_calls=[
                ToolCall(call_id="c1", name="beta", arguments={}),
                ToolCall(call_id="c2", name="ghost", arguments={}),
                ToolCall(call_id="c3", name=TOOL_SEARCH_NAME, arguments={"query": "secret admin"}),
            ],
            usage={},
        ),
        ChatResponse(content="done", usage={}),
    ]
    pool = InsightPool(responses=responses)
    runner = AgentRunner(pool, registry, main.cfg)
    result = await runner.run(
        system="sys", messages=[{"role": "user", "content": "hello there"}], ctx=make_ctx(main)
    )
    assert result.text == "done"
    outputs = [entry["output"] for entry in result.tool_trace]
    assert any("cannot call tool beta" in output or "不允许" in output for output in outputs)
    assert not any("ran:beta" in output for output in outputs)
    assert not any("secret_admin" in output for output in outputs)
    search_trace = next(entry for entry in result.tool_trace if entry["tool"] == TOOL_SEARCH_NAME)
    assert "secret_admin" not in search_trace["output"]


async def test_runner_full_injection_for_weak_model_without_tool_search():
    main = FakeMain(tool_inject_mode="intelligent", tool_inject_threshold=2, tool_inject_budget_tokens=10)
    registry = ToolRegistry()
    names = [f"tool_{i}" for i in range(6)]
    for name in names:
        registry.register(make_tool(name, "long description " + ("detail " * 80)))
    toolsearch.register(registry, main)
    pool = InsightPool(model_info={"id": "ollama:qwen2.5:3b", "model": "qwen2.5:3b"})
    runner = AgentRunner(pool, registry, main.cfg)
    result = await runner.run(
        system="sys", messages=[{"role": "user", "content": "hello"}], ctx=make_ctx(main, admins=["1"])
    )
    assert result.text == "final"
    injected = {s["function"]["name"] for s in (pool.requests[0].tools or [])}
    assert set(names) <= injected
    assert TOOL_SEARCH_NAME not in injected
    assert result.tool_injection.get("reason") == "weak-model"


def test_tool_inject_config_fields_defaults_and_coercion():
    from QvQChat.runtime.config import QvQConfig

    fields = QvQConfig.field_map()
    assert fields["tool_inject_mode"].default == "intelligent"
    options = (fields["tool_inject_mode"].metadata or {}).get("ui", {}).get("options")
    assert options == ["intelligent", "retrieval", "full", "legacy"]
    assert fields["tool_inject_threshold"].default == 12
    assert fields["tool_inject_top_k"].default == 10
    assert fields["tool_inject_budget_tokens"].default == 4000
    assert fields["tool_search_enabled"].default is True
    assert fields["tool_search_max_results"].default == 5

    ok, value, _ = QvQConfig.coerce("tool_inject_mode", "retrieval")
    assert ok and value == "retrieval"
    ok, _, error = QvQConfig.coerce("tool_inject_mode", "bogus")
    assert not ok and error
    ok, value, _ = QvQConfig.coerce("tool_inject_threshold", "20")
    assert ok and value == 20
    ok, _, _ = QvQConfig.coerce("tool_inject_threshold", "-1")
    assert not ok
    ok, value, _ = QvQConfig.coerce("tool_full_inject_models", "ollama:*\n*:qwen*")
    assert ok and value == ["ollama:*", "*:qwen*"]


async def test_session_activation_cache_restores_tools_and_respects_ttl():
    names = ["send_message", "alpha", "beta", "gamma"]
    main = FakeMain(
        tool_inject_mode="retrieval",
        tool_inject_threshold=1,
        tool_inject_top_k=1,
        tool_activate_ttl=300,
    )
    registry = ToolRegistry()
    for name in names:
        registry.register(make_tool(name, f"helper {name}"))
    toolsearch.register(registry, main)
    runner = AgentRunner(SimpleNamespace(sdk=main.sdk), registry, main.cfg)
    ctx = make_ctx(main, admins=["1"], chat_key="onebot11:private:9")
    runner.injector.remember_activated(ctx.chat_key, ["beta"])
    plan = await runner.injector.plan(
        catalog_of(registry), system="", contexts=[], ctx=ctx, query="zzzqqq"
    )
    active = {schema_name(s) for s in plan.active}
    assert "beta" in active and "beta" in plan.restored
    assert plan.as_dict()["restored"] == ["beta"]

    main2 = FakeMain(
        tool_inject_mode="retrieval",
        tool_inject_threshold=1,
        tool_inject_top_k=1,
        tool_activate_ttl=0,
    )
    runner2 = AgentRunner(SimpleNamespace(sdk=main2.sdk), registry, main2.cfg)
    ctx2 = make_ctx(main2, admins=["1"], chat_key="onebot11:private:9")
    runner2.injector.remember_activated(ctx2.chat_key, ["beta"])
    plan2 = await runner2.injector.plan(
        catalog_of(registry), system="", contexts=[], ctx=ctx2, query="zzzqqq"
    )
    assert "beta" not in {schema_name(s) for s in plan2.active}
