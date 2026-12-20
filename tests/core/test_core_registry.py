from __future__ import annotations

import asyncio
import re

import pytest

from QvQChat.core.contributions import Contributions, PromptPart, ProviderSpec, SkillEntry, ToolSpec
from QvQChat.core.errors import (
    ApiVersionError,
    ExtensionNotFoundError,
    ExtensionStateError,
    PermissionDeniedError,
)
from QvQChat.core.extension import Extension, ExtensionAPI, ExtensionSource
from QvQChat.core.hooks import HookPoint, HookSpec
from QvQChat.core.manifest import ExtensionManifest
from QvQChat.core.permissions import Permission, PermissionPolicy
from QvQChat.core.registry import ExtensionRegistry, ExtensionState
from QvQChat.core.storage import MemoryStorage


def manifest(
    extension_id: str = "weather",
    permissions: tuple[str, ...] = ("tools.register", "hooks.register"),
    **extra: object,
) -> ExtensionManifest:
    data = {"id": extension_id, "name": extension_id.title(), "version": "1.0.0", "permissions": list(permissions)}
    return ExtensionManifest.from_dict({**data, **extra})  # type: ignore[arg-type]


def tool(name: str, permissions: frozenset[Permission] | None = None) -> ToolSpec:
    return ToolSpec(name=name, description="", parameters={}, permissions=permissions or frozenset())


async def noop(context: object) -> None:
    return None


def hook(point: HookPoint = HookPoint.GATE) -> HookSpec:
    return HookSpec(point=point, handler=noop)


def declared(
    extension_id: str = "weather", contributions: Contributions | None = None, **extra: object
) -> ExtensionSource:
    return ExtensionSource.declared(manifest(extension_id, **extra), contributions)


def tool_names(registry: ExtensionRegistry) -> list[str]:
    return [item.spec.name for item in registry.tools()]


async def test_declared_extension_publishes_every_contribution_kind() -> None:
    panel = {"cards": [{"title": "今日", "text": "晴"}], "actions": []}
    contributions = Contributions(
        tools=(tool("get_weather"),),
        hooks=(hook(), hook(HookPoint.FINALIZE)),
        prompts=(PromptPart(kind="usage", text="先查天气"),),
        skills=(SkillEntry("weather", "查天气", "步骤"),),
        knowledge=(),
        memories=(),
        personas=(),
        media=(),
        providers=(),
        panel=None,
    )
    remote = Contributions.from_dict(
        {
            "knowledge": [{"title": "气候", "content": "季风气候"}],
            "memory": [{"content": "主人怕冷"}],
            "personas": [{"id": "forecaster", "name": "预报员", "system": "你预报天气"}],
            "panel": panel,
            "media": [{"kind": "sticker", "service": "send_sticker"}],
            "providers": [{"capability": "participation.decision", "service": "qvq_decision"}],
        },
        module="WeatherModule",
    )
    assert remote.rejected == ()
    registry = ExtensionRegistry()
    full = ("tools.register", "hooks.register", "context.inject", "ui", "message.send", "providers.register")

    entry = await registry.add(declared("weather", Contributions.merge(contributions, remote), permissions=full))

    assert entry is not None and entry.state is ExtensionState.ACTIVE
    assert tool_names(registry) == ["get_weather"]
    assert registry.hooks.owners(HookPoint.GATE) == ("weather",)
    assert registry.hooks.owners(HookPoint.FINALIZE) == ("weather",)
    assert registry.collect("prompts") == (("weather", PromptPart(kind="usage", text="先查天气")),)
    for kind in ("skills", "knowledge", "memories", "personas", "media", "providers", "panel"):
        assert [owner for owner, _ in registry.collect(kind)] == ["weather"], kind
    assert entry.withheld_tools == {} and entry.activated_at > 0


