"""流程外部拓展：qvq_flows / qvq_roles 采集、只读合并与 run_flow RPC。"""

import pytest

from fakes import make_console_host
from QvQChat.core.errors import FlowError
from QvQChat.engine.base import ChatResponse
from QvQChat.runtime.services import ServiceMixin


class ScriptedPool:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    async def chat(self, request, **kwargs):
        self.requests.append(request)
        return self.replies.pop(0)


def attach(main, replies=()):
    main.pool = ScriptedPool(list(replies))
    return main


def register_weather(main):
    main.sdk.module._catalog = {
        "Weather": [
            {"name": "get_weather", "signature": "(city: str)", "description": "天气"},
            {"name": "qvq_roles", "signature": "() -> list"},
            {"name": "qvq_flows", "signature": "() -> list"},
        ]
    }
    main.sdk.module.handlers[("Weather", "get_weather")] = {"temp": 22}
    main.sdk.module.handlers[("Weather", "qvq_roles")] = [
        {
            "id": "weather-writer",
            "name": "天气作者",
            "system": "You write weather briefs.",
            "tools": ["eco_Weather_get_weather"],
            "access": "safe",
        }
    ]
    main.sdk.module.handlers[("Weather", "qvq_flows")] = [
        {
            "id": "weather-brief",
            "name": "天气简报",
            "description": "查询并撰写简报",
            "nodes": [
                {
                    "id": "fetch",
                    "kind": "tool",
                    "name": "eco_Weather_get_weather",
                    "args": {"city": "{{input.city}}"},
                },
                {
                    "id": "write",
                    "kind": "assign",
                    "role": "weather-writer",
                    "prompt": "根据 {{steps.fetch.text}} 写简报",
                },
            ],
        }
    ]


async def test_ecosystem_collects_external_flows_and_roles():
    main = make_console_host()
    register_weather(main)
    await main.eco.refresh()

    flows = {spec.id: spec for spec in await main.flows.flows()}
    roles = {spec.id: spec for spec in await main.flows.roles()}
    assert flows["weather-brief"].name == "天气简报"
    assert roles["weather-writer"].tools == ("eco_Weather_get_weather",)
    assert main.registry.get("eco_Weather_get_weather") is not None
    # 约定服务本身不发布为 eco 工具
    assert main.registry.get("eco_Weather_qvq_flows") is None
    assert main.registry.get("eco_Weather_qvq_roles") is None

    # 模块卸载 / 声明变更 → 外部定义回收
    main.sdk.module._catalog = {}
    await main.eco.refresh()
    assert await main.flows.get_flow("weather-brief") is None
    assert await main.flows.get_role("weather-writer") is None


async def test_external_flow_runs_with_eco_tool_and_role():
    main = attach(make_console_host(), [ChatResponse(content="杭州 22°C，晴朗", model="mock")])
    register_weather(main)
    await main.eco.refresh()

    result = await main.flows.run("weather-brief", inputs={"city": "杭州"})

    assert result.flow_id == "weather-brief"
    assert result.steps["fetch"]["ok"] is True and "22" in result.steps["fetch"]["text"]
    assert result.steps["write"]["kind"] == "assign"
    assert result.text == "杭州 22°C，晴朗"
    assert ("Weather", "get_weather", (), {"city": "杭州"}) in main.sdk.module.calls
    assert "You write weather briefs." in main.pool.requests[0].messages[0]["content"]


async def test_user_definition_wins_and_external_is_read_only():
    main = make_console_host()
    flows = main.flows
    await flows.save_flow(
        {"id": "shared", "name": "用户版", "nodes": [{"id": "a", "kind": "human", "prompt": "user"}]}
    )
    await flows.save_role({"id": "shared-role", "name": "用户角色"})
    await flows.replace_external(
        flows={
            "Mod": [
                {"id": "shared", "name": "模块版", "nodes": [{"id": "b", "kind": "human", "prompt": "ext"}]},
                {"id": "bogus", "nodes": [{"id": "x", "kind": "magic"}]},
                {
                    "id": "external-only",
                    "nodes": [{"id": "c", "kind": "human", "prompt": "ext"}],
                },
            ]
        },
        roles={
            "Mod": [
                {"id": "shared-role", "name": "模块角色"},
                {"id": "ext-role", "name": "外部角色"},
            ]
        },
    )

    flows_map = {spec.id: spec for spec in await flows.flows()}
    roles_map = {spec.id: spec for spec in await flows.roles()}
    assert flows_map["shared"].name == "用户版"
    assert flows_map["external-only"].name == ""
    assert "bogus" not in flows_map
    assert roles_map["shared-role"].name == "用户角色"
    assert roles_map["ext-role"].name == "外部角色"
    assert await flows.delete_flow("external-only") is False
    assert await flows.get_flow("external-only") is not None

    await flows.replace_external({}, {})
    assert await flows.get_flow("external-only") is None
    assert await flows.get_role("ext-role") is None


async def test_run_flow_rpc_service():
    main = attach(make_console_host(), [ChatResponse(content="rpc done", model="mock")])
    await main.flows.save_flow(
        {"id": "rpc-flow", "nodes": [{"id": "a", "kind": "agent", "prompt": "hi"}]}
    )

    result = await ServiceMixin.run_flow(main, "rpc-flow", {"x": 1}, chat_key="test:private:1", user_id="1")

    assert result["flow_id"] == "rpc-flow"
    assert result["text"] == "rpc done"
    assert result["steps"]["a"]["ok"] is True
    assert "run_id" in result
    with pytest.raises(FlowError):
        await ServiceMixin.run_flow(main, "missing")


def test_run_flow_is_declared_rpc_service():
    from QvQChat.Main import Main

    meta = Main.get_meta()
    services = meta["services"] if isinstance(meta, dict) else meta.services
    names = [item["name"] if isinstance(item, dict) else item.name for item in services]
    assert "run_flow" in names
