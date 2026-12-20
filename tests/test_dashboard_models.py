"""Dashboard 的模型池接口。"""
from __future__ import annotations

from QvQChat.dashboard.manager import DashboardManager

from fakes import FakeMain


class _Request:
    query_params: dict[str, str] = {}

    def __init__(self, body=None):
        self._body = body

    async def json(self):
        return self._body


async def make_manager() -> tuple[FakeMain, DashboardManager]:
    main = FakeMain()
    await main.pool.save_provider({
        "id": "p1", "name": "P1", "base_url": "https://a/v1", "api_key": "secret-key",
        "models": [{"id": "m", "enabled": True}, {"id": "off", "enabled": False}],
    })
    return main, DashboardManager(main)


async def test_models_get_never_returns_the_provider_key():
    main, manager = await make_manager()

    data = await manager.models_get(_Request())

    assert [model["id"] for model in data["models"]] == ["p1:m"]
    assert all("api_key" not in model for model in data["models"])
    assert data["providers"][0]["api_key_masked"] == "********-key"
    assert "api_key" not in data["providers"][0]
    assert data["providers"][0]["api_keys"][0]["api_key_masked"] == "********-key"
    assert "secret-key" not in str(data)

    saved = await manager.providers_save(_Request({"id": "p1", "api_keys": [
        {"id": "primary", "api_key": ""}, {"id": "extra", "api_key": "extra-secret"},
    ]}))
    assert saved["ok"] is True
    assert "secret-key" not in str(saved) and "extra-secret" not in str(saved)
    refreshed = await manager.models_get(_Request())
    assert len(refreshed["providers"][0]["api_keys"]) == 2
    assert "extra-secret" not in str(refreshed)


async def test_provider_toggle_keeps_the_stored_key():
    main, manager = await make_manager()

    resp = await manager.provider_toggle(_Request({"id": "p1", "enabled": False}))
    data = await manager.models_get(_Request())

    assert resp == {"ok": True, "id": "p1", "enabled": False}
    assert data["providers"][0]["enabled"] is False
    assert data["models"] == []
    assert main.pool.get_provider("p1")["api_key"] == "secret-key"


async def test_model_level_save_keeps_provider_fields():
    """只回写模型列表的请求：提供商的地址、密钥、名称与开关都保持原值。"""
    main, manager = await make_manager()
    await main.pool.save_provider({"id": "p1", "base_url": "https://a/v1", "enabled": False})

    resp = await manager.providers_save(_Request({
        "id": "p1",
        "models": [{"id": "m", "enabled": False}, {"id": "off", "enabled": True}, {"id": "new", "enabled": True}],
    }))

    assert resp["ok"] is True
    provider = main.pool.get_provider("p1")
    assert provider["base_url"] == "https://a/v1"
    assert provider["api_key"] == "secret-key"
    assert provider["name"] == "P1"
    assert provider["enabled"] is False
    assert [model["id"] for model in provider["models"]] == ["m", "off", "new"]
    assert provider["models"][1]["enabled"] is True


async def test_new_provider_still_requires_base_url():
    _, manager = await make_manager()

    resp = await manager.providers_save(_Request({"id": "p2", "name": "P2", "models": []}))

    assert resp[1] == 400


async def test_models_test_reports_transfer():
    from QvQChat.engine.base import ChatResponse

    main, manager = await make_manager()

    async def fake_chat(request, **kwargs):
        return ChatResponse(content="pong", model="p1:backup")

    main.pool.chat = fake_chat
    data = await manager.models_test(_Request({"id": "p1:m"}))
    assert data["ok"] is True
    assert data["requested"] == "p1:m"
    assert data["model"] == "p1:backup"
    assert data["transferred"] is True


async def test_models_test_concurrent_reports_model_distribution():
    import asyncio

    from QvQChat.engine.base import ChatResponse

    main, manager = await make_manager()
    active = 0
    peak = 0
    calls = 0

    async def fake_chat(request, **kwargs):
        nonlocal active, peak, calls
        active += 1
        peak = max(peak, active)
        calls += 1
        index = calls
        await asyncio.sleep(0.02)
        active -= 1
        actual = "p1:m" if index % 2 else "p1:backup"
        return ChatResponse(content="pong", model=actual)

    main.pool.chat = fake_chat
    data = await manager.models_test(_Request({"id": "p1:m", "concurrency": 3}))
    assert data["ok"] is True
    assert data["concurrency"] == 3
    assert data["succeeded"] == 3 and data["failed"] == 0
    assert peak == 3
    assert sum(data["models"].values()) == 3
    assert data["transferred"] >= 1
    assert data["avg_ms"] >= 0


async def test_models_test_concurrent_all_failed():
    main, manager = await make_manager()

    async def fake_chat(request, **kwargs):
        raise RuntimeError("upstream down")

    main.pool.chat = fake_chat
    data = await manager.models_test(_Request({"id": "p1:m", "concurrency": 2}))
    assert data["ok"] is False
    assert data["failed"] == 2
    assert data["models"] == {}
    assert "upstream down" in data["errors"][0]


async def test_models_probe_ramps_until_failure():
    import asyncio

    from QvQChat.engine.base import ChatResponse

    main, manager = await make_manager()

    class LimitedEngine:
        def __init__(self):
            self.active = 0
            self.peak = 0

        async def chat(self, base_url, api_key, request, **kwargs):
            self.active += 1
            self.peak = max(self.peak, self.active)
            try:
                await asyncio.sleep(0.02)
                if self.active > 2:
                    raise RuntimeError("concurrency limit")
                return ChatResponse(content="pong", model=request.model or "")
            finally:
                self.active -= 1

    engine = LimitedEngine()
    main.pool.engine = engine
    data = await manager.models_probe(_Request({"id": "m", "provider_id": "p1"}))
    assert data["ok"] is True
    assert data["max_concurrency"] == 2
    assert [item["concurrency"] for item in data["levels"]] == [1, 2, 4]
    assert engine.peak == 4


async def test_models_probe_unknown_provider():
    _, manager = await make_manager()
    resp = await manager.models_probe(_Request({"id": "m", "provider_id": "missing"}))
    assert resp[1] == 404
