"""统一运行接口与事件订阅。"""

import asyncio
import json
from types import SimpleNamespace

from fakes import FakeRequest, make_console_host, make_ctx, wire_dashboard
from QvQChat.dashboard.manager import DashboardManager


async def test_runs_api_preserves_identity_and_checks_unknown_runs():
    main = make_console_host(view_token="test-token")
    ctx = make_ctx(main)

    async def work():
        return SimpleNamespace(text="ready")

    await main.execution.execute(ctx, work)
    manager = DashboardManager(main)
    rows = await manager.runs_get(FakeRequest())
    assert rows["total"] == 1
    assert rows["runs"][0]["id"] == ctx.run_id
    assert (await manager.runs_detail(FakeRequest(query={"id": ctx.run_id})))["run"]["state"] == "succeeded"
    assert (await manager.runs_detail(FakeRequest(query={"id": "missing"})))[1] == 404
    assert await manager.runs_cancel(FakeRequest(body={"id": ctx.run_id})) == {"ok": False}
    routes = wire_dashboard(manager)
    assert ("GET", "/QvQChat/api/qvq/events") in routes
    assert ("GET", "/QvQChat/api/qvq/runs") in routes
    assert (await routes[("GET", "/QvQChat/api/qvq/runs")](FakeRequest()))[1] == 401


async def test_events_stream_snapshot_and_change_and_cleanup():
    main = make_console_host()
    manager = DashboardManager(main)
    response = await manager.events_subscribe(FakeRequest())
    iterator = response.body_iterator
    first = await anext(iterator)
    assert "event: snapshot" in first
    assert json.loads(first.split("data: ", 1)[1])["stream_id"] == main.execution.stream_id
    await main.execution.emit("session.changed", "", {"chat_key": "onebot11:private:1"})
    change = await asyncio.wait_for(anext(iterator), 1)
    assert "event: change" in change and "session.changed" in change
    await iterator.aclose()
    await main.execution.emit("session.changed", "", {})


async def test_events_do_not_broadcast_reasoning_or_output_tokens():
    main = make_console_host()
    response = await DashboardManager(main).events_subscribe(FakeRequest())
    iterator = response.body_iterator
    await anext(iterator)
    await main.execution.emit("run.reasoning", "", {"text": "secret"})
    await main.execution.emit("run.delta", "", {"text": "private"})
    await main.execution.emit("usage.changed", "", {})
    change = await asyncio.wait_for(anext(iterator), 1)
    assert "usage.changed" in change and "secret" not in change and "private" not in change
    await iterator.aclose()
