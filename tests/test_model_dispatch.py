from types import SimpleNamespace

from QvQChat.engine.base import ChatRequest, ChatResponse, EngineError, TaskSpec
from QvQChat.engine.pool import ModelPool

from fakes import FakeSDK, make_config


async def make_pool(**cfg):
    pool = ModelPool(FakeSDK(), make_config(**cfg))
    await pool.save_provider(
        {
            "id": "p1",
            "name": "P1",
            "base_url": "https://x/v1",
            "api_key": "k",
            "models": [
                {"id": "plain", "enabled": True, "tool_call": False, "context_length": 8192,
                 "cost": {"input": 10.0, "output": 20.0}},
                {"id": "smart", "enabled": True, "tool_call": True, "vision": True,
                 "context_length": 32768, "cost": {"input": 5.0, "output": 5.0}},
                {"id": "cheap", "enabled": True, "tool_call": True,
                 "cost": {"input": 0.5, "output": 0.5}},
            ],
        }
    )
    return pool


# ===== list_models 透出 context_length / cost，model_costs 不再恒空 =====


async def test_list_models_exposes_context_length_and_cost():
    pool = await make_pool()
    models = {m["id"]: m for m in pool.list_models()}
    assert models["p1:plain"]["context_length"] == 8192
    assert models["p1:smart"]["context_length"] == 32768
    assert models["p1:cheap"]["context_length"] is None
    assert models["p1:plain"]["cost"] == {"input": 10.0, "output": 20.0}
    costs = pool.model_costs()
    assert costs["p1:smart"] == {"input": 5.0, "output": 5.0}
    assert costs["p1:cheap"] == {"input": 0.5, "output": 0.5}
    assert set(costs) == {"p1:plain", "p1:smart", "p1:cheap"}


# ===== resolve_model 显式 model 优先于 needs 过滤 =====


async def test_resolve_model_explicit_beats_needs():
    pool = await make_pool()
# 显式指定 plain（无 tool_call）但 needs 含 tool_call：显式优先，不被静默换掉
    model = pool.resolve_model("p1:plain", needs=["tool_call"])
    assert model["id"] == "p1:plain"
# 不显式时按 needs 过滤
    assert pool.resolve_model(None, needs=["tool_call"])["id"] == "p1:smart"
# 裸 model 名也可匹配
    assert pool.resolve_model("plain")["id"] == "p1:plain"


# ===== has_model 无副作用查询 =====


async def test_has_model_query():
    pool = await make_pool()
    assert pool.has_model(["tool_call"]) is True
    assert pool.has_model(["vision"]) is True
    assert pool.has_model(["tool_call", "vision"]) is True
    assert pool.has_model(["video"]) is False
    assert pool.has_model() is True# 无 needs → 池非空
    empty = ModelPool(FakeSDK(), make_config())
    assert empty.has_model(["tool_call"]) is False
    assert empty.has_model() is False


async def test_capability_status_unknown_vs_no():
    pool = await make_pool()
    assert pool.capability_status("tool_call") == "yes"
# 全池明确不具备 → no
    pool_no = ModelPool(FakeSDK(), make_config())
    await pool_no.save_provider(
        {"id": "n", "name": "N", "base_url": "https://n/v1", "api_key": "k",
         "models": [{"id": "a", "enabled": True, "video": False}, {"id": "b", "enabled": True, "video": False}]}
    )
    assert pool_no.capability_status("video") == "no"
# 能力未知的池（无元数据）→ unknown，不误伤
    pool2 = ModelPool(FakeSDK(), make_config())
    await pool2.save_provider(
        {"id": "q", "name": "Q", "base_url": "https://y/v1", "api_key": "k",
         "models": [{"id": "m"}]}
    )
    assert pool2.capability_status("tool_call") == "unknown"


# ===== resolve_task_model 与 dispatch =====


async def test_resolve_task_model_priority_chain():
    pool = await make_pool()
# 1) 池序（默认第一个）
    assert pool.resolve_task_model(TaskSpec(kind="chat"))["id"] == "p1:plain"
# 2) needs 过滤
    assert pool.resolve_task_model(TaskSpec(kind="chat", needs=["tool_call"]))["id"] == "p1:smart"
