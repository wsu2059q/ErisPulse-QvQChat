from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

from QvQChat.agent.tools import Tool, ToolRegistry
from QvQChat.bridge.mcp import MCPManager
from QvQChat.core import RISK_DANGER, Permission, ToolSpec
from QvQChat.core.registry import ExtensionState
from QvQChat.extensions import BuiltinTools, ExtensionHost
from QvQChat.tools_builtin import (
    a2ui,
    agent,
    code,
    computer,
    dev,
    docs,
    erispulse,
    files,
    flow,
    knowledge,
    memory,
    schedule,
    selfconfig,
    skilltools,
    takumi,
    todo,
    toolsearch,
    usermute,
    web,
)
from QvQChat.tools_builtin import handover as handover_tools

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fakes import FakeMain

# 内置工具直接注册进工具注册表时的调用顺序。
LEGACY_REGISTRARS = (
    erispulse, computer, code, memory, knowledge, schedule, todo, usermute, skilltools,
    agent, handover_tools, selfconfig, takumi, docs, web, dev, files, flow, a2ui, toolsearch,
)


def legacy_register(main: Any) -> ToolRegistry:
    """按内置工具原先的方式直接注册。"""
    registry = ToolRegistry()
    for module in LEGACY_REGISTRARS:
        module.register(registry, main)
    return registry


def signature(tool: Tool) -> tuple[Any, ...]:
    return (
        tool.name, tool.handler, tool.access, tool.origin, tool.danger,
        tool.dedupe_success, tool.description, tool.parameters, tool.meta,
    )


async def start(catalog: dict | None = None, **config: Any) -> tuple[ExtensionHost, Any]:
    main = FakeMain(catalog, **config)
    host = ExtensionHost(main)
    await host.start()
    return host, main


@pytest.mark.parametrize(
    "config, catalog",
    [
        ({}, None),
        ({"file_tools_enabled": False}, None),
        ({}, {"Takumi": []}),
        ({"file_tools_enabled": False}, {"Takumi": []}),
    ],
)
async def test_projected_tools_match_legacy_direct_registration(config: dict, catalog: dict | None) -> None:
    host, main = await start(catalog, **config)

    legacy = legacy_register(main)
    projected = {tool.name: tool for tool in main.registry.list()}

    assert set(projected) == {tool.name for tool in legacy.list()}
    for name, tool in projected.items():
        assert signature(tool) == signature(legacy.get(name)), name  # type: ignore[arg-type]
    assert main.registry.count_by_origin() == legacy.count_by_origin()
    assert all(tool.origin == "builtin" for tool in projected.values())
    await host.shutdown()


async def test_every_builtin_module_is_loaded_as_an_extension() -> None:
    host, _ = await start()

    states = {entry["id"]: entry["state"] for entry in host.registry.status()}

    assert len(states) == 21, "20 个内置工具模块加 MCP 工具"
    assert states["qvq.tools.takumi"] == "waiting_dependencies"
    assert states["qvq.tools.computer"] == "active"
    assert sum(state == "active" for state in states.values()) == 20
    await host.shutdown()


async def test_same_name_tools_resolve_to_the_first_publisher() -> None:
    host, main = await start()
    legacy = legacy_register(main)

    assert main.registry.get("read_file").handler is files.read_file  # type: ignore[union-attr]
    assert legacy.get("read_file").handler is files.read_file  # type: ignore[union-attr]
    computer_entry = host.registry.get("qvq.tools.computer")
    assert computer_entry.withheld_tools == {
        "read_file": "name_conflict:qvq.tools.files",
        "write_file": "name_conflict:qvq.tools.files",
    }
    assert host.registry.catalog.holder("read_file") == "qvq.tools.files"
    await host.shutdown()


async def test_disabled_file_tools_leave_host_tools_in_place() -> None:
    host, main = await start(file_tools_enabled=False)

    assert main.registry.get("read_file").handler is computer.read_file  # type: ignore[union-attr]
    assert host.registry.get("qvq.tools.computer").withheld_tools == {}
    assert host.registry.get("qvq.tools.files").contributions.tools == ()
    await host.shutdown()


async def test_repeated_projection_never_duplicates_tools() -> None:
    host, main = await start()
    before = sorted(tool.name for tool in main.registry.list())

    host.project_tools()
    host.project_tools()

    assert sorted(tool.name for tool in main.registry.list()) == before
    assert len({tool.name for tool in main.registry.list()}) == len(main.registry.list())
    assert all(tool.owner.startswith("qvq.tools.") for tool in main.registry.list())
    await host.shutdown()


async def test_denied_permission_withholds_the_tools_that_need_it() -> None:
    host, main = await start(extension_denied={"qvq.tools.computer": ["shell.exec"]})

    assert main.registry.get("run_command") is None
    assert main.registry.get("read_file") is not None
    entry = host.registry.get("qvq.tools.computer")
    assert entry.state is ExtensionState.ACTIVE
    assert entry.withheld_tools == {
        "run_command": "permission:shell.exec",
        "read_file": "name_conflict:qvq.tools.files",
        "write_file": "name_conflict:qvq.tools.files",
    }
    assert host.registry.status()[2]["denied"] == ["shell.exec"]
    await host.shutdown()


