"""控制台性能：会话元数据索引、收件箱索引、用量批量读取、运行流过滤与阻塞操作下沉。"""

from __future__ import annotations

import asyncio
import random
from datetime import datetime

from fakes import FakeMain, FakeNoticeEvent, FakeRequest, FakeStorage, make_console_host, wire_dashboard

from QvQChat.conversation.knowledge import KB_KEY
from QvQChat.conversation.policy import POLICY_PREFIX, set_policy
from QvQChat.conversation.repository import CONV_PREFIX, SessionRepository, parse_chat_key
from QvQChat.dashboard.manager import DashboardManager
from QvQChat.dashboard.ops_api.common import AUDIT_STORAGE_KEY
from QvQChat.Main import Main
from QvQChat.runtime.live import LiveRegistry
from QvQChat.runtime.migrations import LegacyMigrator
from QvQChat.runtime.scheduler import Scheduler
from QvQChat.shared import utils
from QvQChat.shared.constants import (
    CONV_META_PREFIX,
    EVENT_INBOX_INDEX_KEY,
    SESSION_META_PREVIEW_CHARS,
    STORAGE_MAINTAIN_SLIM_DONE_KEY,
    USAGE_RECORDS_MAX_BLOBS,
)

# 旧 list_sessions 暴露的行字段（新元数据行必须逐字段等值）
_LEGACY_ROW_FIELDS = (
    "chat_key",
    "platform",
    "detail_type",
    "target_id",
    "name",
    "persona",
    "turns",
    "updated",
    "preview",
    "pinned",
    "archived",
    "listen_off",
    "ui",
)


class CountingStorage(FakeStorage):
    """在共享数据上计数的存储替身：统计会话 blob 读取与全扫次数。"""

    def __init__(self, data=None):
        super().__init__()
        if data is not None:
            self._data = data
        self.conv_reads = 0
        self.all_keys_calls = 0

    async def aget(self, key, default=None):
        if isinstance(key, str) and key.startswith(CONV_PREFIX):
            self.conv_reads += 1
        return await FakeStorage.aget(self, key, default)

    async def aget_multi(self, keys):
        for key in keys:
            if isinstance(key, str) and key.startswith(CONV_PREFIX):
                self.conv_reads += 1
        return await FakeStorage.aget_multi(self, keys)

    async def aget_all_keys(self):
        self.all_keys_calls += 1
        return await FakeStorage.aget_all_keys(self)


class UsageCountingStorage(CountingStorage):
    """额外统计用量键的单键读取与批量读取次数。"""

    def __init__(self, data=None):
        super().__init__(data)
        self.usage_aget = 0
        self.usage_multi = 0

    async def aget(self, key, default=None):
        if isinstance(key, str) and key.startswith("QvQChat:usage:"):
            self.usage_aget += 1
        return await super().aget(key, default)

    async def aget_multi(self, keys):
        if any(isinstance(k, str) and k.startswith("QvQChat:usage:") for k in keys):
            self.usage_multi += 1
        return await super().aget_multi(keys)


class PolicyCountingStorage(CountingStorage):
    """额外统计会话策略键的单键读取与批量读取次数。"""

    def __init__(self, data=None):
        super().__init__(data)
        self.policy_aget = 0
        self.policy_multi = 0

    async def aget(self, key, default=None):
        if isinstance(key, str) and key.startswith(POLICY_PREFIX):
            self.policy_aget += 1
        return await super().aget(key, default)

    async def aget_multi(self, keys):
        if any(isinstance(k, str) and k.startswith(POLICY_PREFIX) for k in keys):
            self.policy_multi += 1
        return await super().aget_multi(keys)


class KbCountingStorage(CountingStorage):
    """额外统计知识库 blob 的读取次数。"""

    def __init__(self, data=None):
        super().__init__(data)
        self.kb_reads = 0

    async def aget(self, key, default=None):
        if key == KB_KEY:
            self.kb_reads += 1
        return await super().aget(key, default)


def _meta_of(storage, chat_key: str) -> dict | None:
    raw = storage.get(CONV_META_PREFIX + chat_key)
    return raw if isinstance(raw, dict) else None


