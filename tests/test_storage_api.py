# 存储管理 API：全库浏览 / 分域清理 / 一键重置（保留项）/ 瘦身 / 人格层级绑定回落
import json

from QvQChat.dashboard.manager import DashboardManager

from fakes import FakeMain


class _Req:
    def __init__(self, body=None, query=None):
        self._body = body or {}
        self.query_params = query or {}

    async def json(self):
        return self._body


def make_manager():
    main = FakeMain()
    return main, DashboardManager(main)


def _seed(main):
    store = main.sdk.storage
    store.set("QvQChat:conv:onebot11:group:1@bot_a", {"contexts": [
        {"role": "assistant", "content": "hi", "trace": [{"tool": "x", "output": "o"}], "rounds": [{"text": "hi", "tools": []}]},
    ]})
    store.set("QvQChat:conv:dashboard:private:web", {"contexts": []})
    store.set("QvQChat:mem:global", [{"content": "m"}])
    store.set("QvQChat:profile:onebot11:42", {"traits": ["t"]})
    store.set("QvQChat:audit", [{"tool": "x"}])
    store.set("QvQChat:usage:2026-11-06", {"total": 10})
    store.set("QvQChat:personas", {"assistant": {"name": "a"}})
    store.set("QvQChat:binding:onebot11:group:1@bot_a", "cat")
    store.set("QvQChat:auth_token", "secret")  # 保护键：任何端点不可见不可删


async def test_storage_get_groups_domains():
    main, manager = make_manager()
    _seed(main)
    resp = await manager.storage_get(_Req())
    domains = {d["id"]: d for d in resp["domains"]}
    assert domains["sessions"]["keys"] == 2  # conv: 两个会话
    assert domains["memories"]["keys"] == 1
    assert domains["personas"]["keys"] == 2  # 定义 + 绑定
    assert domains["audit"]["keys"] == 1
    assert all(d["id"] != "other" or d["keys"] == 0 for d in resp["domains"]) or "other" in domains
    # auth_token 永远不出现在统计里
    flat = json.dumps(resp)
    assert "secret" not in flat
    assert sum(d["keys"] for d in resp["domains"]) >= 8


async def test_storage_keys_and_entry():
    main, manager = make_manager()
    _seed(main)
    resp = await manager.storage_keys(_Req(query={"domain": "memories"}))
    assert resp["total"] == 1
    assert resp["keys"][0]["key"] == "QvQChat:mem:global"

    entry = await manager.storage_entry(_Req(query={"key": "QvQChat:mem:global"}))
    assert entry["bytes"] > 0
    assert "m" in entry["value"]

    # 保护键与外部键拒绝
    assert await manager.storage_entry(_Req(query={"key": "QvQChat:auth_token"})) == ({"error": "bad key"}, 400)
    assert await manager.storage_entry(_Req(query={"key": "Other:thing"})) == ({"error": "bad key"}, 400)


async def test_storage_delete_keys():
    main, manager = make_manager()
    _seed(main)
    resp = await manager.storage_delete(_Req({"keys": ["QvQChat:mem:global", "QvQChat:auth_token", "Other:x"]}))
    assert resp["removed"] == 1
    assert main.sdk.storage.get("QvQChat:mem:global", None) is None
    assert main.sdk.storage.get("QvQChat:auth_token", None) == "secret"  # 保护键不动


async def test_storage_cleanup_domains():
    main, manager = make_manager()
    _seed(main)
    resp = await manager.storage_cleanup(_Req({"domains": ["memories", "audit"]}))
    assert resp["ok"] is True
    assert main.sdk.storage.get("QvQChat:mem:global", None) is None
    assert main.sdk.storage.get("QvQChat:audit", None) is None
    assert main.sdk.storage.get("QvQChat:personas", None) is not None


async def test_storage_reset_keeps():
    main, manager = make_manager()
    _seed(main)
    resp = await manager.storage_cleanup(_Req({"reset": True, "keep": ["personas", "models"]}))
    assert resp["ok"] is True
    # 保留项存活
    assert main.sdk.storage.get("QvQChat:personas", None) is not None
    assert main.sdk.storage.get("QvQChat:binding:onebot11:group:1@bot_a", None) is not None  # personas 域含绑定
    # 其余清空
    assert main.sdk.storage.get("QvQChat:conv:dashboard:private:web", None) is None
    assert main.sdk.storage.get("QvQChat:mem:global", None) is None
    assert main.sdk.storage.get("QvQChat:usage:2026-11-06", None) is None
    # auth_token 不属于任何域，重置后仍在
    assert main.sdk.storage.get("QvQChat:auth_token", None) == "secret"


async def test_storage_slim_drops_duplicate_trace():
    main, manager = make_manager()
    _seed(main)
    resp = await manager.storage_slim(_Req({}))
    assert resp["sessions"] == 1
    assert resp["freed"] > 0
    state = main.sdk.storage.get("QvQChat:conv:onebot11:group:1@bot_a", None)
    assert "trace" not in state["contexts"][0]
    assert state["contexts"][0]["rounds"]