async def test_extension_class_receives_api_and_can_publish_dynamically() -> None:
    seen: dict[str, ExtensionAPI | object] = {}

    class Weather(Extension):
        MANIFEST = manifest(
            "weather",
            (
                "tools.register",
                "hooks.register",
                "message.send",
                "module.call",
                "storage.read",
                "storage.write",
            ),
        )

        def contributions(self) -> Contributions:
            return Contributions(tools=(tool("forecast"),))

        async def on_activate(self) -> None:
            seen["api"] = self.api
            await self.storage.set("city", "北京")
            self.api.publish_tools([tool("now"), tool("forecast")])
            self.api.register_hook(hook(HookPoint.DELIVER))

    registry = ExtensionRegistry()

    entry = await registry.add(ExtensionSource.of(Weather))

    api = seen["api"]
    assert isinstance(api, ExtensionAPI) and api.extension_id == "weather"
    assert await api.storage.keys() == ["city"]
    assert entry.kind == "process" and entry.module == "" and entry.state is ExtensionState.ACTIVE
    assert tool_names(registry) == ["now", "forecast"]
    assert registry.hooks.owners(HookPoint.DELIVER) == ("weather",)
    assert entry.instance is not None and entry.instance.manifest.id == "weather"


async def test_api_publish_and_hooks_require_their_permissions() -> None:
    class Limited(Extension):
        MANIFEST = manifest("limited", permissions=())

        async def on_activate(self) -> None:
            with pytest.raises(PermissionDeniedError, match=re.escape("tools.register")):
                self.api.publish_tools([tool("x")])
            with pytest.raises(PermissionDeniedError, match=re.escape("hooks.register")):
                self.api.register_hook(hook())
            assert not self.api.has_permission(Permission.TOOLS_REGISTER)

    registry = ExtensionRegistry()

    entry = await registry.add(ExtensionSource.of(Limited))

    assert entry is not None and entry.state is ExtensionState.ACTIVE
    assert registry.tools() == []


async def test_api_call_module_is_gated_and_optional() -> None:
    calls: list[tuple[str, str, dict]] = []

    async def module_call(
        module: str, service: str, *args: object, timeout: float | None = None, **kwargs: object
    ) -> str:
        calls.append((module, service, {"args": args, "timeout": timeout, **kwargs}))
        return "ok"

    class Caller(Extension):
        MANIFEST = manifest("caller", ("module.call",))

        async def on_activate(self) -> None:
            assert await self.api.call_module("Takumi", "render", html="<b>", timeout=3) == "ok"

    class Silent(Extension):
        MANIFEST = manifest("silent", ())

        async def on_activate(self) -> None:
            with pytest.raises(PermissionDeniedError, match=re.escape("module.call")):
                await self.api.call_module("Takumi", "render")

    registry = ExtensionRegistry(module_call=module_call)
    await registry.add(ExtensionSource.of(Caller))
    await registry.add(ExtensionSource.of(Silent))
    bare = ExtensionRegistry()
    api = ExtensionAPI(
        manifest=manifest("m", ("module.call",)),
        grant=bare.policy.decide("m", ["module.call"]),
        backend=MemoryStorage(),
        hooks=bare.hooks,
        catalog=bare.catalog,
    )

    assert calls == [("Takumi", "render", {"args": (), "timeout": 3, "html": "<b>"})]
    with pytest.raises(Exception, match="module calls are not available"):
        await api.call_module("Takumi", "render")


async def test_permissions_gate_contributions() -> None:
    policy = PermissionPolicy(denied={"weather": ["message.send"], "quiet": ["*"]})
    registry = ExtensionRegistry(policy=policy)
    needs_send = frozenset({Permission.MESSAGE_SEND})

    weather = await registry.add(
        declared(
            "weather",
            Contributions(
                tools=(tool("send", needs_send), tool("read")), hooks=(hook(),), prompts=(PromptPart("k", "t"),)
            ),
            permissions=("tools.register", "hooks.register", "context.inject", "message.send"),
        )
    )
    quiet = await registry.add(
        declared("quiet", Contributions(tools=(tool("x"),), hooks=(hook(),), prompts=(PromptPart("k", "p"),)))
    )

    assert weather is not None and weather.withheld_tools == {"send": "permission:message.send"}
    assert weather.dropped == {} and tool_names(registry) == ["read"]
    assert quiet is not None and quiet.state is ExtensionState.ACTIVE
    assert quiet.withheld_tools == {"x": "permission:tools.register"}
    assert sorted(item.value for item in quiet.grant.denied) == ["hooks.register", "tools.register"]
    assert quiet.dropped == {"hooks": 1, "prompts": 1}
    assert registry.hooks.owners(HookPoint.GATE) == ("weather",)
    assert registry.collect("prompts") == (("weather", PromptPart(kind="k", text="t")),)
    assert registry.status()[1]["dropped"] == {"hooks": 1, "prompts": 1}


