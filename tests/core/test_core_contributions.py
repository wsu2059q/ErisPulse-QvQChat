from __future__ import annotations

import pytest

from QvQChat.core.contributions import (
    ACCESS_ADMIN,
    ACCESS_SAFE,
    RISK_DANGER,
    RISK_SAFE,
    Contributions,
    KnowledgeEntry,
    MediaProvider,
    PanelContribution,
    PersonaEntry,
    PromptPart,
    ProviderSpec,
    SandboxRequirement,
    SkillEntry,
    ToolHandler,
    ToolSpec,
)
from QvQChat.core.errors import ContributionError, ManifestError
from QvQChat.core.hooks import HookPoint, HookSpec
from QvQChat.core.permissions import Permission


async def echo(ctx, **kwargs):  # type: ignore[no-untyped-def]
    return kwargs


def test_tool_spec_in_process_and_remote_forms() -> None:
    local = ToolSpec.from_dict(
        {
            "name": "web_search",
            "description": "搜索",
            "parameters": {"type": "object"},
            "access": "safe",
            "permissions": ["network"],
            "dedupe_success": True,
            "timeout": 20,
            "origin": "builtin",
        },
    )
    assert local.handler is None and local.module == "" and local.service == ""
    assert local.access == ACCESS_SAFE
    assert local.permissions == frozenset({Permission.NETWORK})
    assert local.dedupe_success is True and local.timeout == 20.0 and local.origin == "builtin"

    remote = ToolSpec.from_dict(
        {"name": "send_sticker", "description": "发表情", "parameters": {}, "service": "send_sticker"},
        module="QvQMemes",
    )
    assert remote.module == "QvQMemes" and remote.service == "send_sticker"
    assert remote.access == ACCESS_ADMIN

    bound = ToolSpec(name="todo_list", description="", parameters={}, handler=echo)
    h: ToolHandler = bound.handler  # type: ignore[assignment]
    assert callable(h)


def test_tool_spec_to_dict_round_trip() -> None:
    remote = ToolSpec.from_dict(
        {
            "name": "x",
            "description": "d",
            "parameters": {"type": "object", "properties": {}},
            "service": "run",
            "permissions": ["ui", "schedule"],
            "meta": {"k": 1},
        },
        module="Mod",
    )
    assert "handler" not in remote.to_dict()
    assert ToolSpec.from_dict(remote.to_dict(), module="Mod") == remote


@pytest.mark.parametrize(
    "patch, message",
    [
        ({"name": "bad name"}, "invalid tool name"),
        ({"name": "x" * 65}, "invalid tool name"),
        ({"name": 1}, "tool name must be a string"),
        ({"parameters": []}, "parameters must be a JSON Schema object"),
        ({"access": "root"}, "access must be"),
        ({"timeout": 0}, "timeout must be a positive number"),
        ({"timeout": True}, "timeout must be a positive number"),
        ({"permissions": ["nope"]}, "unknown permission"),
        ({"meta": "x"}, "meta must be a mapping"),
        ({"handler": echo}, "unknown fields: handler"),
        ({"servce": "run"}, "unknown fields: servce"),
        ({"service": "run"}, "service requires module"),
    ],
)
def test_tool_spec_rejects_invalid_input(patch: dict, message: str) -> None:
    base = {"name": "tool_a", "description": "", "parameters": {}}
    with pytest.raises(ContributionError, match=message):
        ToolSpec.from_dict({**base, **patch})


def test_remote_tool_needs_service_and_tool_data_must_be_mapping() -> None:
    with pytest.raises(ContributionError, match="must be a non-empty string"):
        ToolSpec.from_dict({"name": "t", "description": "", "parameters": {}}, module="Mod")
    with pytest.raises(ContributionError, match="tool must be a mapping"):
        ToolSpec.from_dict("t")  # type: ignore[arg-type]


def test_hook_spec_remote_and_invalid() -> None:
    hook = HookSpec.from_dict({"point": "run.finalize", "service": "on_finalize", "priority": 5}, module="Mod")
    assert hook.point is HookPoint.FINALIZE
    assert hook.module == "Mod" and hook.service == "on_finalize" and hook.priority == 5

    with pytest.raises(ContributionError, match="unknown hook point"):
        HookSpec.from_dict({"point": "run.nope", "service": "x"}, module="Mod")
    with pytest.raises(ContributionError, match="priority must be an integer"):
        HookSpec.from_dict({"point": "run.gate", "service": "x", "priority": "1"}, module="Mod")
    with pytest.raises(ContributionError, match="timeout must be a positive number"):
        HookSpec.from_dict({"point": "run.gate", "service": "x", "timeout": -1}, module="Mod")
    with pytest.raises(ContributionError, match="unknown fields: handlr"):
        HookSpec.from_dict({"point": "run.gate", "handlr": echo})