# 3) prefer=cheap 按 cost(input+output) 升序：cheap(1.0) < smart(10) < plain(30)
    assert pool.resolve_task_model(TaskSpec(kind="compact", prefer="cheap"))["id"] == "p1:cheap"
# 4) cfg.task_models[kind] 覆盖池序/needs/prefer
    pool2 = await make_pool(task_models={"compact": "p1:plain"})
    assert pool2.resolve_task_model(TaskSpec(kind="compact", prefer="cheap"))["id"] == "p1:plain"
# 5) 显式 model 最高优先（盖过 task_models 与 needs）
    assert pool2.resolve_task_model(
        TaskSpec(kind="compact", model="p1:smart", needs=["vision"])
    )["id"] == "p1:smart"
# 6) 无 cost 数据的模型排在有价模型之后（池序兜底）
    pool3 = await make_pool()
    await pool3.save_provider(
        {"id": "p2", "name": "P2", "base_url": "https://z/v1", "api_key": "k",
         "models": [{"id": "free", "enabled": True}]}
    )
    assert pool3.resolve_task_model(TaskSpec(kind="compact", prefer="cheap"))["id"] == "p1:cheap"


async def test_dispatch_routes_to_resolved_model():
    pool = await make_pool()
    requested = []

    async def fake_chat(base_url, api_key, scoped, on_delta=None, on_reset=None, on_reasoning=None):
        requested.append(scoped.model)
        return ChatResponse(content="ok", model=scoped.model)

    pool.engine = SimpleNamespace(chat=fake_chat)
    resp = await pool.dispatch(
        TaskSpec(kind="compact", prefer="cheap"),
        ChatRequest(messages=[{"role": "user", "content": "hi"}], max_tokens=32),
    )
    assert requested == ["cheap"]
    assert resp.model == "p1:cheap"

    resp = await pool.dispatch(
        TaskSpec(kind="chat", needs=["tool_call"]),
        ChatRequest(messages=[{"role": "user", "content": "hi"}]),
    )
    assert requested[-1] == "smart"
    assert resp.model == "p1:smart"


async def test_dispatch_needs_empty_pool_fallback():
    pool = await make_pool()
# needs 全池无人满足：警告后回退全池（池序第一个），不抛错
    assert pool.resolve_task_model(TaskSpec(kind="chat", needs=["video"]))["id"] == "p1:plain"
    empty = ModelPool(FakeSDK(), make_config())
    try:
        empty.resolve_task_model(TaskSpec(kind="chat"))
        raise AssertionError("should raise")
    except EngineError:
        pass


# ===== 编排页全局链序：跨 provider 拖动顺序要能持久化并驱动故障转移 =====


async def _two_provider_pool():
    sdk = FakeSDK()
    pool = ModelPool(sdk, make_config())
    await pool.save_provider({
        "id": "p1", "name": "P1", "base_url": "https://a/v1", "api_key": "k1",
        "models": [{"id": "a", "enabled": True}, {"id": "off", "enabled": False}],
    })
    await pool.save_provider({
        "id": "p2", "name": "P2", "base_url": "https://b/v1", "api_key": "k2",
        "models": [{"id": "c", "enabled": True}, {"id": "d", "enabled": True}],
    })
    return sdk, pool


async def test_model_chain_persists_cross_provider_order():
    sdk, pool = await _two_provider_pool()
    assert [(e["provider"], e["model"]) for e in pool.model_chain()] == [
        ("p1", "a"), ("p1", "off"), ("p2", "c"), ("p2", "d"),
    ]

    await pool.save_chain([
        {"provider": "p2", "model": "d"},
        {"provider": "p1", "model": "off"},
        {"provider": "p2", "model": "c"},
        {"provider": "p1", "model": "a"},
    ])
# “刷新页面”= 用同一份 storage 重建 pool，顺序保持不变
    reloaded = ModelPool(sdk, make_config())
    assert [(e["provider"], e["model"]) for e in reloaded.model_chain()] == [
        ("p2", "d"), ("p1", "off"), ("p2", "c"), ("p1", "a"),
    ]
# 停用模型保留在链里便于编排，但不参与实际故障转移
    assert [m["id"] for m in reloaded.list_models()] == ["p2:d", "p2:c", "p1:a"]


