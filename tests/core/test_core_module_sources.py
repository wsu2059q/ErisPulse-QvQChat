from __future__ import annotations

import asyncio

import pytest

from QvQChat.core.contributions import Contributions, HookSpec, ToolSpec
from QvQChat.core.errors import ManifestError
from QvQChat.core.extension import ExtensionSource
from QvQChat.core.hooks import HookPoint
from QvQChat.core.manifest import ExtensionManifest
from QvQChat.core.registry import ExtensionRegistry, ExtensionState


def manifest(extension_id: str, **extra: object) -> ExtensionManifest:
    data = {"id": extension_id, "name": extension_id.title(), "version": "1.0.0", "permissions": ["tools.register"]}
    return ExtensionManifest.from_dict({**data, **extra})  # type: ignore[arg-type]


def tool(name: str) -> ToolSpec:
    return ToolSpec(name=name, description="", parameters={}, module="Memes", service=name)


async def noop(context: object) -> None:
    return None


class Loader:
    """可编程的模块加载器：记录调用次数，按脚本依次返回结果。"""

    def __init__(self, *results: object) -> None:
        self.results = list(results)
        self.calls: list[str] = []

    async def __call__(self, module: str) -> tuple[ExtensionManifest, Contributions] | None:
        self.calls.append(module)
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]


def source(loader: Loader, module: str = "QvQMemes") -> ExtensionSource:
    return ExtensionSource.module(module, loader)


def names(registry: ExtensionRegistry) -> list[str]:
    return [item.spec.name for item in registry.tools()]


async def test_module_source_resolves_manifest_and_contributions_from_the_module() -> None:
    loader = Loader((
        manifest("memes", permissions=["tools.register", "hooks.register"]),
        Contributions(tools=(tool("send_sticker"),), hooks=(HookSpec(point=HookPoint.FINALIZE, handler=noop),)),
    ))
    registry = ExtensionRegistry(available_modules=lambda: ["QvQMemes"])

    entry = await registry.add(source(loader))

    assert entry is not None and entry.state is ExtensionState.ACTIVE
    assert entry.kind == "module" and entry.module == "QvQMemes" and entry.manifest.id == "memes"
    assert names(registry) == ["send_sticker"]
    assert registry.hooks.owners(HookPoint.FINALIZE) == ("memes",)
    assert loader.calls == ["QvQMemes"]


async def test_module_without_extension_is_not_registered() -> None:
    loader = Loader(None)
    registry = ExtensionRegistry()

    entry = await registry.add(source(loader))

    assert entry is None and registry.entries == () and loader.calls == ["QvQMemes"]


async def test_module_extension_waits_when_its_carrier_module_is_not_loaded() -> None:
    loader = Loader((manifest("memes"), Contributions()))
    modules: set[str] = set()
    registry = ExtensionRegistry(available_modules=lambda: modules)

    entry = await registry.add(source(loader))

    assert entry is not None and entry.state is ExtensionState.WAITING_DEPENDENCIES
    assert entry.detail == "QvQMemes"

    modules.add("QvQMemes")
    assert (await registry.activate("memes")).state is ExtensionState.ACTIVE


async def test_sync_removes_extensions_whose_module_is_gone() -> None:
    loader = Loader((manifest("memes"), Contributions(tools=(tool("send_sticker"),))))
    registry = ExtensionRegistry(available_modules=lambda: ["QvQMemes"])
    await registry.add(source(loader))

    changes = await registry.sync_modules([])

    assert changes == {"memes": "removed"}
    assert registry.entries == () and names(registry) == []


