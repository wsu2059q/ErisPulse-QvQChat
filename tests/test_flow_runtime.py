"""流程与角色：定义校验、存储、节点执行与运行树。"""

import asyncio

import pytest

from fakes import FakeRequest, make_console_host, make_ctx
from QvQChat.agent.tools import Tool
from QvQChat.core.errors import FlowError
from QvQChat.core.flow import FlowSpec, RoleSpec, render_text, render_value
from QvQChat.core.interaction import InteractionReply
from QvQChat.engine.base import ChatResponse
from QvQChat.runtime.flows import FlowRuntime


class ScriptedPool:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    async def chat(self, request, **kwargs):
        self.requests.append(request)
        return self.replies.pop(0)


def attach(main, replies=()):
    main.flows = FlowRuntime(main)
    main.pool = ScriptedPool(list(replies))
    return main.flows


def test_flow_spec_validation_and_templates():
    spec = FlowSpec.from_dict(
        {
            "id": "brief",
            "nodes": [
                {"id": "collect", "kind": "tool", "name": "lookup", "args": {"topic": "{{input.topic}}"}},
                {"id": "write", "kind": "agent", "prompt": "write about {{steps.collect.text}}"},
            ],
        }
    )
    assert [node.id for node in spec.nodes] == ["collect", "write"]
    assert [edge.target for edge in spec.resolved_edges()] == ["write"]
    scope = {"input": {"topic": "cats"}, "steps": {"collect": {"text": "facts"}}, "vars": {}}
    assert render_text(spec.nodes[1].prompt, scope) == "write about facts"
    assert render_value({"topic": "{{input.topic}}", "list": ["{{steps.collect.text}}"]}, scope) == {
        "topic": "cats",
        "list": ["facts"],
    }
    assert render_value("{{input.missing}}", scope) is None

    with pytest.raises(FlowError, match="unknown kind"):
        FlowSpec.from_dict({"id": "bad", "nodes": [{"id": "a", "kind": "magic"}]})
    with pytest.raises(FlowError, match="cycle"):
        FlowSpec.from_dict(
            {
                "id": "loop",
                "nodes": [
                    {"id": "a", "kind": "human", "prompt": "?"},
                    {"id": "b", "kind": "human", "prompt": "?"},
                ],
                "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "a"}],
            }
        )
    with pytest.raises(FlowError, match="assign requires role"):
        FlowSpec.from_dict({"id": "deleg", "nodes": [{"id": "a", "kind": "assign", "prompt": "go"}]})
    with pytest.raises(FlowError, match="references unknown node"):
        FlowSpec.from_dict(
            {
                "id": "dangling",
                "nodes": [{"id": "a", "kind": "human", "prompt": "?"}],
                "edges": [{"from": "a", "to": "missing"}],
            }
        )
    with pytest.raises(FlowError, match="unknown fields"):
        RoleSpec.from_dict({"id": "r", "extra": 1})


async def test_flows_store_round_trip_and_validation():
    main = make_console_host()
    flows = attach(main)
    await flows.save_role({"id": "researcher", "name": "Researcher", "system": "You research.", "tools": ["web_search"]})
    await flows.save_flow(
        {
            "id": "brief",
            "nodes": [{"id": "gather", "kind": "assign", "role": "researcher", "prompt": "topic: {{input.topic}}"}],
        }
    )
    stored = await flows.flows()
    roles = await flows.roles()
    assert [spec.id for spec in stored] == ["brief"]
    assert stored[0].nodes[0].role == "researcher"
    assert roles[0].tools == ("web_search",)
    assert await flows.get_flow("missing") is None
    assert await flows.delete_flow("brief") is True
    assert await flows.delete_flow("brief") is False
    with pytest.raises(FlowError):
        await flows.save_flow({"id": "broken", "nodes": []})


async def test_flow_run_assigns_role_and_links_child_runs():
    main = make_console_host()
    flows = attach(
        main,
        [
            ChatResponse(content="research notes", model="mock", usage={"total_tokens": 5}),
            ChatResponse(content="final brief", model="mock", usage={"total_tokens": 4}),
        ],
    )
    await flows.save_role({"id": "researcher", "name": "Researcher", "system": "You research."})
    await flows.save_flow(
        {
            "id": "brief",
            "name": "Brief",
            "nodes": [
                {"id": "gather", "kind": "assign", "role": "researcher", "prompt": "topic: {{input.topic}}"},
                {"id": "write", "kind": "agent", "prompt": "use {{steps.gather.text}}"},
            ],
        }
    )
    result = await flows.run("brief", inputs={"topic": "mars"}, chat_key="test:private:1", user_id="1")
    assert result.text == "final brief"
    assert result.steps["gather"]["text"] == "research notes"
    assert result.steps["write"]["text"] == "final brief"
    first_system = main.pool.requests[0].messages[0]["content"]
    assert "You research." in first_system
    assert main.pool.requests[0].messages[-1]["content"] == "topic: mars"
    assert main.pool.requests[1].messages[-1]["content"] == "use research notes"
    listing = await main.execution.listing()
    root = next(row for row in listing if row["kind"] == "flow" and row["origin"] == "dashboard")
    assert root["state"] == "succeeded"
    children = [row for row in listing if row["parent_id"] == root["id"]]
    assert len(children) == 2
    assert all(child["origin"] == "flow" and child["state"] == "succeeded" for child in children)
    record = await main.execution.detail(root["id"])
    notes = [event["data"] for event in record["events"] if event["type"] == "run.note" and event["data"].get("event") == "flow"]
    assert any(item.get("node") == "gather" and item.get("status") == "done" for item in notes)