async def test_save_chain_ignores_unknown_and_appends_missing():
    sdk, pool = await _two_provider_pool()
    await pool.save_chain([
        {"provider": "ghost", "model": "x"},
        {"provider": "p2", "model": "c"},
        "not-a-chain-entry",
    ])
    assert [(e["provider"], e["model"]) for e in ModelPool(sdk, make_config()).model_chain()] == [
        ("p2", "c"), ("p1", "a"), ("p1", "off"), ("p2", "d"),
    ]


async def test_failover_follows_saved_chain():
    _, pool = await _two_provider_pool()
    await pool.save_chain([
        {"provider": "p2", "model": "d"},
        {"provider": "p1", "model": "a"},
        {"provider": "p2", "model": "c"},
    ])
    tried = []

    async def fake_chat(base_url, api_key, scoped, on_delta=None, on_reset=None, on_reasoning=None):
        tried.append(scoped.model)
        if len(tried) == 1:
            raise EngineError("boom")
        return ChatResponse(content="ok", model=scoped.model)

    pool.engine = SimpleNamespace(chat=fake_chat)
    resp = await pool.chat(ChatRequest(messages=[{"role": "user", "content": "hi"}]))
    assert tried == ["d", "a"]
    assert resp.model == "p1:a"


async def test_failover_keeps_unknown_capability_models_as_backups():
    pool = ModelPool(FakeSDK(), make_config())
    await pool.save_provider({
        "id": "p1", "name": "P1", "base_url": "https://a/v1", "api_key": "k",
        "models": [{"id": "cap", "enabled": True, "tool_call": True}],
    })
    await pool.save_provider({
        "id": "p2", "name": "P2", "base_url": "https://b/v1", "api_key": "k",
        "models": [
            {"id": "unknown", "enabled": True},
            {"id": "no", "enabled": True, "tool_call": False},
        ],
    })
    tried = []

    async def fake_chat(base_url, api_key, scoped, on_delta=None, on_reset=None, on_reasoning=None):
        tried.append(scoped.model)
        if scoped.model == "cap":
            raise EngineError("429 quota")
        return ChatResponse(content="ok", model=scoped.model)

    pool.engine = SimpleNamespace(chat=fake_chat)
    resp = await pool.chat(ChatRequest(messages=[{"role": "user", "content": "hi"}], needs=["tool_call"]))
# 能力未知的模型排在明确支持的模型之后作为后备；明确不支持的完全不参与
    assert tried == ["cap", "unknown"]
    assert resp.model == "p2:unknown"


# ===== 视觉任务回退链 =====


async def test_vision_task_name_fallback_when_capability_unknown():
    """无模型声明 vision 时按模型名启发式挑（glm-4v / gpt-4o 等），而不是随便选文本模型。"""
    pool = ModelPool(FakeSDK(), make_config())
    await pool.save_provider({
        "id": "p1", "name": "P1", "base_url": "https://x/v1", "api_key": "k",
        "models": [
            {"id": "text-only", "enabled": True},
            {"id": "glm-4v-flash", "enabled": True},
        ],
    })
    model = pool.resolve_task_model(TaskSpec(kind="vision", needs=["vision"]))
    assert model["id"] == "p1:glm-4v-flash"


async def test_vision_task_explicit_mark_wins():
    pool = await make_pool()
    model = pool.resolve_task_model(TaskSpec(kind="vision", needs=["vision"]))
    assert model["id"] == "p1:smart"


async def test_vision_task_no_candidate_raises():
    pool = ModelPool(FakeSDK(), make_config())
    await pool.save_provider({
        "id": "p1", "name": "P1", "base_url": "https://x/v1", "api_key": "k",
        "models": [{"id": "text-only", "enabled": True}],
    })
    try:
        pool.resolve_task_model(TaskSpec(kind="vision", needs=["vision"]))
    except EngineError as e:
        assert "task_models.vision" in str(e) or "视觉" in str(e)
    else:
        raise AssertionError("expected EngineError")


# ===== 负载分流门槛：从未成功过的 provider 不抢占链首 =====