DECLARATIVE = {
    "tools": [
        {"name": "send_sticker", "description": "发表情", "parameters": {"type": "object"}, "service": "send_sticker"},
    ],
    "hooks": [{"point": "run.finalize", "service": "on_finalize"}],
    "prompts": ["用户要表情时用本模块", {"text": "优先使用本模块", "priority": 9, "kind": "usage", "required": True}],
    "skills": [{"name": "check", "description": "检查", "body": "步骤"}],
    "knowledge": [{"title": "服务器", "content": "主服务器", "triggers": ["宕机"], "priority": 2, "cooldown_min": 3}],
    "memory": [{"content": "偏好 Markdown", "importance": 9, "category": "pref", "ts": 12.5}],
    "personas": [{"id": "admin", "name": "运维管家", "system": "你是管家", "opening": "你好"}],
    "panel": {
        "cards": [{"title": "状态", "text": "在线"}, {"text": "无标题被丢弃"}],
        "actions": [{"label": "打开", "kind": "url", "target": "https://x"}],
    },
    "media": [
        {"kind": "Sticker", "service": "send_sticker", "arg": "query"},
        {"kind": "voice", "service": "tts_synthesize", "mode": "produce", "path_keys": ["audio"]},
    ],
    "providers": [{"capability": "participation.decision", "service": "qvq_decision", "description": "判断是否插话"}],
}


def test_contributions_parse_full_declarative_payload() -> None:
    parsed = Contributions.from_dict(DECLARATIVE, module="QvQMemes")

    assert parsed.rejected == ()
    assert parsed.counts() == {
        "tools": 1,
        "hooks": 1,
        "prompts": 2,
        "skills": 1,
        "knowledge": 1,
        "memories": 1,
        "personas": 1,
        "panel": 1,
        "media": 2,
        "providers": 1,
    }
    assert not parsed.is_empty
    assert parsed.tools[0].module == "QvQMemes" and parsed.hooks[0].service == "on_finalize"
    assert parsed.prompts[0] == PromptPart(kind="eco_prompt", text="用户要表情时用本模块")
    assert parsed.prompts[1] == PromptPart(kind="usage", text="优先使用本模块", priority=9, required=True)
    assert parsed.skills == (SkillEntry(name="check", description="检查", body="步骤"),)
    assert parsed.knowledge == (
        KnowledgeEntry(
            title="服务器", content="主服务器", source="QvQMemes", triggers=("宕机",), priority=2, cooldown_min=3.0
        ),
    )
    assert parsed.memories[0].importance == 5 and parsed.memories[0].category == "pref"
    assert parsed.personas == (
        PersonaEntry(id="admin", data={"id": "admin", "name": "运维管家", "system": "你是管家", "opening": "你好"}),
    )
    assert parsed.panel == PanelContribution(
        cards=({"title": "状态", "text": "在线"},),
        actions=({"label": "打开", "kind": "url", "target": "https://x"},),
    )
    assert parsed.media == (
        MediaProvider(kind="sticker", service="send_sticker", arg="query"),
        MediaProvider(kind="voice", service="tts_synthesize", arg="text", mode="produce", path_keys=("audio",)),
    )
    assert parsed.providers == (
        ProviderSpec(
            capability="participation.decision", module="QvQMemes", service="qvq_decision", description="判断是否插话"
        ),
    )