async def test_third_party_sensitive_extension_waits_for_approval() -> None:
    registry = ExtensionRegistry(policy=PermissionPolicy(approval="approved"))

    entry = await registry.add(
        declared("shell", Contributions(tools=(tool("run"),)), permissions=("tools.register", "shell.exec"))
    )

    assert entry is not None and entry.state is ExtensionState.PENDING_APPROVAL
    assert entry.detail == "shell.exec" and registry.tools() == []


async def test_first_party_sensitive_extension_activates_at_once() -> None:
    first_party = ExtensionManifest.from_dict(
        {"id": "qvq.shell", "name": "Shell", "version": "1.0.0", "permissions": ["tools.register", "shell.exec"]},
        first_party=True,
    )
    registry = ExtensionRegistry(policy=PermissionPolicy(approval="approved"))

    entry = await registry.add(ExtensionSource.declared(first_party, Contributions(tools=(tool("run"),))))

    assert entry is not None and entry.state is ExtensionState.ACTIVE
    assert entry.manifest.first_party is True


async def test_approval_flow_unblocks_activation() -> None:
    registry = ExtensionRegistry(policy=PermissionPolicy(approval="approved"))
    entry = await registry.add(declared("shell", permissions=("tools.register", "shell.exec")))
    assert entry is not None and entry.state is ExtensionState.PENDING_APPROVAL

    registry.approve("shell")
    activated = await registry.activate("shell")

    assert activated.state is ExtensionState.ACTIVE
    assert registry.policy.approved == frozenset({"shell"})
    with pytest.raises(ExtensionStateError, match="not pending approval"):
        registry.approve("shell")


async def test_missing_module_dependency_waits_then_activates() -> None:
    modules: set[str] = set()
    registry = ExtensionRegistry(available_modules=lambda: modules)

    entry = await registry.add(declared("renderer", requires_modules=("Takumi",)))

    assert entry is not None and entry.state is ExtensionState.WAITING_DEPENDENCIES
    assert entry.detail == "Takumi" and registry.tools() == []

    modules.add("Takumi")
    states = await registry.activate_pending()

    assert states == {"renderer": ExtensionState.ACTIVE}


async def test_dependency_check_is_skipped_when_module_listing_is_unknown() -> None:
    registry = ExtensionRegistry()

    entry = await registry.add(declared("renderer", requires_modules=("Takumi",)))

    assert entry is not None and entry.state is ExtensionState.ACTIVE


async def test_pending_activation_puts_builtin_first_and_skips_disabled() -> None:
    order: list[str] = []

    def tracked(name: str):  # type: ignore[no-untyped-def]
        async def on_activate(extension: object) -> None:
            order.append(name)

        return on_activate

    registry = ExtensionRegistry()
    third = ExtensionSource.declared(manifest("zeta"), None, on_activate=tracked("zeta"))
    first_party = ExtensionManifest.from_dict({"id": "qvq.core", "name": "Core", "version": "1.0.0"}, first_party=True)
    core = ExtensionSource.declared(first_party, None, on_activate=tracked("core"), kind="builtin")
    off = ExtensionSource.declared(manifest("off"), None, on_activate=tracked("off"))
    await registry.add(third, activate=False)
    await registry.add(core, activate=False)
    await registry.add(off, activate=False)
    await registry.disable("off")

    states = await registry.activate_pending()

    assert order == ["core", "zeta"]
    assert states == {"qvq.core": ExtensionState.ACTIVE, "zeta": ExtensionState.ACTIVE}
    assert registry.get("off").state is ExtensionState.DISABLED