async def _seed_sessions(main, keys: list[str], *, base: float = 1_700_000_000.0, last: str = "收尾消息"):
    """按真实写入路径建会话，再把 blob 与元数据一起戳成互不相同的 updated（排序全序，排除并列干扰）。"""
    svc = main.sessions
    for i, key in enumerate(keys):
        await svc.append(key, "user", f"旧消息 {key} 量子猫")
        await svc.append(key, "assistant", f"{last} {i}")
    for i, key in enumerate(keys):
        raw = await main.sdk.storage.aget(CONV_PREFIX + key, None)
        raw["updated"] = base + i * 7.5
        await main.sdk.storage.aset(CONV_PREFIX + key, raw)
        await main.sdk.storage.aset(
            CONV_META_PREFIX + key,
            SessionRepository.build_meta(key, SessionRepository._normalize_state(dict(raw))),
        )


def _notice(i: int) -> FakeNoticeEvent:
    return FakeNoticeEvent(group_id=str(i), target_id="bot", account="bot", event_id=f"n{i}", time_ts=1000.0 + i)


async def _legacy_list_sessions(main) -> list[dict]:
    """旧 list_sessions 实现参考（逐会话读 blob + 稳定排序），用于钉住行形态与顺序。"""
    sessions: list[dict] = []
    for chat_key in dict.fromkeys(await main.sessions.repository.a_session_keys()):
        state = await main.sessions.repository.a_state(chat_key)
        if state is None:
            continue
        preview = ""
        for entry in reversed(state["contexts"]):
            content = entry.get("content") if isinstance(entry, dict) else None
            if content:
                preview = utils.truncate(utils.content_text(content), SESSION_META_PREVIEW_CHARS)
                break
        platform, detail_type, target_id = parse_chat_key(chat_key)
        sessions.append(
            {
                "chat_key": chat_key,
                "platform": platform,
                "detail_type": detail_type,
                "target_id": target_id,
                "name": str(state.get("name") or "")
                or str(state.get("group_name") or "")
                or str(state.get("user_name") or ""),
                "persona": state["persona"],
                "turns": len(state["contexts"]),
                "updated": state["updated"],
                "preview": preview,
                "pinned": bool(state.get("pinned")),
                "archived": bool(state.get("archived")),
                "listen_off": bool(state.get("listen_off")),
                "ui": state.get("ui") if isinstance(state.get("ui"), dict) else {},
            }
        )
    sessions.sort(key=lambda s: (not s["pinned"], -s["updated"]))
    return sessions


async def test_status_and_sessions_get_read_zero_conv_blobs():
    main = make_console_host()
    await main.extensions.start()
    await _seed_sessions(main, [f"zs:private:{i}" for i in range(5)])
    counting = CountingStorage(main.sdk.storage._data)
    main.sdk.storage = counting
    main.conversations.repository.index.invalidate()

    status = await main.get_status()
    assert status["sessions"] == 5
    assert counting.conv_reads == 0

    manager = DashboardManager(main)
    resp = await manager.sessions_get(FakeRequest(query={"limit": "200"}))
    assert len(resp["sessions"]) == 5
    assert counting.conv_reads == 0
    assert counting.all_keys_calls >= 1


async def test_sessions_get_reads_policies_in_one_batch():
    main = make_console_host()
    await main.extensions.start()
    keys = [f"po:private:{i}" for i in range(6)]
    await _seed_sessions(main, keys)
    await set_policy(main.sdk, keys[0], muted=True)
    await set_policy(main.sdk, keys[1], priority="high")
    counting = PolicyCountingStorage(main.sdk.storage._data)
    main.sdk.storage = counting
    manager = DashboardManager(main)

    resp = await manager.sessions_get(FakeRequest(query={"limit": "200"}))
    by_key = {row["chat_key"]: row for row in resp["sessions"]}
    assert by_key[keys[0]]["policy"]["muted"] is True
    assert by_key[keys[1]]["policy"]["priority"] == "high"
    assert by_key[keys[2]]["policy"]["muted"] is False
    assert counting.policy_multi == 1 and counting.policy_aget == 0


async def test_legacy_sessions_without_meta_backfilled_and_correct():
    main = FakeMain()
    keys = [f"lg:private:{i}" for i in range(4)]
    await _seed_sessions(main, keys)
    for key in list(main.sdk.storage.keys()):
        if key.startswith(CONV_META_PREFIX):
            main.sdk.storage.delete(key)
    main.sessions.repository.index.invalidate()

    rows = await main.sessions.list_sessions()
    legacy = await _legacy_list_sessions(main)
    assert [r["chat_key"] for r in rows] == [r["chat_key"] for r in legacy]
    for new, old in zip(rows, legacy, strict=True):
        for field in _LEGACY_ROW_FIELDS:
            assert new[field] == old[field], (field, new.get(field), old.get(field))
    assert all(_meta_of(main.sdk.storage, key) is not None for key in keys)