def test_invalid_entries_are_rejected_individually() -> None:
    parsed = Contributions.from_dict(
        {
            "tools": [
                {"name": "bad name", "description": "", "parameters": {}},
                {"name": "ok", "description": "", "parameters": {}, "service": "ok"},
            ],
            "hooks": [{"point": "run.nope", "service": "x"}],
            "prompts": ["   ", {"text": ""}, {"text": "fine"}],
            "skills": ["not a mapping"],
            "knowledge": [{"title": "t", "content": "c", "cooldown_min": -1}],
            "memory": [{"content": "keep", "importance": 0}, {"content": 3}],
            "personas": [{"name": "no id"}],
            "media": [{"kind": "gif", "service": "s", "mode": "teleport"}],
            "panel": {"cards": [{"text": "no title"}]},
        },
        module="Mod",
    )

    assert [tool.name for tool in parsed.tools] == ["ok"]
    assert parsed.hooks == () and parsed.skills == () and parsed.personas == () and parsed.media == ()
    assert parsed.panel is None
    assert [part.text for part in parsed.prompts] == ["fine"]
    assert parsed.knowledge == ()
    assert parsed.memories == (type(parsed.memories[0])(content="keep", importance=1),)
    assert len(parsed.rejected) == 9
    assert "tools[0]: invalid tool name: 'bad name'" in parsed.rejected
    assert "hooks[0]: unknown hook point: 'run.nope'" in parsed.rejected
    assert any(item.startswith("panel: ") for item in parsed.rejected)


def test_structural_errors_raise() -> None:
    assert Contributions.from_dict(None).is_empty
    assert Contributions().counts() == {}
    with pytest.raises(ContributionError, match="must be a mapping"):
        Contributions.from_dict(["tools"])  # type: ignore[arg-type]
    with pytest.raises(ContributionError, match="must be a list"):
        Contributions.from_dict({"tools": {"name": "x"}})
    with pytest.raises(ContributionError, match="unknown fields: toolz"):
        Contributions.from_dict({"toolz": []})


def test_merge_keeps_order_and_first_panel() -> None:
    first = Contributions(
        tools=(ToolSpec(name="a", description="", parameters={}),), skills=(SkillEntry("s1", "", "b"),)
    )
    second_panel = PanelContribution(cards=({"title": "second"},))
    second = Contributions(
        tools=(ToolSpec(name="b", description="", parameters={}),), panel=second_panel, rejected=("x",)
    )
    first_panel = PanelContribution(cards=({"title": "first"},))

    merged = Contributions.merge(first, Contributions(panel=first_panel), second)

    assert [tool.name for tool in merged.tools] == ["a", "b"]
    assert merged.skills == first.skills
    assert merged.panel is first_panel
    assert merged.rejected == ("x",)
    assert Contributions.merge().is_empty


def test_permission_errors_surface_as_contribution_errors() -> None:
    with pytest.raises(ManifestError, match="unknown permission"):
        Permission.parse("nope")
    with pytest.raises(ContributionError, match="tool t: unknown permission"):
        ToolSpec.from_dict({"name": "t", "description": "", "parameters": {}, "permissions": ["nope"]})


def test_tool_spec_risk_sandbox_untrusted_round_trip() -> None:
    parsed = ToolSpec.from_dict(
        {
            "name": "run_py",
            "description": "d",
            "parameters": {"type": "object"},
            "risk": RISK_DANGER,
            "untrusted": True,
            "sandbox": {"exec": True, "network": False, "fs_scope": "workspace"},
        }
    )
    assert parsed.risk == RISK_DANGER and parsed.untrusted is True
    assert parsed.sandbox == SandboxRequirement(exec=True, network=False, fs_scope="workspace")
    exported = parsed.to_dict()
    assert exported["risk"] == RISK_DANGER and exported["untrusted"] is True
    assert exported["sandbox"] == {"exec": True, "network": False, "fs_scope": "workspace"}
    assert ToolSpec.from_dict(exported) == parsed


def test_tool_spec_defaults_omit_sandbox_and_use_safe_risk() -> None:
    plain = ToolSpec.from_dict({"name": "t", "description": "", "parameters": {}})
    assert plain.risk == RISK_SAFE and plain.sandbox is None and plain.untrusted is False
    exported = plain.to_dict()
    assert "sandbox" not in exported and exported["risk"] == RISK_SAFE
    assert ToolSpec.from_dict(exported) == plain


def test_tool_spec_rejects_invalid_risk_sandbox_and_scope() -> None:
    base = {"name": "t", "description": "", "parameters": {}}
    with pytest.raises(ContributionError, match="risk must be"):
        ToolSpec.from_dict({**base, "risk": "hot"})
    with pytest.raises(ContributionError, match="sandbox must be a mapping"):
        ToolSpec.from_dict({**base, "sandbox": ["exec"]})
    with pytest.raises(ContributionError, match="unknown fields: execs"):
        ToolSpec.from_dict({**base, "sandbox": {"execs": True}})
    with pytest.raises(ContributionError, match="fs_scope must be"):
        ToolSpec.from_dict({**base, "sandbox": {"fs_scope": "everywhere"}})