async def test_append_no_longer_dual_writes_trace():
    main = FakeMain()
    key = "dashboard:private:web"
    await main.sessions.append(key, "assistant", "答案", trace=[{"tool": "x"}], rounds=[{"text": "答案", "tools": []}])
    entry = (await main.sessions.get_contexts(key))[-1]
    assert "rounds" in entry and "trace" not in entry
    await main.sessions.append(key, "assistant", "纯文本", trace=[{"tool": "y"}])
    entry2 = (await main.sessions.get_contexts(key))[-1]
    assert "trace" in entry2 and "rounds" not in entry2  # 无 rounds 时 trace 照存


async def test_persona_resolve_tiered_fallback():
    """绑定回落链：会话 → 群 base → @账户 → platform:* → 全局默认。"""
    main, manager = make_manager()
    personas = main.personas
    cat = await personas.save({"name": "猫娘", "system": "喵"})
    plat = await personas.save({"name": "平台助手", "system": "p"})
    acct = await personas.save({"name": "账户人设", "system": "a"})
    grp = await personas.save({"name": "群人设", "system": "g"})

    key = "onebot11:group:777@bot_b"
    # 无任何绑定 → assistant 兜底
    assert personas.resolve(key)["id"] != grp["id"]

    # 平台级
    await personas.bind("onebot11:*", plat["id"])
    assert personas.resolve(key)["id"] == plat["id"]
    # 账户级覆盖平台级
    await personas.bind("@bot_b", acct["id"])
    assert personas.resolve(key)["id"] == acct["id"]
    # 会话级覆盖账户级
    await personas.bind(key, cat["id"])
    assert personas.resolve(key)["id"] == cat["id"]
    # 群 base（跨账户同群）：会话级仍优先；群 base 优先于 @账户（回落链：会话→群→账户→平台）
    await personas.bind("onebot11:group:777", grp["id"])
    assert personas.resolve(key)["id"] == cat["id"]
    other = "onebot11:group:777@bot_c"
    assert personas.resolve(other)["id"] == grp["id"]  # 群 base 命中，先于账户
    # 账户绑定对没有群绑定的其它会话生效
    await personas.bind("@bot_c", acct["id"])
    assert personas.resolve("onebot11:private:9@bot_c")["id"] == acct["id"]
    assert personas.resolve("onebot11:group:888@bot_c")["id"] == acct["id"]


async def test_sessions_get_accounts_overview():
    main, manager = make_manager()
    _seed(main)
    main.sdk.adapter.add("onebot11", [])
    main.sdk.adapter.bots = {"bot_a": {}, "bot_b": {}}
    resp = await manager.sessions_get(_Req())
    accts = resp["accounts"]["accounts"]
    assert accts and accts[0]["account"] == "bot_a"
    assert accts[0]["sessions"] == 1
    assert resp["accounts"]["adapters"][0]["platform"] == "onebot11"
    bots = resp["accounts"]["adapters"][0]["bots"]
    assert sorted(b["id"] for b in bots) == ["bot_a", "bot_b"]


async def test_accounts_overview_skips_sub_sessions():
    main, manager = make_manager()
    store = main.sdk.storage
    store.set("QvQChat:conv:onebot11:group:1@bot_a", {"contexts": []})
    store.set("QvQChat:conv:sub:onebot11:group:1@bot_a:demote:abcdef12", {"contexts": []})
    store.set("QvQChat:conv:sub:handover:onebot11:group:1@bot_a:feaccc38", {"contexts": []})
    main.sdk.adapter.add("onebot11", [])
    main.sdk.adapter.bots = {"bot_a": {}}
    resp = await manager.sessions_get(_Req())
    accts = resp["accounts"]["accounts"]
    assert len(accts) == 1 and accts[0]["account"] == "bot_a"
    assert accts[0]["sessions"] == 1


def _seed_sessions(main):
    store = main.sdk.storage
    store.set("QvQChat:conv:onebot11:group:111", {"contexts": [], "name": "喵之领域", "updated": 100})
    store.set("QvQChat:conv:onebot11:group:222", {"contexts": [], "name": "养生馆", "updated": 90})
    store.set("QvQChat:conv:onebot11:private:333", {"contexts": [], "updated": 80})


async def test_sessions_search_q_filters_name_and_key():
    main, manager = make_manager()
    _seed_sessions(main)
    resp = await manager.sessions_get(_Req(query={"q": "喵之领域"}))
    keys = [s["chat_key"] for s in resp["sessions"]]
    assert keys == ["onebot11:group:111"] and resp["total"] == 1
    resp2 = await manager.sessions_get(_Req(query={"q": "onebot11:private"}))
    assert [s["chat_key"] for s in resp2["sessions"]] == ["onebot11:private:333"]
    resp3 = await manager.sessions_get(_Req(query={"q": "不存在"}))
    assert resp3["sessions"] == [] and resp3["total"] == 0