async def test_index_order_and_rows_match_legacy_on_randomized_corpus():
    rng = random.Random(20260320)
    main = FakeMain()
    keys = [f"rc{rng.randrange(3)}:private:{i}" for i in range(30)]
    await _seed_sessions(main, keys)
    for key in keys:
        if rng.random() < 0.25:
            await main.sessions.set_flags(key, pinned=True)
        if rng.random() < 0.15:
            await main.sessions.set_flags(key, archived=True)
    main.sessions.repository.index.invalidate()

    rows = await main.sessions.list_sessions()
    legacy = await _legacy_list_sessions(main)
    assert [r["chat_key"] for r in rows] == [r["chat_key"] for r in legacy]
    for new, old in zip(rows, legacy, strict=True):
        for field in _LEGACY_ROW_FIELDS:
            assert new[field] == old[field], (field, new.get(field), old.get(field))


async def test_meta_maintained_on_append_flags_rename_delete():
    main = FakeMain()
    svc = main.sessions
    key = "mm:private:1"
    await svc.append(key, "user", "第一条")
    await svc.append(key, "assistant", "第二条回复内容")
    meta = _meta_of(main.sdk.storage, key)
    assert meta["turns"] == 2
    assert meta["preview"].startswith("第二条回复内容")
    assert meta["platform"] == "mm" and meta["detail_type"] == "private" and meta["target_id"] == "1"

    await svc.set_flags(key, pinned=True, archived=False)
    assert _meta_of(main.sdk.storage, key)["pinned"] is True
    await svc.set_flags(key, flags={"manual": True, "listen_off": True})
    meta = _meta_of(main.sdk.storage, key)
    assert meta["manual"] is True and meta["listen_off"] is True
    await svc.set_name(key, "手动名")
    assert _meta_of(main.sdk.storage, key)["name"] == "手动名"

    assert await svc.delete(key) is True
    assert main.sdk.storage.get(CONV_META_PREFIX + key) is None


async def test_sessions_pagination_offset_and_cursor_agree():
    main = FakeMain()
    keys = [f"pg:private:{i}" for i in range(7)]
    await _seed_sessions(main, keys)
    main.sessions.repository.index.invalidate()
    manager = DashboardManager(main)

    first = await manager.sessions_get(FakeRequest(query={"limit": "3"}))
    assert [s["chat_key"] for s in first["sessions"]] == [keys[6], keys[5], keys[4]]
    assert first["total"] == 7 and first["start"] == 0
    assert first["next_cursor"]

    by_cursor = await manager.sessions_get(FakeRequest(query={"limit": "3", "cursor": first["next_cursor"]}))
    by_offset = await manager.sessions_get(FakeRequest(query={"limit": "3", "start": "3"}))
    assert [s["chat_key"] for s in by_cursor["sessions"]] == [s["chat_key"] for s in by_offset["sessions"]]
    assert [s["chat_key"] for s in by_cursor["sessions"]] == [keys[3], keys[2], keys[1]]

    last = await manager.sessions_get(FakeRequest(query={"limit": "3", "cursor": by_cursor["next_cursor"]}))
    assert [s["chat_key"] for s in last["sessions"]] == [keys[0]]
    assert last["next_cursor"] == ""

    bad = await manager.sessions_get(FakeRequest(query={"cursor": "not-a-cursor", "limit": "3"}))
    assert [s["chat_key"] for s in bad["sessions"]] == [keys[6], keys[5], keys[4]]

    all_rows = await manager.sessions_get(FakeRequest(query={}))
    assert [s["chat_key"] for s in all_rows["sessions"]] == list(reversed(keys))
    assert all_rows["total"] == 7 and all_rows["limit"] == 0 and all_rows["next_cursor"] == ""


