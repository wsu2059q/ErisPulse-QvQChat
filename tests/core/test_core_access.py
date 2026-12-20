"""工具访问策略：按主体角色、工具声明与运行时规则判定可见性与放行。"""

from __future__ import annotations

from collections.abc import Sequence

from QvQChat.core.access import (
    REASON_ADMIN_ONLY,
    REASON_DISABLED,
    REASON_NOT_SAFE,
    REASON_SANDBOX_DISABLED,
    REASON_SANDBOX_UNAVAILABLE,
    REASON_UNTRUSTED,
    AccessPolicy,
    AccessRules,
    AccessVerdict,
    Decision,
    Principal,
    Role,
)
from QvQChat.core.contributions import (
    ACCESS_SAFE,
    FS_SCOPE_WORKSPACE,
    RISK_DANGER,
    SandboxRequirement,
    ToolSpec,
)

MEMBER = Principal(user_id="u1")
ADMIN = Principal(user_id="u2", role=Role.ADMIN)


def spec(name: str = "run_command", **overrides: object) -> ToolSpec:
    data: dict[str, object] = {"description": "", "parameters": {}}
    return ToolSpec(name=name, **data, **overrides)  # type: ignore[arg-type]


def test_privileged_principals_and_full_access_bypass_everything_except_disabled() -> None:
    policy = AccessPolicy(AccessRules(admin_tools=("run_*",), disabled_tools=("web_*",)))
    assert policy.decide(spec(), ADMIN).decision is Decision.ALLOW
    assert policy.decide(spec(), Principal(user_id="l", role=Role.LOCAL)).decision is Decision.ALLOW
    assert policy.decide(spec(), Principal(user_id="o", role=Role.OWNER)).decision is Decision.ALLOW
    assert policy.decide(spec(), Principal(user_id="f", full_access=True)).decision is Decision.ALLOW
    disabled = spec(name="web_search")
    assert policy.decide(disabled, ADMIN) == AccessVerdict(Decision.DENY, REASON_DISABLED)
    assert policy.decide(disabled, Principal(user_id="f", full_access=True)).reason == REASON_DISABLED
    assert policy.visible(disabled, ADMIN) is False


def test_admin_tools_deny_members_even_when_the_tool_is_safe() -> None:
    policy = AccessPolicy(AccessRules(admin_tools=("run_command",)))
    assert policy.decide(spec(access=ACCESS_SAFE), MEMBER) == AccessVerdict(Decision.DENY, REASON_ADMIN_ONLY)


def test_members_need_safe_access_or_a_safe_tools_rule() -> None:
    policy = AccessPolicy(AccessRules(safe_tools=("web_*",)))
    assert policy.decide(spec(access=ACCESS_SAFE), MEMBER).decision is Decision.ALLOW
    assert policy.decide(spec(name="web_fetch"), MEMBER).decision is Decision.ALLOW
    assert policy.decide(spec(), MEMBER) == AccessVerdict(Decision.DENY, REASON_NOT_SAFE)
    assert policy.visible(spec(), MEMBER) is False
    assert policy.visible(spec(name="web_fetch"), MEMBER) is True


def test_default_matcher_is_exact_or_trailing_star_prefix() -> None:
    policy = AccessPolicy(AccessRules(safe_tools=("eco_send", "mcp_*"), disabled_tools=("*",)))
    assert policy.decide(spec(name="eco_sendx"), MEMBER).reason == REASON_DISABLED
    everything = AccessPolicy(AccessRules(disabled_tools=("*",)))
    assert everything.decide(spec(name="anything"), ADMIN).reason == REASON_DISABLED


def test_tainted_context_turns_dangerous_tools_into_confirmation() -> None:
    policy = AccessPolicy()
    dangerous = spec(access=ACCESS_SAFE, risk=RISK_DANGER)
    assert policy.decide(dangerous, MEMBER, tainted=True) == AccessVerdict(Decision.CONFIRM, REASON_UNTRUSTED)
    assert policy.decide(dangerous, MEMBER).decision is Decision.ALLOW
    assert policy.decide(dangerous, ADMIN, tainted=True).decision is Decision.ALLOW
    assert policy.decide(spec(), MEMBER, tainted=True) == AccessVerdict(Decision.DENY, REASON_NOT_SAFE)


def test_sandbox_requirement_is_checked_against_level_and_availability() -> None:
    sandboxed = spec(access=ACCESS_SAFE, sandbox=SandboxRequirement(exec=True, fs_scope=FS_SCOPE_WORKSPACE))
    strict = AccessPolicy(AccessRules(security_level="strict"))
    assert strict.decide(sandboxed, MEMBER) == AccessVerdict(Decision.DENY, REASON_SANDBOX_DISABLED)
    assert strict.decide(sandboxed, ADMIN).decision is Decision.ALLOW

    unavailable = AccessPolicy(AccessRules(sandbox_available=False))
    assert unavailable.decide(sandboxed, MEMBER) == AccessVerdict(Decision.DENY, REASON_SANDBOX_UNAVAILABLE)
    available = AccessPolicy(AccessRules(sandbox_available=True))
    assert available.decide(sandboxed, MEMBER).decision is Decision.ALLOW
    plain = spec(access=ACCESS_SAFE)
    assert unavailable.decide(plain, MEMBER).decision is Decision.ALLOW


def test_injected_matcher_replaces_the_default() -> None:
    def matches(name: str, patterns: Sequence[str]) -> bool:
        return bool(patterns)

    policy = AccessPolicy(AccessRules(disabled_tools=("x",)), matches=matches)
    assert policy.decide(spec(name="web_search"), ADMIN) == AccessVerdict(Decision.DENY, REASON_DISABLED)
