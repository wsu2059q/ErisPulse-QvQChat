"""上下文共享按身份、来源与群聊授权过滤。"""

from fakes import FakeMain
from QvQChat.conversation.policy import ContextPolicy, set_policy


async def test_private_user_memory_is_not_injected_into_group_by_default():
    main = FakeMain()
    await main.memory.remember("usermem:p:1", "PRIVATE_ADDRESS home address", source_chat_key="p:private:1")
    prepared = await main.sessions.prepare("p:group:9", "home address", profile_user="p:1", user_mem_key="usermem:p:1", sender_id="1", persist=False)
    assert "PRIVATE_ADDRESS" not in prepared["system"]
    await set_policy(main.sdk, "p:group:9", context_share_private_in_groups=True)
    prepared = await main.sessions.prepare("p:group:9", "home address", profile_user="p:1", user_mem_key="usermem:p:1", sender_id="1", persist=False)
    assert "PRIVATE_ADDRESS" in prepared["system"]


async def test_personal_recent_context_uses_only_verified_platform_records():
    main = FakeMain()
    await main.sessions.append_user("a:group:1", "OTHER_PLATFORM", sender_id="1")
    await main.sessions.append_user("p:group:2", "OWN_GROUP_CONTEXT", sender_id="1")
    prepared = await main.sessions.prepare("p:private:1", "continue", sender_id="1", persist=False)
    assert "OWN_GROUP_CONTEXT" in prepared["system"]
    assert "OTHER_PLATFORM" not in prepared["system"]
    assert not prepared["seeded"]
    assert await main.sessions.get_contexts("p:private:1") == []


async def test_linked_private_sources_require_ownership_and_group_permission():
    main = FakeMain()
    await main.sessions.append("p:private:1", "user", "OWN_PRIVATE")
    await main.sessions.append("p:private:2", "user", "OTHER_PRIVATE")
    target = "p:group:9"
    await set_policy(main.sdk, target, context_mode="linked", context_sources=["p:private:1", "p:private:2"])
    prepared = await main.sessions.prepare(target, "continue", sender_id="1", persist=False)
    assert "OWN_PRIVATE" not in prepared["system"] and "OTHER_PRIVATE" not in prepared["system"]
    await set_policy(main.sdk, target, context_share_private_in_groups=True)
    prepared = await main.sessions.prepare(target, "continue", sender_id="1", persist=False)
    assert "OWN_PRIVATE" in prepared["system"] and "OTHER_PRIVATE" not in prepared["system"]


async def test_shared_group_facts_are_not_ascribed_to_each_member():
    main = FakeMain()
    key = "p:group:1"
    await main.sessions.append_user(key, "my topic", sender_id="1")
    await main.sessions.append_user(key, "someone else", sender_id="2")
    await main.sessions.append_facts(key, ["OTHER_MEMBER_PRIVATE_FACT"])
    raw = await main.sessions.profile._collect_raw_items("p:1")
    assert "OTHER_MEMBER_PRIVATE_FACT" not in raw


async def test_legacy_profile_is_kept_but_not_automatically_injected():
    main = FakeMain()
    key = "QvQChat:profile:p:1"
    await main.sdk.storage.aset(key, {"traits": [{"text": "LEGACY_UNVERIFIED", "ts": 1}], "preferences": [], "facts": []})
    assert (await main.sessions.profile.get("p:1"))["traits"]
    assert await main.sessions.profile.digest("p:1") == []
    data = await main.sessions.profile.get("p:1")
    await main.sessions.profile._save("p:1", data, verified=True)
    assert "LEGACY_UNVERIFIED" in str(await main.sessions.profile.digest("p:1"))


async def test_independent_and_guest_modes_do_not_reference_other_sessions():
    main = FakeMain()
    await set_policy(main.sdk, "p:private:1", context_mode="linked", context_sources=["p:group:2"])
    guest = await ContextPolicy.resolve(main.sdk, main.cfg, "p:private:1", "share")
    assert guest.mode == "independent" and not guest.sources
    await set_policy(main.sdk, "p:private:1", context_mode="independent")
    policy = await ContextPolicy.resolve(main.sdk, main.cfg, "p:private:1")
    assert not policy.profile_allowed("p:private:1")


async def test_disabled_memory_write_keeps_summary_without_extracting_or_storing_memory(monkeypatch):
    main = FakeMain()
    chat_key = "p:group:1"
    await set_policy(main.sdk, chat_key, context_memory_write=False)
    compactor = main.conversations.compactor

    async def summarize(removed):
        return "SUMMARY_KEPT\n<facts>\nENTITY|AUTO_FACT\nTODO|AUTO_TODO\n</facts>"

    monkeypatch.setattr(compactor, "summarize_entries", summarize)
    await main.conversations._summarize_overflow(chat_key, [{"role": "user", "content": "old"}])
    assert "SUMMARY_KEPT" in await main.conversations.summary_of(chat_key)
    assert await main.conversations.facts_of(chat_key) == []
    assert await main.memory.entries(chat_key) == []


async def test_manual_compaction_respects_disabled_memory_write():
    from QvQChat.engine.base import ChatResponse

    class FactsPool:
        async def chat(self, request, **kwargs):
            return ChatResponse(content="SUMMARY_ONLY\n<facts>\nENTITY|AUTO_FACT\n</facts>")

    main = FakeMain()
    key = "p:group:2"
    main.conversations.compactor.config = main.cfg
    main.pool = FactsPool()
    for index in range(12):
        await main.conversations.append(key, "user", f"message {index}")
    await set_policy(main.sdk, key, context_memory_write=False)
    report = await main.conversations.compactor.compact(key, force=True)
    assert not any(action.startswith("facts:+") for action in report["actions"])
    assert await main.conversations.facts_of(key) == []
    assert "SUMMARY_ONLY" in await main.conversations.summary_of(key)


async def test_disabled_memory_write_prevents_profile_consolidation():
    class FallingPool:
        async def chat(self, request, **kwargs):
            raise RuntimeError("offline")

    main = FakeMain()
    main.pool = FallingPool()
    key = "p:private:1"
    await main.memory.remember(key, "PREFERS_BLUE", importance=5)
    await set_policy(main.sdk, key, context_memory_write=False)
    skipped = await main.conversations.profile.consolidate("p:1")
    assert skipped["changed"] is False
    assert (await main.conversations.profile.get("p:1"))["traits"] == []

    await set_policy(main.sdk, key, context_memory_write=True)
    report = await main.conversations.profile.consolidate("p:1")
    assert report["changed"] is True
    assert any("PREFERS_BLUE" in item["text"] for item in (await main.conversations.profile.get("p:1"))["traits"])
