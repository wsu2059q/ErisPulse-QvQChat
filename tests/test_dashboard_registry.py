"""Dashboard 的 Harness 注册表接口。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from QvQChat.core.registry import ExtensionState
from QvQChat.dashboard.manager import DashboardManager
from QvQChat.extensions import ExtensionHost

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fakes import FakeMain

WEB = "qvq.tools.web"


class _Request:
    def __init__(self, body: dict[str, Any] | None = None, query: dict[str, str] | None = None):
        self._body = body
        self.query_params = query or {}

    async def json(self):
        return self._body


async def make_manager() -> tuple[FakeMain, DashboardManager]:
    main = FakeMain()
    main.extensions = ExtensionHost(main)
    await main.extensions.start()
    return main, DashboardManager(main)


async def test_registry_get_lists_extensions_and_effective_policy():
    main, manager = await make_manager()

    data = await manager.registry_get(_Request())

    assert WEB in [item["id"] for item in data["extensions"]]
    states = {item["id"]: item["state"] for item in data["extensions"]}
    assert states[WEB] == "active"
    assert states["qvq.tools.takumi"] == "waiting_dependencies"
    assert data["policy"] == {"approval": "installed", "approved": [], "denied": {}, "disabled": []}


async def test_registry_detail_reports_permissions_and_tools():
    _, manager = await make_manager()

    data = await manager.registry_detail(_Request(query={"id": WEB}))

    assert data["extension"]["id"] == WEB
    assert data["permissions"] and all(item["granted"] for item in data["permissions"])
    # 内置工具在激活回调里动态发布，条目的静态贡献为空，工具以目录为准
    assert data["tools"] and data["contributions"] == {}
    assert all("handler" not in tool for tool in data["tools"])


async def test_registry_detail_rejects_unknown_extension():
    _, manager = await make_manager()

    resp = await manager.registry_detail(_Request(query={"id": "missing"}))

    assert resp == ({"error": "extension not registered: missing"}, 404)


async def test_disable_then_enable_persists_the_list_and_changes_state():
    main, manager = await make_manager()

    disabled = await manager.registry_disable(_Request({"id": WEB}))
    assert disabled["ok"] is True
    assert disabled["state"] == "disabled"
    assert main.extensions.registry.get(WEB).state is ExtensionState.DISABLED
    assert main.sdk.config.sets[-1] == ("QvQChat.extension_disabled", [WEB])

    enabled = await manager.registry_enable(_Request({"id": WEB}))
    assert enabled["state"] == "active"
    assert main.extensions.registry.get(WEB).state is ExtensionState.ACTIVE
    assert main.sdk.config.sets[-1] == ("QvQChat.extension_disabled", [])


async def test_enable_reports_unknown_extension():
    _, manager = await make_manager()

    resp = await manager.registry_enable(_Request({"id": "missing"}))

    assert resp == ({"error": "extension not registered: missing"}, 404)


async def test_approve_rejects_extension_that_is_not_pending():
    _, manager = await make_manager()

    resp = await manager.registry_approve(_Request({"id": WEB}))

    assert resp == ({"error": "extension is not pending approval: qvq.tools.web"}, 409)


async def test_config_set_applies_extension_policy():
    main, manager = await make_manager()

    resp = await manager.config_set(_Request({"extension_disabled": [WEB]}))

    assert resp == {"ok": True, "applied": ["extension_disabled"]}
    assert main.extensions.registry.get(WEB).state is ExtensionState.DISABLED
