from __future__ import annotations

import json

from QvQChat.core.contributions import Contributions, PromptPart, ToolSpec
from QvQChat.core.extension import ExtensionSource
from QvQChat.core.hooks import HookPoint, HookSpec
from QvQChat.core.manifest import ExtensionManifest
from QvQChat.core.permissions import Permission, PermissionPolicy
from QvQChat.core.registry import ExtensionRegistry, ExtensionState

SHELL_USER = "agent"


async def noop(context: object) -> None:
    return None


def source(extension_id: str, *, sensitive: bool, guarded_tool: bool = False) -> ExtensionSource:
    permissions = ["tools.register", "shell.exec"] if sensitive else ["tools.register"]
    manifest = ExtensionManifest.from_dict({
        "id": extension_id,
        "name": extension_id,
        "version": "1.0.0",
        "permissions": permissions,
    })
    required = frozenset({Permission.SHELL_EXEC}) if guarded_tool else frozenset()
    tool = ToolSpec(name=f"{extension_id}_tool", description="", parameters={}, permissions=required)
    return ExtensionSource.declared(manifest, Contributions(tools=(tool,)))


def tool_names(registry: ExtensionRegistry) -> list[str]:
    return [record.spec.name for record in registry.tools()]


async def test_apply_policy_holds_sensitive_extension_for_approval() -> None:
    registry = ExtensionRegistry()
    await registry.add(source(SHELL_USER, sensitive=True))
    assert tool_names(registry) == [f"{SHELL_USER}_tool"]

    changes = await registry.apply_policy(PermissionPolicy(approval="approved"))

    assert changes == {SHELL_USER: "pending_approval"}
    assert registry.get(SHELL_USER).state is ExtensionState.PENDING_APPROVAL
    assert tool_names(registry) == []


async def test_apply_policy_activates_pending_extension_once_approved() -> None:
    registry = ExtensionRegistry(policy=PermissionPolicy(approval="approved"))
    await registry.add(source(SHELL_USER, sensitive=True))
    assert registry.get(SHELL_USER).state is ExtensionState.PENDING_APPROVAL

    changes = await registry.apply_policy(PermissionPolicy(approval="approved", approved=[SHELL_USER]))

    assert changes == {SHELL_USER: "active"}
    assert tool_names(registry) == [f"{SHELL_USER}_tool"]


async def test_apply_policy_withholds_tools_whose_permission_is_denied() -> None:
    registry = ExtensionRegistry()
    await registry.add(source(SHELL_USER, sensitive=True, guarded_tool=True))
    assert tool_names(registry) == [f"{SHELL_USER}_tool"]

    changes = await registry.apply_policy(PermissionPolicy(denied={SHELL_USER: ["shell.exec"]}))

    assert changes == {}
    entry = registry.get(SHELL_USER)
    assert entry.state is ExtensionState.ACTIVE
    assert entry.grant.denied == frozenset({Permission.SHELL_EXEC})
    assert entry.withheld_tools == {f"{SHELL_USER}_tool": "permission:shell.exec"}
    assert tool_names(registry) == []


async def test_apply_policy_leaves_entries_outside_activation_flow_untouched() -> None:
    registry = ExtensionRegistry()
    await registry.add(source("tools", sensitive=False))
    await registry.add(source("off", sensitive=False))
    await registry.disable("off")

    changes = await registry.apply_policy(PermissionPolicy(approval="approved"))

    assert changes == {}
    assert registry.get("tools").state is ExtensionState.ACTIVE
    assert registry.get("off").state is ExtensionState.DISABLED


def test_contributions_to_dict_is_json_ready_and_omits_handlers() -> None:
    contributions = Contributions(
        tools=(
            ToolSpec(
                name="lookup",
                description="查询",
                parameters={"type": "object"},
                permissions=frozenset({Permission.TOOLS_REGISTER, Permission.NETWORK}),
            ),
        ),
        hooks=(HookSpec(point=HookPoint.GATE, handler=noop),),
        prompts=(PromptPart(kind="usage", text="先查天气"),),
        rejected=("skills[0]: name invalid",),
    )

    data = contributions.to_dict()

    assert json.dumps(data)
    assert set(data) == {"tools", "hooks", "prompts", "rejected"}
    assert data["tools"][0]["name"] == "lookup"
    assert data["tools"][0]["permissions"] == ["network", "tools.register"]
    assert data["hooks"] == [{"point": "run.gate", "priority": 0, "timeout": None, "module": "", "service": ""}]
    assert data["prompts"] == [{"kind": "usage", "text": "先查天气", "priority": 0, "required": False}]
    assert "handler" not in data["tools"][0]
    assert Contributions().to_dict() == {}