async def test_sessions_changed_since_shortcircuit_and_delete_bump():
    main = FakeMain()
    keys = [f"cs:private:{i}" for i in range(3)]
    await _seed_sessions(main, keys)
    manager = DashboardManager(main)

    resp = await manager.sessions_get(FakeRequest(query={"changed_since": str(utils.now_ts() - 5)}))
    assert resp == {"changed": False, "total": 3}

    await main.sessions.append(keys[0], "user", "又一条新消息")
    resp = await manager.sessions_get(FakeRequest(query={"changed_since": str(utils.now_ts() - 5)}))
    assert "sessions" in resp

    stamp2 = utils.now_ts() - 1
    await main.sessions.delete(keys[1])
    resp = await manager.sessions_get(FakeRequest(query={"changed_since": str(stamp2)}))
    assert resp.get("changed") is not False
    resp2 = await manager.sessions_get(FakeRequest(query={"changed_since": str(stamp2 + 3600)}))
    assert resp2 == {"changed": False, "total": 2}


async def test_sessions_changed_since_detects_only_deletion():
    main = FakeMain()
    keys = ["deleted:private:1", "deleted:private:2"]
    await _seed_sessions(main, keys)
    await main.sessions.list_sessions()
    stamp = utils.now_ts() - 1
    manager = DashboardManager(main)
    assert await manager.sessions_get(FakeRequest(query={"changed_since": str(stamp)})) == {
        "changed": False, "total": 2
    }
    await main.sessions.delete(keys[0])
    result = await manager.sessions_get(FakeRequest(query={"changed_since": str(stamp)}))
    assert result.get("changed") is not False
    assert [row["chat_key"] for row in result["sessions"]] == [keys[1]]
    await main.sessions.delete(keys[1])
    assert (await manager.sessions_get(FakeRequest(query={"changed_since": str(stamp)}))).get("changed") is not False


async def test_sessions_query_metadata_default_and_deep_body():
    main = FakeMain()
    keys = ["qq:private:1", "qq:private:2", "qq:private:3"]
    for i, key in enumerate(keys):
        needle = "隐秘的量子猫事件" if i == 0 else f"平常的开场白{i}"
        await main.sessions.append(key, "user", needle)
        await main.sessions.append(key, "assistant", "收尾消息")
    main.sessions.repository.index.invalidate()
    manager = DashboardManager(main)

    hit = await manager.sessions_get(FakeRequest(query={"q": "量子猫", "deep": "1", "limit": "10"}))
    assert [s["chat_key"] for s in hit["sessions"]] == ["qq:private:1"]
    assert "量子猫" in hit["sessions"][0]["snippet"]

    plain = await manager.sessions_get(FakeRequest(query={"q": "量子猫", "limit": "10"}))
    assert plain["sessions"] == []

    named = await manager.sessions_get(FakeRequest(query={"q": "qq:private:2", "limit": "10"}))
    assert [s["chat_key"] for s in named["sessions"]] == ["qq:private:2"]

    preview_hit = await manager.sessions_get(FakeRequest(query={"q": "收尾消息", "limit": "10"}))
    assert {s["chat_key"] for s in preview_hit["sessions"]} == set(keys)


async def test_inbox_index_counters_and_no_full_scan_after_built():
    from test_events import make_main as make_events_main

    main = make_events_main()
    for i in range(3):
        await Main._on_notice(main, _notice(i))
    assert main.sdk.storage.get(EVENT_INBOX_INDEX_KEY)["accounts"] == {"bot": 3}

    counting = CountingStorage(main.sdk.storage._data)
    main.sdk.storage = counting
    manager = DashboardManager(main)

    resp = await manager.inbox_get(FakeRequest(query={"mark_read": "0"}))
    assert resp["unread"] == 3
    assert resp["unread_by_account"] == {"bot": 3}
    assert counting.all_keys_calls == 0

    paged = await manager.inbox_get(FakeRequest(query={"limit": "2", "mark_read": "0"}))
    assert len(paged["events"]) == 2 and paged["total"] == 3
    assert paged["next_cursor"]
    rest = await manager.inbox_get(FakeRequest(query={"limit": "2", "mark_read": "0", "cursor": paged["next_cursor"]}))
    assert len(rest["events"]) == 1 and rest["next_cursor"] == ""
    assert {e["id"] for e in paged["events"]}.isdisjoint({e["id"] for e in rest["events"]})
    assert counting.all_keys_calls == 0


