"""生态桥工具以第一方扩展 qvq.eco 发布并遵守启停策略。"""

from __future__ import annotations

import sys
from pathlib import Path

from QvQChat.bridge.ecosystem import ECO_EXTENSION_ID, EcosystemBridge
from QvQChat.core import Permission
from QvQChat.core.registry import ExtensionState
from QvQChat.extensions import ExtensionHost

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fakes import FakeMain


async def start(catalog: dict | None = None, **config):
    main = FakeMain(catalog, **config)
    main.eco = EcosystemBridge(main)
    host = ExtensionHost(main)
    await host.start()
    return host, main


async def test_eco_refresh_publishes_tools_under_extension_owner() -> None:
    catalog = {"Weather": [{"name": "get_weather", "signature": "(city: str)", "description": "查询天气"}]}
    host, main = await start(catalog)

    info = await main.eco.refresh()

    assert info["tools"] == 1
    tool = main.registry.get("eco_Weather_get_weather")
    assert tool is not None and tool.owner == ECO_EXTENSION_ID
    assert host.registry.get(ECO_EXTENSION_ID).state is ExtensionState.ACTIVE
    record = host.registry.catalog.record("eco_Weather_get_weather")
    assert record is not None and record.owner == ECO_EXTENSION_ID
    assert record.spec.permissions == frozenset({Permission.MODULE_CALL})
    await host.shutdown()


async def test_disabling_eco_extension_removes_tools_and_blocks_refresh() -> None:
    catalog = {"Weather": [{"name": "get_weather", "signature": "(city: str)"}]}
    host, main = await start(catalog)
    await main.eco.refresh()
    assert main.registry.get("eco_Weather_get_weather") is not None

    changes = await host.apply_policy({"extension_disabled": [ECO_EXTENSION_ID]})
    assert changes == {ECO_EXTENSION_ID: "disabled"}
    assert host.registry.get(ECO_EXTENSION_ID).state is ExtensionState.DISABLED
    assert main.registry.get("eco_Weather_get_weather") is None

    info = await main.eco.refresh()
    assert info["tools"] == 0
    assert main.registry.get("eco_Weather_get_weather") is None

    changes = await host.apply_policy({"extension_disabled": []})
    assert changes == {ECO_EXTENSION_ID: "active"}
    assert host.registry.get(ECO_EXTENSION_ID).state is ExtensionState.ACTIVE
    assert main.registry.get("eco_Weather_get_weather") is not None
    await host.shutdown()