async def test_steering_never_routes_to_unverified_provider():
    """并发高时链按"最闲优先"重排，但新加的 provider active=0 永远最闲——
    不设门槛就把请求导到从未验证的模型上（全局间歇性空回复事故）。"""
    pool = await make_pool()
# p1 主模型已验证成功；模拟另一个 provider 刚被配置进来（active=0、从未成功）
    pool._ever_ok.add("p1:smart")
    pool._provider_active["p1"] = 5   # 主 provider 满载，触发 steering
    pool._provider_active["p2"] = 0
# 造一个未验证 provider 的模型条目参与链
    await pool.save_provider({
        "id": "p2", "name": "P2", "base_url": "https://p2/v1", "api_key": "k",
        "models": [{"id": "unverified", "enabled": True, "tool_call": True}],
    })
    chain = [dict(m) for m in pool.list_models()]
# 与 chat() 相同的 steering 排序：breaker > 已验证 > active
    chain.sort(key=lambda m: (
        1 if pool._is_open(m["id"]) else 0,
        0 if str(m["id"]) in pool._ever_ok else 1,
        pool._provider_active.get(m["provider"], 0),
    ))
    assert chain[0]["provider"] == "p1", "未验证 provider 不得抢占链首（哪怕它最闲）"


async def test_steering_allows_verified_provider():
    """已成功服务过的 provider 仍可被 steering 提前（本来的分流能力不受影响）。"""
    pool = await make_pool()
    await pool.save_provider({
        "id": "p2", "name": "P2", "base_url": "https://p2/v1", "api_key": "k",
        "models": [{"id": "backup", "enabled": True, "tool_call": True}],
    })
    pool._ever_ok.add("p2:backup")     # p2 验证过
    pool._provider_active["p1"] = 5    # 主满载
    pool._provider_active["p2"] = 0    # p2 闲
    chain = [dict(m) for m in pool.list_models()]
    chain.sort(key=lambda m: (
        1 if pool._is_open(m["id"]) else 0,
        0 if str(m["id"]) in pool._ever_ok else 1,
        pool._provider_active.get(m["provider"], 0),
    ))
    assert chain[0]["provider"] == "p2"


async def test_empty_response_soft_fails_to_next_model():
    """HTTP 200 但无正文且无工具调用 = 软失败：记 fail 继续链下一模型，
    而不是把空响应当成功交回上层。"""
    from QvQChat.engine.base import EngineError

    pool = await make_pool()
    calls = []

    class FlakyEngine:
        async def chat(self, base_url, api_key, request, on_delta=None, on_reset=None, on_reasoning=None):
            calls.append(request.model)
            if request.model == "plain":
                return ChatResponse(content="", usage={"total_tokens": 1})  # 200 空正文
            return ChatResponse(content="来自第二个模型", usage={"total_tokens": 2})

    pool.engine = FlakyEngine()
    resp = await pool.chat(ChatRequest(messages=[{"role": "user", "content": "hi"}], model="p1:plain"))
    assert resp.content == "来自第二个模型"
    assert calls == ["plain", "smart"]  # 空响应后落到链上下一个


async def test_model_max_concurrency_sets_steering_threshold():
    """探测得到的 max_concurrency 作为该模型主链的转移阈值。"""
    pool = await make_pool()
    await pool.save_provider({
        "id": "p2", "name": "P2", "base_url": "https://p2/v1", "api_key": "k2",
        "models": [{"id": "backup", "enabled": True, "tool_call": True}],
    })
    provider = next(p for p in pool.list_providers() if p["id"] == "p1")
    for model in provider["models"]:
        if model["id"] == "plain":
            model["max_concurrency"] = 1
    await pool.save_provider(provider)
    assert {m["id"]: m for m in pool.list_models()}["p1:plain"]["max_concurrency"] == 1

    pool._ever_ok.update({"p1:plain", "p2:backup"})
    pool._provider_active["p1"] = 1
    calls = []

    class RecordingEngine:
        async def chat(self, base_url, api_key, request, **kwargs):
            calls.append(base_url)
            return ChatResponse(content="ok", model=request.model or "")

    pool.engine = RecordingEngine()
    response = await pool.chat(ChatRequest(messages=[{"role": "user", "content": "hi"}], model="p1:plain"))
    assert response.model == "p2:backup"
    assert calls == ["https://p2/v1"]