async def test_inbox_mark_read_defaults_keep_unread_and_post_read_endpoint():
    from test_events import make_main as make_events_main

    main = make_events_main()
    for i in range(3):
        await Main._on_notice(main, _notice(i))
    manager = DashboardManager(main)

    page = await manager.inbox_get(FakeRequest(query={"limit": "2"}))
    assert page["unread"] == 3
    assert all(e["read"] is True for e in page["events"])
    assert main.sdk.storage.get(EVENT_INBOX_INDEX_KEY)["accounts"] == {"bot": 1}

    untouched = await manager.inbox_get(FakeRequest(query={"mark_read": "0"}))
    assert untouched["unread"] == 1

    body_ids = [e["id"] for e in untouched["events"]]
    done = await manager.inbox_read(FakeRequest(body={"ids": body_ids}))
    assert done == {"ok": True, "read": 1, "unread": 0}
    assert main.sdk.storage.get(EVENT_INBOX_INDEX_KEY)["accounts"] == {"bot": 0}
    assert all(e["read"] for e in await manager.main._inbox_load("bot"))


async def test_inbox_clear_resets_index_and_delete_keeps_counter():
    from test_events import make_main as make_events_main

    main = make_events_main()
    await Main._on_notice(main, _notice(1))
    await Main._on_notice(main, _notice(2))
    manager = DashboardManager(main)
    entries = await manager._inbox_entries()
    target = entries[0]

    result = await manager.inbox_delete(FakeRequest(body={"account": target["account"], "id": target["id"]}))
    assert result["ok"] is True
    assert main.sdk.storage.get(EVENT_INBOX_INDEX_KEY)["accounts"] == {"bot": 1}

    cleared = await manager.inbox_clear(FakeRequest(body={}))
    assert cleared["ok"] is True
    assert main.sdk.storage.get(EVENT_INBOX_INDEX_KEY) == {"accounts": {}}
    assert await manager._inbox_entries() == []


async def test_inbox_read_route_registered():
    main = make_console_host(view_token="perf-token")
    await main.extensions.start()
    routes = wire_dashboard(DashboardManager(main))
    assert ("POST", "/QvQChat/api/qvq/inbox/read") in routes


async def test_usage_history_single_multi_get_and_costs_reuse():
    main = FakeMain()
    today = datetime.now().strftime("%Y-%m-%d")
    await main.sdk.storage.aset(
        f"QvQChat:usage:{today}", {"tokens": 7, "calls": 2, "by_model": {"m": {"in": 1, "out": 2}}}
    )
    counting = UsageCountingStorage(main.sdk.storage._data)
    main.sdk.storage = counting

    history = await main._usage_history(14)
    assert len(history) == 14
    assert history[-1]["date"] == today and history[-1]["tokens"] == 7
    assert counting.usage_aget == 0 and counting.usage_multi == 1

    manager = DashboardManager(main)
    costs = await manager.costs_get(FakeRequest())
    assert costs["daily"][-1]["date"] == today
    assert counting.usage_aget == 0 and counting.usage_multi == 2


async def test_usage_records_bounded_blob_reads_with_early_stop():
    main = FakeMain()
    keys = [f"ur:private:{i}" for i in range(30)]
    svc = main.sessions
    for i, key in enumerate(keys):
        state = {
            "contexts": [
                {"role": "user", "content": f"问题 {i}", "ts": 1_700_000_000.0 + i},
                {
                    "role": "assistant",
                    "content": f"回答 {i}",
                    "ts": 1_700_000_000.0 + i + 0.5,
                    "meta": {"model": "m1", "usage": {"total_tokens": 10 + i}},
                },
            ],
            "updated": 1_700_000_000.0 + i + 0.5,
        }
        await main.sdk.storage.aset(CONV_PREFIX + key, state)
        await main.sdk.storage.aset(
            CONV_META_PREFIX + key, SessionRepository.build_meta(key, SessionRepository._normalize_state(dict(state)))
        )
    counting = CountingStorage(main.sdk.storage._data)
    main.sdk.storage = counting
    svc.repository.index.invalidate()
    manager = DashboardManager(main)

    resp = await manager.usage_records_get(FakeRequest(query={"limit": "60"}))
    assert counting.conv_reads == USAGE_RECORDS_MAX_BLOBS
    assert len(resp["items"]) == USAGE_RECORDS_MAX_BLOBS
    assert resp["items"][0]["preview"].startswith("回答 29")

    counting.conv_reads = 0
    small = await manager.usage_records_get(FakeRequest(query={"limit": "5"}))
    assert counting.conv_reads < USAGE_RECORDS_MAX_BLOBS
    assert len(small["items"]) >= 5
    ts_list = [item["ts"] for item in small["items"]]
    assert ts_list == sorted(ts_list, reverse=True)