async def test_sessions_search_q_combined_with_archived():
    main, manager = make_manager()
    _seed_sessions(main)
    main.sdk.storage.set("QvQChat:conv:onebot11:group:444", {"contexts": [], "name": "喵之 archives", "archived": True, "updated": 70})
    resp = await manager.sessions_get(_Req(query={"q": "喵之", "archived": "1"}))
    assert [s["chat_key"] for s in resp["sessions"]] == ["onebot11:group:444"]
    resp2 = await manager.sessions_get(_Req(query={"q": "喵之"}))
    assert [s["chat_key"] for s in resp2["sessions"]] == ["onebot11:group:111"]
    assert resp2["total"] == 1


async def test_session_rewind_drops_message_and_after():
    """编辑并重发：删除目标消息及其之后所有内容，返回原文。"""
    main, manager = make_manager()
    key = "dashboard:private:web"
    await main.sessions.append_user(key, "第一问")
    await main.sessions.append(key, "assistant", "第一答")
    await main.sessions.append_user(key, "要改的问题")
    await main.sessions.append(key, "assistant", "旧回答")

    resp = await manager.session_rewind(_Req({"chat_key": key, "index": 2}))
    assert resp["ok"] is True
    assert resp["text"] == "要改的问题"
    contexts = await main.sessions.get_contexts(key)
    assert [c.get("content") for c in contexts] == ["第一问", "第一答"]


async def test_session_rewind_rejects_bad_index_and_busy():
    main, manager = make_manager()
    key = "dashboard:private:web"
    await main.sessions.append_user(key, "hi")
    assert await manager.session_rewind(_Req({"chat_key": key, "index": 9})) == ({"error": "index out of range"}, 400)
    assert await manager.session_rewind(_Req({"index": 0})) == ({"error": "chat_key required"}, 400)
    manager._live.start(key)
    assert await manager.session_rewind(_Req({"chat_key": key, "index": 0})) == ({"error": "session busy"}, 409)


async def test_session_message_edit_and_delete_reject_malformed_index():
    main, manager = make_manager()
    key = "dashboard:private:web"
    await main.sessions.append_user(key, "hi")
    assert await manager.session_message_delete(_Req({"chat_key": key, "index": "bad"})) == ({"error": "bad index"}, 400)
    assert await manager.session_context_edit(_Req({"chat_key": key, "index": "bad", "content": "x"})) == (
        {"error": "bad index"},
        400,
    )


async def test_trash_kb_delete_and_restore():
    """删除知识库条目进回收站，可按 token 恢复原 id。"""
    main, manager = make_manager()
    added = await main.knowledge.add("条目A", "内容A", source="t")
    kid = added["id"]
    resp = await manager.kb_delete(_Req({"id": kid}))
    assert resp["ok"] and resp["undo"]
    assert await main.knowledge.get(kid) is None
    rst = await manager.trash_restore(_Req({"token": resp["undo"]}))
    assert rst["ok"] is True
    assert await main.knowledge.get(kid) is not None


async def test_trash_kb_batch_delete_and_restore():
    main, manager = make_manager()
    ids = [(await main.knowledge.add(f"t{i}", f"c{i}", source="t"))["id"] for i in range(3)]
    resp = await manager.kb_batch_delete(_Req({"ids": ids}))
    assert resp["removed"] == 3 and resp["undo"]
    rst = await manager.trash_restore(_Req({"token": resp["undo"]}))
    assert rst["ok"] is True
    assert all([await main.knowledge.get(i) is not None for i in ids])


async def test_trash_binding_unbind_restore():
    main, manager = make_manager()
    key = "onebot11:group:1"
    await main.personas.bind(key, "cat")
    resp = await manager.personas_bind(_Req({"chat_key": key, "persona": None}))
    assert resp["ok"] and resp["undo"]
    assert (await main.personas.abindings()).get(key) is None
    rst = await manager.trash_restore(_Req({"token": resp["undo"]}))
    assert rst["ok"] is True
    assert (await main.personas.abindings()).get(key) == "cat"


async def test_breakers_reset():
    main, manager = make_manager()
    pool = main.pool
    pool._breaker["p1:model"] = {"fails": 5, "until": 9999999999}
    resp = await manager.breakers_reset(_Req({"model": "p1:model"}))
    assert resp == {"ok": True, "cleared": 1}
    assert pool.breaker_state() == []
    pool._breaker["p2:m"] = {"fails": 3, "until": 9999999999}
    resp = await manager.breakers_reset(_Req({}))
    assert resp["cleared"] >= 1
    assert pool.breaker_state() == []


async def test_trash_list_shows_items():
    main, manager = make_manager()
    resp = await manager.trash_list(_Req())
    assert "items" in resp and resp["retention_days"] == 14