async def test_failed_activation_is_isolated_and_recycles_partial_contributions() -> None:
    broken = True

    class Flaky(Extension):
        MANIFEST = manifest("flaky")

        async def on_activate(self) -> None:
            self.api.publish_tools([tool("half")])
            self.api.register_hook(hook())
            if broken:
                raise RuntimeError("boom")

    registry = ExtensionRegistry()
    entry = await registry.add(ExtensionSource.of(Flaky))
    other = await registry.add(declared("healthy", Contributions(tools=(tool("ok"),))))

    assert entry is not None and entry.state is ExtensionState.FAILED
    assert entry.error == "RuntimeError: boom" and entry.failures == 1 and entry.instance is None
    assert tool_names(registry) == ["ok"]
    assert not registry.hooks.has_handlers(HookPoint.GATE)
    assert other is not None and other.state is ExtensionState.ACTIVE

    broken = False
    recovered = await registry.activate("flaky")

    assert recovered.state is ExtensionState.ACTIVE and recovered.error == ""
    assert sorted(tool_names(registry)) == ["half", "ok"]


async def test_activation_timeout_fails_the_extension() -> None:
    class Slow(Extension):
        MANIFEST = manifest("slow")

        async def on_activate(self) -> None:
            await asyncio.sleep(5)

    registry = ExtensionRegistry(activate_timeout=0.05)

    entry = await registry.add(ExtensionSource.of(Slow))

    assert entry is not None and entry.state is ExtensionState.FAILED
    assert entry.error == "activation timed out after 0.05s"


async def test_deactivate_calls_hook_and_recycles_contributions() -> None:
    calls: list[str] = []

    async def on_activate(extension: object) -> None:
        calls.append("activate")

    async def on_deactivate(extension: object) -> None:
        calls.append("deactivate")

    source = ExtensionSource.declared(
        manifest("weather"),
        Contributions(tools=(tool("a"),), hooks=(hook(),), prompts=(PromptPart("k", "t"),)),
        on_activate=on_activate,
        on_deactivate=on_deactivate,
    )
    registry = ExtensionRegistry()
    await registry.add(source)

    entry = await registry.deactivate("weather")

    assert calls == ["activate", "deactivate"]
    assert entry.state is ExtensionState.REGISTERED and entry.instance is None
    assert registry.tools() == [] and not registry.hooks.has_handlers(HookPoint.GATE)
    assert registry.collect("prompts") == () and registry.active_ids() == ()

    assert (await registry.deactivate("weather")).state is ExtensionState.REGISTERED
    assert calls == ["activate", "deactivate"]

    reactivated = await registry.activate("weather")

    assert reactivated.state is ExtensionState.ACTIVE and calls == ["activate", "deactivate", "activate"]
    assert tool_names(registry) == ["a"]


async def test_deactivate_tolerates_failing_hook_and_recycles_anyway() -> None:
    async def on_deactivate(extension: object) -> None:
        raise ValueError("cleanup broke")

    source = ExtensionSource.declared(
        manifest("weather"), Contributions(tools=(tool("a"),), hooks=(hook(),)), on_deactivate=on_deactivate
    )
    registry = ExtensionRegistry()
    await registry.add(source)

    entry = await registry.deactivate("weather")

    assert entry.state is ExtensionState.REGISTERED
    assert registry.tools() == [] and not registry.hooks.has_handlers(HookPoint.GATE)


async def test_remove_disable_enable_and_unknown_extension() -> None:
    registry = ExtensionRegistry()
    await registry.add(declared("weather", Contributions(tools=(tool("a"),))))
    await registry.add(declared("notes", Contributions(tools=(tool("n"),))))

    assert (await registry.disable("weather")).state is ExtensionState.DISABLED
    with pytest.raises(ExtensionStateError, match="is disabled"):
        await registry.activate("weather")
    assert tool_names(registry) == ["n"]
    assert (await registry.deactivate("weather")).state is ExtensionState.DISABLED
    assert (await registry.disable("weather")).state is ExtensionState.DISABLED

    assert registry.enable("weather").state is ExtensionState.REGISTERED
    assert (await registry.activate("weather")).state is ExtensionState.ACTIVE

    await registry.remove("weather")

    assert registry.active_ids() == ("notes",)
    with pytest.raises(ExtensionNotFoundError):
        registry.get("weather")
    await registry.remove("notes")
    assert registry.entries == ()