async def test_sync_refreshes_contributions_of_changed_modules() -> None:
    loader = Loader(
        (manifest("memes"), Contributions(tools=(tool("send_sticker"),))),
        (manifest("memes"), Contributions(tools=(tool("send_sticker"), tool("pick_sticker")))),
    )
    registry = ExtensionRegistry(available_modules=lambda: ["QvQMemes"])
    await registry.add(source(loader))
    assert names(registry) == ["send_sticker"]

    changes = await registry.sync_modules(["QvQMemes"], changed=["QvQMemes"])

    assert changes == {"memes": "active"}
    assert names(registry) == ["send_sticker", "pick_sticker"]
    assert [item["kind"] for item in registry.status()] == ["module"]


async def test_sync_leaves_unchanged_modules_alone() -> None:
    loader = Loader((manifest("memes"), Contributions(tools=(tool("send_sticker"),))))
    registry = ExtensionRegistry(available_modules=lambda: ["QvQMemes"])
    await registry.add(source(loader))

    changes = await registry.sync_modules(["QvQMemes"], changed=["OtherModule"])

    assert changes == {}
    assert loader.calls == ["QvQMemes"]


async def test_sync_rejects_a_module_that_turned_invalid() -> None:
    loader = Loader((manifest("memes"), Contributions(tools=(tool("send_sticker"),))), None)
    loader.results[1] = "not a manifest"
    registry = ExtensionRegistry(available_modules=lambda: ["QvQMemes"])
    await registry.add(source(loader))

    changes = await registry.sync_modules(["QvQMemes"], changed=["QvQMemes"])

    assert changes == {"memes": "invalid"}
    assert registry.entries == () and names(registry) == []


async def test_sync_keeps_a_disabled_module_extension_disabled() -> None:
    loader = Loader((manifest("memes"), Contributions(tools=(tool("send_sticker"),))))
    registry = ExtensionRegistry(available_modules=lambda: ["QvQMemes"])
    await registry.add(source(loader))
    await registry.deactivate("memes")
    await registry.disable("memes")

    changes = await registry.sync_modules(["QvQMemes"], changed=["QvQMemes"])

    assert changes == {"memes": "disabled"}
    assert registry.get("memes").state is ExtensionState.DISABLED and names(registry) == []


async def test_sync_retries_extensions_waiting_for_dependencies() -> None:
    loader = Loader((manifest("renderer"), Contributions()))
    loader.results[0] = (manifest("renderer", requires_modules=["Takumi"]), Contributions())
    modules: set[str] = {"QvQMemes"}
    registry = ExtensionRegistry(available_modules=lambda: modules)
    entry = await registry.add(source(loader, "QvQMemes"))
    assert entry is not None and entry.state is ExtensionState.WAITING_DEPENDENCIES
    assert entry.detail == "Takumi"

    modules.add("Takumi")
    changes = await registry.sync_modules(modules)

    assert changes == {"renderer": ExtensionState.ACTIVE.value}


async def test_sync_reports_still_missing_dependencies() -> None:
    loader = Loader((manifest("renderer", requires_modules=["Takumi"]), Contributions()))
    registry = ExtensionRegistry(available_modules=lambda: ["QvQMemes"])
    await registry.add(source(loader, "QvQMemes"))

    changes = await registry.sync_modules(["QvQMemes"])

    assert changes == {"renderer": ExtensionState.WAITING_DEPENDENCIES.value}


async def test_invalid_manifest_from_module_is_raised_on_add() -> None:
    async def loader(module: str) -> tuple[ExtensionManifest, Contributions]:
        return "broken", Contributions()  # type: ignore[return-value]

    registry = ExtensionRegistry()

    with pytest.raises(ManifestError, match="invalid manifest"):
        await registry.add(ExtensionSource.module("QvQMemes", loader))
    assert registry.entries == ()


async def test_module_loader_timeout_is_bounded() -> None:
    async def loader(module: str) -> tuple[ExtensionManifest, Contributions]:
        await asyncio.sleep(5)
        return manifest("memes"), Contributions()

    registry = ExtensionRegistry(activate_timeout=0.05)

    entry = await registry.add(ExtensionSource.module("QvQMemes", loader))

    assert entry is None and registry.entries == ()