async def test_kb_get_reads_blob_once_and_stats_cached():
    main = FakeMain()
    kb = main.knowledge
    await kb.add("海洋条目", "海洋深处的火山喷发")
    await kb.add("山地条目", "森林徒步路线指南")
    counting = KbCountingStorage(main.sdk.storage._data)
    main.sdk.storage = counting
    manager = DashboardManager(main)

    queried = await manager.kb_get(FakeRequest(query={"q": "海洋"}))
    assert queried["stats"] == {"entries": 2, "chunks": 2}
    assert len(queried["entries"]) == 1 and queried["entries"][0]["title"] == "海洋条目"
    assert counting.kb_reads == 2

    chunk_calls: list[str] = []
    original_chunk = kb.chunk
    kb.chunk = lambda content: (chunk_calls.append(str(content)), original_chunk(content))[1]

    listed = await manager.kb_get(FakeRequest())
    assert listed["total"] == 2 and listed["stats"] == {"entries": 2, "chunks": 2}
    assert counting.kb_reads == 3
    calls_after_first = len(chunk_calls)

    again = await manager.kb_get(FakeRequest(query={"limit": "1"}))
    assert again["total"] == 2 and len(again["entries"]) == 1
    final = await manager.kb_get(FakeRequest())
    assert final["stats"] == {"entries": 2, "chunks": 2}
    assert counting.kb_reads == 5
    assert len(chunk_calls) == calls_after_first


async def test_audit_before_ts_and_cursor_pagination():
    main = FakeMain()
    entries = [
        {"tool": f"t{i}", "detail": f"动作{i}", "user_id": "", "chat_key": "", "ts": 1000.0 + i} for i in range(10)
    ]
    await main.sdk.storage.aset(AUDIT_STORAGE_KEY, entries)
    manager = DashboardManager(main)

    first = await manager.audit_get(FakeRequest(query={"limit": "4"}))
    assert [e["tool"] for e in first["entries"]] == ["t9", "t8", "t7", "t6"]
    assert first["total"] == 10 and first["next_cursor"]

    second = await manager.audit_get(FakeRequest(query={"limit": "4", "cursor": first["next_cursor"]}))
    assert [e["tool"] for e in second["entries"]] == ["t5", "t4", "t3", "t2"]

    third = await manager.audit_get(FakeRequest(query={"limit": "4", "cursor": second["next_cursor"]}))
    assert [e["tool"] for e in third["entries"]] == ["t1", "t0"]
    assert third["next_cursor"] == ""

    filtered = await manager.audit_get(FakeRequest(query={"before_ts": "1005"}))
    assert filtered["total"] == 5
    assert all(float(e["ts"]) < 1005 for e in filtered["entries"])

    filtered_page = await manager.audit_get(FakeRequest(query={"before_ts": "1004", "limit": "2"}))
    assert [e["tool"] for e in filtered_page["entries"]] == ["t3", "t2"]