async def test_readding_same_source_keeps_it_active() -> None:
    source = declared("weather", Contributions(tools=(tool("a"),)))
    registry = ExtensionRegistry()
    await registry.add(source)

    entry = await registry.add(source)

    assert entry is not None and entry.state is ExtensionState.ACTIVE
    assert tool_names(registry) == ["a"]


async def test_id_conflict_from_another_source_is_skipped() -> None:
    async def loader(module: str) -> tuple[ExtensionManifest, Contributions]:
        return manifest("weather"), Contributions()

    registry = ExtensionRegistry()
    await registry.add(declared("weather"))

    duplicate = await registry.add(ExtensionSource.module("OtherModule", loader))

    assert duplicate is None
    assert [item["module"] for item in registry.status()] == [""]


async def test_unsupported_api_version_is_rejected_at_registration() -> None:
    with pytest.raises(ApiVersionError):
        await ExtensionRegistry().add(ExtensionSource.declared(manifest("future", api_version=99), None))


async def test_shutdown_deactivates_everything_and_clears_registry() -> None:
    registry = ExtensionRegistry()
    await registry.add(declared("weather", Contributions(tools=(tool("a"),), hooks=(hook(),))))
    await registry.add(declared("off", None), activate=False)
    await registry.disable("off")

    await registry.shutdown()

    assert registry.entries == () and registry.tools() == []
    assert not registry.hooks.has_handlers(HookPoint.GATE)


async def test_status_exposes_manifest_state_and_grants() -> None:
    policy = PermissionPolicy(denied={"weather": ["message.send"]})
    registry = ExtensionRegistry(policy=policy)
    await registry.add(
        declared(
            "weather",
            Contributions(tools=(tool("send", frozenset({Permission.MESSAGE_SEND})),)),
            permissions=("tools.register", "hooks.register", "message.send"),
        )
    )

    status = registry.status()[0]

    assert status["id"] == "weather" and status["state"] == "active" and status["kind"] == "process"
    assert status["granted"] == ["hooks.register", "tools.register"] and status["denied"] == ["message.send"]
    assert status["withheld_tools"] == {"send": "permission:message.send"}
    assert status["counts"] == {"tools": 1} and status["error"] == "" and status["failures"] == 0


async def test_source_without_manifest_is_rejected() -> None:
    class Invalid(Extension):
        pass

    with pytest.raises(Exception, match="must declare a MANIFEST"):
        ExtensionSource.of(Invalid)


async def test_providers_are_gated_by_their_own_permission() -> None:
    provider = ProviderSpec(capability="participation.decision", service="qvq_decision")
    registry = ExtensionRegistry()
    entry = await registry.add(
        declared("weather", Contributions(providers=(provider,)), permissions=("hooks.register",))
    )
    assert entry is not None and entry.state is ExtensionState.ACTIVE
    assert registry.collect("providers") == ()
    assert entry.dropped == {"providers": 1}

    granted = ExtensionRegistry()
    ok = await granted.add(declared("other", Contributions(providers=(provider,)), permissions=("providers.register",)))
    assert ok is not None and ok.dropped == {}
    assert [owner for owner, _ in granted.collect("providers")] == ["other"]


async def test_deactivate_callback_failure_does_not_block_recycling() -> None:
    class Log:
        def __init__(self) -> None:
            self.warnings: list[str] = []

        def info(self, message: str) -> None:
            pass

        def warning(self, message: str) -> None:
            self.warnings.append(message)

        def debug(self, message: str) -> None:
            pass

    async def broken(extension: object) -> None:
        raise RuntimeError("cleanup broke")

    logger = Log()
    registry = ExtensionRegistry(logger=logger)
    source = ExtensionSource.declared(manifest("weather"), Contributions(tools=(tool("a"),)), on_deactivate=broken)
    await registry.add(source)
    fresh = await registry.deactivate("weather")
    assert fresh.state is ExtensionState.REGISTERED
    assert tool_names(registry) == []
    assert any("on_deactivate failed" in line for line in logger.warnings)
