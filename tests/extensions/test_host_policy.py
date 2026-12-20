from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from QvQChat.core.registry import ExtensionState
from QvQChat.extensions import ExtensionHost

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fakes import FakeMain

WEB = "qvq.tools.web"


async def start(**config: Any) -> tuple[ExtensionHost, FakeMain]:
    main = FakeMain(**config)
    host = ExtensionHost(main)
    await host.start()
    return host, main


def owns_tools(host: ExtensionHost, extension_id: str) -> bool:
    return any(record.owner == extension_id for record in host.registry.tools(available_only=False))


async def test_start_keeps_listed_extension_disabled() -> None:
    host, main = await start(extension_disabled=[WEB])

    assert host.registry.get(WEB).state is ExtensionState.DISABLED
    assert not owns_tools(host, WEB)
    assert all(tool.owner != WEB for tool in main.registry.list())


async def test_apply_policy_disables_listed_extension_and_reprojects_tools() -> None:
    host, main = await start()
    before = {tool.name for tool in main.registry.list()}
    assert owns_tools(host, WEB)

    changes = await host.apply_policy({"extension_disabled": [WEB]})

    assert changes == {WEB: "disabled"}
    assert host.registry.get(WEB).state is ExtensionState.DISABLED
    assert not owns_tools(host, WEB)
    assert {tool.name for tool in main.registry.list()} < before


async def test_apply_policy_reactivates_extension_removed_from_list() -> None:
    host, main = await start(extension_disabled=[WEB])
    without = {tool.name for tool in main.registry.list()}

    changes = await host.apply_policy({"extension_disabled": []})

    assert changes == {WEB: "active"}
    assert owns_tools(host, WEB)
    assert {tool.name for tool in main.registry.list()} > without