async def test_extension_waiting_for_a_module_activates_once_it_loads() -> None:
    host, main = await start()
    assert main.registry.get("render_image") is None

    main.sdk.module._instances["Takumi"] = object()
    await host.registry.activate_pending()
    host.project_tools()

    assert main.registry.get("render_image") is not None
    assert host.registry.get("qvq.tools.takumi").state is ExtensionState.ACTIVE
    await host.shutdown()


async def test_shutdown_removes_projected_tools_and_deactivates_extensions() -> None:
    host, main = await start()
    assert main.registry.list()

    await host.shutdown()

    assert main.registry.list() == []
    assert host.registry.entries == ()
    assert host.registry.tools() == []


async def test_invalid_policy_config_falls_back_to_defaults_with_a_warning() -> None:
    host, main = await start(extension_approval="open", extension_denied={"x": ["nope"]})

    assert host.registry.policy.approval == "installed"
    assert any("extension permission policy invalid" in " ".join(map(str, args)) for _, args in main.logger.records)
    await host.shutdown()


def test_tool_round_trip_preserves_attributes() -> None:
    async def handler(ctx: Any, **kwargs: Any) -> str:
        return "ok"

    tool = Tool(
        name="t1",
        description="d",
        parameters={"type": "object"},
        handler=handler,
        origin="eco",
        danger=True,
        meta={"server": "s"},
        access="safe",
        dedupe_success=True,
    )

    spec = tool.to_spec(frozenset({Permission.MESSAGE_SEND}))

    assert spec.permissions == frozenset({Permission.MESSAGE_SEND})
    assert spec.risk == RISK_DANGER
    assert spec.meta == {"server": "s"}
    assert signature(Tool.from_spec(spec)) == signature(tool)
    with pytest.raises(ValueError, match="no in-process handler"):
        Tool.from_spec(ToolSpec(name="remote", description="", parameters={}, module="M", service="s"))


def test_builtin_sources_are_first_party_with_declared_permissions() -> None:
    sources = BuiltinTools.sources(None)
    manifests = [source.manifest for source in sources]

    assert [source.key for source in sources][:3] == ["qvq.tools.files", "qvq.tools.erispulse", "qvq.tools.computer"]
    assert all(manifest is not None and manifest.first_party for manifest in manifests)
    assert all(manifest is not None and Permission.TOOLS_REGISTER in manifest.permissions for manifest in manifests)
    sandbox = sources[0].manifest
    assert sandbox is not None
    assert sandbox.permissions >= frozenset({Permission.FS_READ, Permission.FS_WRITE, Permission.NETWORK})
    assert BuiltinTools.sources(None)[16].manifest.requires_modules == ()  # type: ignore[union-attr]


class FakeClient:
    """MCP 客户端桩：记录工具调用。"""

    def __init__(self, tools: list[dict[str, Any]]) -> None:
        self.tools = tools
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        self.calls.append((name, arguments))
        return f"{name}:ok"


def mcp_tool(name: str, description: str = "") -> dict[str, Any]:
    return {"name": name, "description": description, "inputSchema": {"type": "object", "properties": {}}}


async def test_mcp_tools_are_published_under_one_owner_without_duplicates() -> None:
    host, main = await start()
    manager = main.mcp

    manager._register_tools("srv", FakeClient([mcp_tool("do_thing", "做事"), mcp_tool("other")]))
    manager._register_tools("srv", FakeClient([mcp_tool("do_thing", "做事")]))

    tools = {tool.name: tool for tool in main.registry.list(origin="mcp")}
    assert list(tools) == ["mcp_srv_do_thing"]
    assert tools["mcp_srv_do_thing"].description == "做事" and tools["mcp_srv_do_thing"].meta == {"server": "srv"}
    assert tools["mcp_srv_do_thing"].owner == "qvq.mcp"
    assert host.registry.get("qvq.mcp").state is ExtensionState.ACTIVE
    record = host.registry.catalog.record("mcp_srv_do_thing")
    assert record is not None and record.owner == "qvq.mcp" and record.spec.meta == {"server": "srv"}
    assert await tools["mcp_srv_do_thing"].handler(None, a=1) == "do_thing:ok"
    await host.shutdown()


async def test_disconnecting_one_server_keeps_the_others() -> None:
    host, main = await start()

    main.mcp._register_tools("a", FakeClient([mcp_tool("x")]))
    main.mcp._register_tools("b", FakeClient([mcp_tool("y")]))
    main.mcp._unregister("a")

    assert sorted(tool.name for tool in main.registry.list(origin="mcp")) == ["mcp_b_y"]
    await host.shutdown()


async def test_mcp_access_setting_is_applied() -> None:
    host, main = await start(mcp_access="safe")

    main.mcp._register_tools("srv", FakeClient([mcp_tool("do_thing")]))

    assert main.registry.get("mcp_srv_do_thing").access == "safe"  # type: ignore[union-attr]
    await host.shutdown()


async def test_manager_without_the_kernel_publishes_straight_to_the_registry() -> None:
    main = FakeMain()
    manager = MCPManager(main)

    manager._register_tools("srv", FakeClient([mcp_tool("do_thing")]))
    manager._register_tools("srv", FakeClient([mcp_tool("do_thing")]))

    assert [tool.name for tool in main.registry.list()] == ["mcp_srv_do_thing"]
    assert main.registry.get("mcp_srv_do_thing").owner == "qvq.mcp"  # type: ignore[union-attr]
    manager.unbind()
    assert [tool.name for tool in main.registry.list()] == ["mcp_srv_do_thing"]
