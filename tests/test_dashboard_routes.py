"""Dashboard 全部路由在替身宿主上的冒烟测试：处理器不得抛出未捕获异常。

空请求下允许 4xx（缺参数、找不到对象），不允许 500（多为 AttributeError 一类的实现缺陷）。
会访问外网或启动外部进程的写接口列在 SKIPPED 里。
"""
from __future__ import annotations

import pytest

from QvQChat.dashboard.manager import DashboardManager

from fakes import FakeRequest, make_console_host, wire_dashboard

TOKEN = "smoke"

# 空请求会触发外网访问或外部进程的写接口。
SKIPPED = {
    ("POST", "/QvQChat/api/qvq/models/enrich"),
    ("POST", "/QvQChat/api/qvq/models/detect"),
    ("POST", "/QvQChat/api/qvq/providers/remote-models"),
    ("POST", "/QvQChat/api/qvq/tools/refresh"),
    ("POST", "/QvQChat/api/qvq/chat"),
    ("POST", "/QvQChat/api/qvq/chat/stream"),
    ("POST", "/QvQChat/api/qvq/skills/organize"),
    ("POST", "/QvQChat/api/qvq/kb/organize"),
}


async def make_routes() -> dict[tuple[str, str], object]:
    main = make_console_host(view_token=TOKEN)
    await main.extensions.start()
    return wire_dashboard(DashboardManager(main))


def status_of(result) -> int:
    return int(result[1]) if isinstance(result, tuple) else 200


def error_of(result) -> str:
    body = result[0] if isinstance(result, tuple) else result
    return str(body.get("error", "")) if isinstance(body, dict) else ""


async def test_every_route_answers_without_server_error():
    routes = await make_routes()
    assert len(routes) > 100

    failed = {}
    for (method, path), handler in sorted(routes.items()):
        if (method, path) in SKIPPED:
            continue
        result = await handler(FakeRequest(bearer=TOKEN))
        if status_of(result) >= 500:
            failed[f"{method} {path}"] = error_of(result)

    assert failed == {}, failed


async def test_view_serves_vue_static_shell():
    routes = await make_routes()
    result = await routes[("GET", "/QvQChat/view")](FakeRequest(bearer=TOKEN))
    body = result.body.decode("utf-8") if hasattr(result, "body") else str(result)
    assert "QvQChat/static/assets/" in body
    assert 'id="app"' in body


async def test_session_compact_rejects_unknown_strategy():
    routes = await make_routes()
    handler = routes[("POST", "/QvQChat/api/qvq/session/compact")]
    result = await handler(
        FakeRequest(bearer=TOKEN, body={"chat_key": "x", "strategy": "bogus"})
    )
    assert status_of(result) == 400
    assert "strategy" in error_of(result)


async def test_migrations_endpoint_returns_and_runs():
    routes = await make_routes()
    get_result = await routes[("GET", "/QvQChat/api/qvq/migrations")](FakeRequest(bearer=TOKEN))
    assert status_of(get_result) == 200
    assert "report" in get_result and "state" in get_result
    run_result = await routes[("POST", "/QvQChat/api/qvq/migrations/run")](
        FakeRequest(bearer=TOKEN, body={})
    )
    assert status_of(run_result) == 200
    assert run_result.get("ok") is True
    assert run_result["report"]["trigger"] == "manual"


async def test_guard_rejects_request_without_token():
    routes = await make_routes()
    handler = routes[("GET", "/QvQChat/api/qvq/status")]

    result = await handler(FakeRequest())

    assert status_of(result) == 401


@pytest.mark.parametrize(
    "path",
    ["/QvQChat/view", "/QvQChat/api/qvq/status", "/QvQChat/api/qvq/registry", "/QvQChat/api/qvq/accounts"],
)
async def test_entry_routes_are_registered(path: str):
    routes = await make_routes()

    assert ("GET", path) in routes


async def test_persona_try_uses_selected_persona_without_persisting():
    main = make_console_host(view_token=TOKEN)
    await main.extensions.start()
    routes = wire_dashboard(DashboardManager(main))
    handler = routes[("POST", "/QvQChat/api/qvq/personas/try")]
    result = await handler(
        FakeRequest(bearer=TOKEN, body={"persona": "sakura", "text": "你好"})
    )
    assert status_of(result) < 400
    assert result["reply"] == "ok"
    assert main.prompts and main.prompts[-1][2]["persona_id"] == "sakura"
    assert main.prompts[-1][2]["persist"] is False
