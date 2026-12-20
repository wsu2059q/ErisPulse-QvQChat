from __future__ import annotations

import pytest

from QvQChat.core.errors import ManifestError, PermissionDeniedError, PermissionPolicyError
from QvQChat.core.permissions import (
    LOW_RISK_PERMISSIONS,
    SENSITIVE_PERMISSIONS,
    Permission,
    PermissionGrant,
    PermissionPolicy,
)


def test_parse_accepts_enum_case_insensitive_string_and_rejects_unknown() -> None:
    assert Permission.parse(Permission.UI) is Permission.UI
    assert Permission.parse(" Message.SEND ") is Permission.MESSAGE_SEND
    with pytest.raises(ManifestError, match="unknown permission"):
        Permission.parse("MESSAGE_SEND")
    with pytest.raises(ManifestError, match="unknown permission"):
        Permission.parse("shell.excec")


def test_parse_all_deduplicates_and_validates_container() -> None:
    assert Permission.parse_all(None) == frozenset()
    assert Permission.parse_all(["ui", "ui", "network"]) == frozenset({Permission.UI, Permission.NETWORK})
    with pytest.raises(ManifestError, match="must be a list"):
        Permission.parse_all("ui")
    with pytest.raises(ManifestError, match="unknown permission"):
        Permission.parse_all(["ui", "nope"])


def test_grant_only_covers_declared_permissions() -> None:
    grant = PermissionGrant(
        declared=frozenset({Permission.MESSAGE_SEND, Permission.TOOLS_REGISTER}),
        denied=frozenset({Permission.MESSAGE_SEND, Permission.NETWORK}),
    )

    assert grant.granted == frozenset({Permission.TOOLS_REGISTER})
    assert grant.is_granted(Permission.TOOLS_REGISTER)
    assert not grant.is_granted(Permission.MESSAGE_SEND)
    assert not grant.is_granted(Permission.NETWORK)


def test_declared_permissions_are_granted_by_default() -> None:
    policy = PermissionPolicy()

    grant = policy.decide("weather", ["message.send", "ui"])

    assert grant.denied == frozenset()
    assert grant.granted == frozenset({Permission.MESSAGE_SEND, Permission.UI})


def test_policy_denies_listed_permissions_per_extension() -> None:
    policy = PermissionPolicy(denied={"weather": ["message.send"]})

    grant = policy.decide("weather", ["message.send", "ui"])

    assert grant.granted == frozenset({Permission.UI})
    assert policy.decide("other", ["message.send"]).granted == frozenset({Permission.MESSAGE_SEND})


def test_policy_wildcard_denies_every_declared_permission() -> None:
    policy = PermissionPolicy(denied={"weather": ["*"]})

    grant = policy.decide("weather", ["message.send", "ui"])

    assert grant.denied == grant.declared
    assert grant.granted == frozenset()


def test_policy_rejects_invalid_configuration() -> None:
    with pytest.raises(PermissionPolicyError, match="unknown approval mode"):
        PermissionPolicy(approval="open")
    with pytest.raises(PermissionPolicyError, match="must be a list"):
        PermissionPolicy(denied={"weather": "ui"})
    with pytest.raises(PermissionPolicyError, match="unknown permission"):
        PermissionPolicy(denied={"weather": ["nope"]})


def test_policy_describes_denied_rules() -> None:
    policy = PermissionPolicy(denied={"b": ["*"], "a": ["ui", "network"]})

    assert policy.describe_denied() == {"a": ["network", "ui"], "b": ["*"]}


@pytest.mark.parametrize("approval", ["installed", "approved"])
@pytest.mark.parametrize("first_party", [True, False])
def test_approval_only_applies_to_third_party_sensitive_extensions(approval: str, first_party: bool) -> None:
    policy = PermissionPolicy(approval=approval)
    declared = frozenset({Permission.SHELL_EXEC, Permission.UI})

    needed = policy.needs_approval("tools.shell", declared, first_party=first_party)

    assert needed is (approval == "approved" and not first_party)


def test_low_risk_extension_never_needs_approval() -> None:
    policy = PermissionPolicy(approval="approved")
    low_risk = frozenset({Permission.UI, Permission.TOOLS_REGISTER, Permission.RUN_OBSERVE})

    assert not policy.needs_approval("weather", low_risk, first_party=False)


def test_sensitive_permissions_are_everything_beyond_the_low_risk_set() -> None:
    assert frozenset(Permission) == SENSITIVE_PERMISSIONS | LOW_RISK_PERMISSIONS
    assert not SENSITIVE_PERMISSIONS & LOW_RISK_PERMISSIONS


def test_all_sensitive_permissions_trigger_approval() -> None:
    policy = PermissionPolicy(approval="approved")

    for permission in SENSITIVE_PERMISSIONS:
        assert policy.needs_approval("ext", frozenset({permission}), first_party=False), permission


def test_approve_and_revoke_change_approval_state() -> None:
    policy = PermissionPolicy(approval="approved")
    declared = frozenset({Permission.SHELL_EXEC})
    assert policy.needs_approval("shell", declared, first_party=False)

    policy.approve("shell")

    assert policy.approved == frozenset({"shell"})
    assert not policy.needs_approval("shell", declared, first_party=False)

    policy.revoke_approval("shell")

    assert policy.needs_approval("shell", declared, first_party=False)


def test_permission_denied_error_carries_permission() -> None:
    error = PermissionDeniedError("denied", extension_id="weather", permission="network")

    assert error.extension_id == "weather"
    assert error.permission == "network"