async def test_provider_keys_preserve_masked_updates_and_reject_unknown_empty_key():
    pool = await make_pool()
    await pool.save_provider({"id": "p1", "api_keys": [
        {"id": "primary", "api_key": "", "enabled": False},
        {"id": "other", "api_key": "second-secret", "label": "Second"},
    ]})
    await pool.save_provider({"id": "p1", "api_keys": [
        {"id": "other", "api_key": "", "label": "Renamed"},
    ]})
    keys = pool.get_provider("p1")["api_keys"]
    assert keys == [{"id": "other", "api_key": "second-secret", "label": "Renamed", "enabled": True}]
    assert pool.get_provider("p1")["api_key"] == "second-secret"
    import pytest
    with pytest.raises(EngineError):
        await pool.save_provider({"id": "p1", "api_keys": [{"id": "unknown", "api_key": ""}]})
    assert pool.get_provider("p1")["api_keys"] == keys


async def test_provider_keys_rotate_and_cool_down_without_breaking_the_model():
    pool = await make_pool(model_failover=False)
    await pool.save_provider({"id": "p1", "api_keys": [
        {"id": "first", "api_key": "invalid-key"},
        {"id": "second", "api_key": "valid-key"},
    ]})
    calls = []
    class Unauthorized(Exception):
        status_code = 401
    async def chat(base_url, api_key, request, **kwargs):
        calls.append(api_key)
        if api_key == "invalid-key":
            raise EngineError("invalid credential") from Unauthorized()
        return ChatResponse(content="ok")
    pool.engine = SimpleNamespace(chat=chat)
    await pool.chat(ChatRequest(messages=[], model="p1:plain"))
    await pool.chat(ChatRequest(messages=[], model="p1:plain"))
    assert calls == ["invalid-key", "valid-key", "valid-key"]
    assert "p1:plain" not in pool._breaker
    public = pool.public_provider(pool.get_provider("p1"))
    assert public["api_keys"][0]["status"] == "invalid"
    assert "invalid-key" not in str(public) and "valid-key" not in str(public)


async def test_provider_key_round_robin_and_all_disabled():
    import pytest
    pool = await make_pool(model_failover=False)
    await pool.save_provider({"id": "p1", "api_keys": [
        {"id": "a", "api_key": "key-a"}, {"id": "b", "api_key": "key-b"},
    ]})
    calls = []
    async def chat(base_url, api_key, request, **kwargs):
        calls.append(api_key)
        return ChatResponse(content="ok")
    pool.engine = SimpleNamespace(chat=chat)
    for _ in range(4):
        await pool.chat(ChatRequest(messages=[]))
    assert calls == ["key-a", "key-b", "key-a", "key-b"]
    await pool.save_provider({"id": "p1", "api_keys": [
        {"id": "a", "enabled": False}, {"id": "b", "enabled": False},
    ]})
    with pytest.raises(EngineError):
        await pool.chat(ChatRequest(messages=[]))
    assert len(calls) == 4


async def test_provider_key_cooldown_honors_retry_after_and_skips_other_models():
    pool = await make_pool()
    await pool.save_provider({"id": "p1", "api_keys": [
        {"id": "limited", "api_key": "limited-secret"},
        {"id": "ready", "api_key": "ready-secret"},
    ]})
    class Limited(Exception):
        status_code = 429
        response = SimpleNamespace(headers={"retry-after": "1200"})
    calls = []
    async def chat(base_url, api_key, request, **kwargs):
        calls.append((api_key, request.model))
        if api_key == "limited-secret":
            raise EngineError("limited") from Limited()
        return ChatResponse(content="ok")
    pool.engine = SimpleNamespace(chat=chat)
    await pool.chat(ChatRequest(messages=[], model="p1:plain"))
    await pool.chat(ChatRequest(messages=[], model="p1:smart"))
    assert calls == [("limited-secret", "plain"), ("ready-secret", "plain"), ("ready-secret", "smart")]
    state = pool.public_provider(pool.get_provider("p1"))["api_keys"][0]
    assert state["status"] == "cooling" and state["cooldown_left"] >= 1199
    assert pool._breaker == {}