async def test_dir_stats_runs_in_worker_thread(monkeypatch):
    calls: list[str] = []
    real_to_thread = asyncio.to_thread

    async def spy_to_thread(fn, *args, **kwargs):
        calls.append(getattr(fn, "__name__", ""))
        return await real_to_thread(fn, *args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", spy_to_thread)
    manager = DashboardManager(FakeMain())
    await manager.storage_get(FakeRequest())
    assert "_dir_stats" in calls


async def test_export_zip_runs_in_worker_thread(monkeypatch):
    calls: list[str] = []
    real_to_thread = asyncio.to_thread

    async def spy_to_thread(fn, *args, **kwargs):
        calls.append(getattr(fn, "__name__", ""))
        return await real_to_thread(fn, *args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", spy_to_thread)
    manager = DashboardManager(FakeMain())
    response = await manager.export_data(FakeRequest(query={"format": "zip"}))
    assert "_export_zip_bytes" in calls
    assert getattr(response, "media_type", "") == "application/zip"


async def test_storage_maintain_slims_once_then_skips_conv_scan(monkeypatch):
    calls: list[str] = []
    real_to_thread = asyncio.to_thread

    async def spy_to_thread(fn, *args, **kwargs):
        calls.append(getattr(fn, "__name__", ""))
        return await real_to_thread(fn, *args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", spy_to_thread)
    main = FakeMain()
    key = CONV_PREFIX + "sm:private:1"
    state = {
        "contexts": [
            {"role": "user", "content": "hi", "ts": 1.0},
            {"role": "assistant", "content": "x", "ts": 2.0, "rounds": [{"text": "t"}], "trace": [{"tool": "a"}]},
        ],
        "updated": 2.0,
    }
    await main.sdk.storage.aset(key, state)

    scheduler = Scheduler(main)
    report = await scheduler._fire_storage_maintain()
    assert report["slimmed"] == 1
    assert main.sdk.storage.get(STORAGE_MAINTAIN_SLIM_DONE_KEY) == "1"
    assert "_maintain_workdirs_sync" in calls
    slimmed = main.sdk.storage.get(key)
    assert all("trace" not in entry for entry in slimmed["contexts"])

    counting = CountingStorage(main.sdk.storage._data)
    main.sdk.storage = counting
    again = await scheduler._fire_storage_maintain()
    assert again["slimmed"] == 0
    assert counting.conv_reads == 0


async def test_migration_step_conv_meta_backfills_missing_meta():
    main = FakeMain()
    key = "mv:private:1"
    await main.sessions.append(key, "user", "你好")
    for storage_key in list(main.sdk.storage.keys()):
        if storage_key.startswith(CONV_META_PREFIX):
            main.sdk.storage.delete(storage_key)
    main.sessions.repository.index.invalidate()

    report = await LegacyMigrator(main).run("manual")
    step = next(s for s in report["steps"] if s["id"] == "conv_meta")
    assert step["status"] == "ok" and step["changed"] == 1
    meta = main.sdk.storage.get(CONV_META_PREFIX + key)
    assert meta["preview"] == "你好" and meta["platform"] == "mv"

    rerun = await LegacyMigrator(main).run("manual")
    step = next(s for s in rerun["steps"] if s["id"] == "conv_meta")
    assert step["changed"] == 0


async def test_running_overview_excludes_finished_by_default():
    registry = LiveRegistry()
    finished = registry.start("s-done")
    finished.status = "done"
    finished.error = "boom"
    registry.start("s-run")

    assert [item["session"] for item in registry.overview()] == ["s-run"]
    assert all(item["status"] == "running" for item in registry.overview())

    full = registry.overview(include_finished=True)
    assert {item["session"] for item in full} == {"s-done", "s-run"}
    statuses = {item["session"]: item["status"] for item in full}
    assert statuses == {"s-done": "done", "s-run": "running"}

    main = make_console_host()
    await main.extensions.start()
    manager = DashboardManager(main)
    live = manager._live
    done = live.start("e-done")
    done.status = "error"
    live.start("e-run")
    resp = await manager.running_get(FakeRequest())
    assert [item["session"] for item in resp["running"]] == ["e-run"]
    resp_full = await manager.running_get(FakeRequest(query={"include_finished": "1"}))
    assert {item["session"] for item in resp_full["running"]} == {"e-done", "e-run"}
    by_session = {item["session"]: item for item in resp_full["running"]}
    assert by_session["e-done"]["status"] == "error"


async def test_session_index_get_refresh_count_contracts():
    main = FakeMain()
    svc = main.sessions
    await svc.append("ix:private:1", "user", "甲")
    await svc.append("ix:private:2", "user", "乙")
    index = svc.repository.index
    assert await index.count() == 2
    meta = await index.get("ix:private:1")
    assert meta["preview"] == "甲"
    assert await index.get("missing:private:9") is None
    await svc.append("ix:private:2", "assistant", "回复乙")
    assert (await index.get("ix:private:2"))["turns"] == 2
    await index.refresh()
    assert await index.count() == 2
    assert await index.last_updated() > 0


async def test_restore_and_import_maintain_session_metadata_and_index():
    main = make_console_host()
    await main.extensions.start()
    key = "rs:private:1"
    await _seed_sessions(main, [key])
    state = await main.sdk.storage.aget(CONV_PREFIX + key)
    manager = DashboardManager(main)
    token = await manager._trash_put("session", {"chat_key": key, "state": state})
    assert await main.conversations.delete(key) is True
    assert await main.sessions.list_sessions() == []

    from QvQChat.dashboard.trash import TRASH_PREFIX, build_restore_registry

    entry = await main.sdk.storage.aget(TRASH_PREFIX + token)
    await build_restore_registry(main)["session"](entry["payload"])

    rows = await main.sessions.list_sessions()
    assert [r["chat_key"] for r in rows] == [key]
    assert _meta_of(main.sdk.storage, key) is not None
    assert await main.sdk.storage.aget(CONV_PREFIX + key) == state