async def test_flow_tool_node_and_conditional_branch():
    main = make_console_host()
    flows = attach(main, [ChatResponse(content="long report")])
    calls = []

    async def lookup(ctx, topic):
        calls.append(topic)
        return {"summary": f"{topic} is big"}

    main.registry.register(
        Tool(
            name="lookup",
            description="lookup",
            parameters={"type": "object", "properties": {"topic": {"type": "string"}}, "required": ["topic"]},
            handler=lookup,
            access="safe",
        )
    )
    await flows.save_flow(
        {
            "id": "branch",
            "nodes": [
                {"id": "fetch", "kind": "tool", "name": "lookup", "args": {"topic": "{{input.topic}}"}},
                {"id": "report", "kind": "agent", "prompt": "expand {{steps.fetch.text}}"},
                {"id": "short", "kind": "agent", "prompt": "short"},
            ],
            "edges": [
                {
                    "from": "fetch",
                    "to": "report",
                    "when": {"path": "steps.fetch.value.summary", "op": "contains", "value": "big"},
                },
                {
                    "from": "fetch",
                    "to": "short",
                    "when": {"path": "steps.fetch.value.summary", "op": "not_contains", "value": "big"},
                },
            ],
        }
    )
    result = await flows.run("branch", inputs={"topic": "mars"})
    assert calls == ["mars"]
    assert result.steps["fetch"]["ok"] is True
    assert result.steps["fetch"]["value"] == {"summary": "mars is big"}
    assert result.steps["report"]["text"] == "long report"
    assert result.steps["short"].get("skipped") is True
    assert len(main.pool.requests) == 1


async def test_flow_run_from_tool_context_attaches_to_calling_run():
    main = make_console_host()
    flows = attach(main, [ChatResponse(content="worker done")])
    ctx = make_ctx(main)

    async def work():
        await flows.save_flow({"id": "ping", "nodes": [{"id": "work", "kind": "agent", "prompt": "go"}]})
        return await flows.run("ping", ctx=ctx)

    from types import SimpleNamespace

    await main.execution.execute(ctx, work, text="chat turn")
    listing = await main.execution.listing()
    flow_root = next(row for row in listing if row["kind"] == "flow" and row["parent_id"] == ctx.run_id)
    assert flow_root["root_id"] == ctx.run_id
    worker = next(row for row in listing if row["parent_id"] == flow_root["id"])
    assert worker["state"] == "succeeded"


async def test_flow_human_node_waits_for_answer():
    main = make_console_host()
    flows = attach(main, [ChatResponse(content="finished")])
    await flows.save_flow(
        {
            "id": "ask",
            "nodes": [
                {"id": "confirm", "kind": "human", "prompt": "Proceed with {{input.topic}}?", "choices": ["yes", "no"]},
                {"id": "done", "kind": "agent", "prompt": "answer was {{steps.confirm.text}}"},
            ],
        }
    )
    task = asyncio.create_task(flows.run("ask", inputs={"topic": "x"}, chat_key="test:private:1", user_id="1"))
    pending = ()
    for _ in range(200):
        pending = main.execution.interactions.pending_for("test:private:1")
        if pending:
            break
        await asyncio.sleep(0.01)
    assert pending
    assert main.execution.interactions.resolve(pending[0].run_id, InteractionReply(choice=0, text="yes", user_id="1"))
    result = await task
    assert result.steps["confirm"]["text"] == "yes"
    assert result.text == "finished"
    assert main.pool.requests[0].messages[-1]["content"] == "answer was yes"


async def test_flows_api_lists_saves_runs_and_deletes():
    main = make_console_host(view_token="test-token")
    attach(main, [ChatResponse(content="api done")])
    from QvQChat.dashboard.manager import DashboardManager

    manager = DashboardManager(main)
    saved = await manager.flows_save(
        FakeRequest(
            body={
                "id": "api-flow",
                "nodes": [{"id": "only", "kind": "agent", "prompt": "hello"}],
            }
        )
    )
    assert saved["ok"] is True
    role = await manager.roles_save(FakeRequest(body={"id": "helper", "system": "help"}))
    assert role["ok"] is True
    listing = await manager.flows_get(FakeRequest())
    assert [spec["id"] for spec in listing["flows"]] == ["api-flow"]
    assert [spec["id"] for spec in listing["roles"]] == ["helper"]
    bad = await manager.flows_save(FakeRequest(body={"id": "bad", "nodes": []}))
    assert bad[1] == 400
    run = await manager.flows_run(FakeRequest(body={"id": "api-flow", "input": {}}))
    assert run["ok"] is True and run["text"] == "api done" and run["run_id"]
    deleted = await manager.flows_delete(FakeRequest(body={"id": "api-flow"}))
    assert deleted == {"ok": True}
    deleted_role = await manager.roles_delete(FakeRequest(body={"id": "helper"}))
    assert deleted_role == {"ok": True}
