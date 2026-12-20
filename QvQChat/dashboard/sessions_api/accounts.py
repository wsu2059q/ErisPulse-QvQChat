"""会话 API：账户。"""

from __future__ import annotations

import base64 as _base64
import json as _json

from ...chat.events import EVENT_INBOX_KEY
from ...conversation import handover
from ...conversation.policy import get_policies, get_policy
from ...conversation.repository import SessionIndex
from ...conversation.service import strip_isolation
from ...shared import texts, utils
from ...shared.constants import EVENT_INBOX_INDEX_KEY, INBOX_INDEX_MULTI_CHUNK
from ...tools_builtin import agent as agent_tools
from ..api_common import ApiError, api_handler, read_json, sget
from ..host import DashboardHost
from .common import _sub_decoration


class AccountsApiMixin(DashboardHost):
    async def sessions_get(self, request):
        """会话列表：元数据索引取数（零会话 blob 读取）。

        offset（start/limit）与 keyset（cursor/next_cursor）两种分页并存；
        changed_since 未变化时短路返回；q= 默认元数据检索，deep=1 才扫消息正文。
        """
        sessions = await self.main.sessions.list_sessions()
        raw_limit = str(self._query(request, "limit") or "").strip()
        try:
            limit_n = max(1, min(int(raw_limit), 200)) if raw_limit else 0
        except ValueError:
            limit_n = 0
        try:
            start_i = int(self._query(request, "start") or 0)
        except ValueError:
            start_i = 0
        try:
            changed_since = float(self._query(request, "changed_since") or 0)
        except ValueError:
            changed_since = 0.0
        archived_only = str(self._query(request, "archived") or "").strip() == "1"
        rows = [s for s in sessions if bool(s.get("archived")) == archived_only]
        total = len(rows)
        query = str(self._query(request, "q") or "").strip().lower()
        if (
            changed_since > 0
            and not query
            and await self.main.sessions.sessions_changed_at() <= changed_since
        ):
            return {"changed": False, "total": total}
        if query:
            deep = str(self._query(request, "deep") or "").strip() == "1"
            rows = await self._filter_sessions(rows, query, deep)
            total = len(rows)
        cursor_pos = SessionIndex.decode_cursor(str(self._query(request, "cursor") or ""))
        if cursor_pos is not None:
            rows = [s for s in rows if SessionIndex.sort_key(s) > cursor_pos]
            start_i = 0
        if limit_n:
            start_i = max(0, min(start_i, len(rows)))
            window = rows[start_i : start_i + limit_n]
        else:
            start_i = 0
            window = rows
        next_cursor = ""
        if window and len(rows) > start_i + len(window):
            next_cursor = SessionIndex.encode_cursor(window[-1])
        routes = await self.main.sessions.routes()
        sources_by_target: dict[str, list[str]] = {}
        for source, target in routes.items():
            sources_by_target.setdefault(str(target), []).append(str(source))
        policies = await get_policies(self.sdk, [str(session.get("chat_key") or "") for session in window])
        for session in window:
            key = str(session.get("chat_key") or "")
            if str(session.get("platform") or "") == "dashboard" and not session.get("name"):
                session["name"] = texts.t("dashboard_session_name")
            session["members"] = session.get("members") if isinstance(session.get("members"), list) and session.get("members") else ["*"]
            session["sources"] = sorted(sources_by_target.get(key, []))
            session["manual"] = bool(session.get("manual"))
            session["policy"] = policies.get(key) or await get_policy(self.sdk, key)
            deco = _sub_decoration(key)
            if deco:
                session.update(deco)
        try:
            self.main.spawn(self.main.conversations.resolve_session_names(window))
        except Exception as e:
            self.main.logger.debug(f"resolve session names failed: {e}")
        live_keys = set()
        try:
            for s in window:
                if self._live.busy(s["chat_key"]):
                    live_keys.add(s["chat_key"])
                    s["live"] = True
        except Exception as e:
            self.main.logger.debug(f"live session mark failed: {e}")
        return {
            "sessions": window,
            "total": total,
            "start": start_i,
            "limit": limit_n,
            "next_cursor": next_cursor,
            "live_sessions": sorted(live_keys),
            "ui_defaults": await self._ui_defaults(),
            "identity_map": await self.main.sessions.identity_map(),
            "identity_suggestions": await self._identity_suggestions(sessions),
            "accounts": await self._accounts_overview(sessions),
        }

    async def _filter_sessions(self, rows: list, query: str, deep: bool) -> list:
        """q= 检索：默认按元数据字段命中；deep=1 时对未命中行再扫消息正文并附摘要。

        :param rows: [list] 会话元数据行
        :param query: [str] 小写检索词
        :param deep: [bool] 是否扫描消息正文（读会话 blob）
        :return: [list] 命中的行（deep 命中行附 snippet 字段）
        """
        meta_fields = ("name", "chat_key", "preview", "group_name", "user_name", "target_id", "platform")

        def _meta_hit(s: dict) -> bool:
            return any(query in str(s.get(k) or "").lower() for k in meta_fields)

        if not deep:
            return [s for s in rows if _meta_hit(s)]
        text_of = self.main.sessions._text_of
        scanned: dict[str, str] = {}

        async def _body_scan(chat_key: str) -> str:
            if chat_key not in scanned:
                try:
                    contexts = await self.main.sessions.get_contexts(chat_key) or []
                except Exception:
                    contexts = []
                scanned[chat_key] = "\n".join(text_of(c.get("content")) for c in contexts[-300:] if isinstance(c, dict))
            return scanned[chat_key]

        hits: list = []
        for s in rows:
            if _meta_hit(s):
                hits.append(s)
                continue
            body = await _body_scan(str(s.get("chat_key") or ""))
            idx = body.lower().find(query)
            if idx < 0:
                continue
            head = max(0, idx - 40)
            snippet = body[head : idx + len(query) + 60].replace("\n", " ").strip()
            s["snippet"] = ("…" + snippet + "…") if head > 0 or idx + len(query) + 60 < len(body) else snippet
            hits.append(s)
        return hits

    @api_handler
    async def accounts_get(self, request):
        """渠道与账户总览：适配器与机器人、账户聚合、身份映射与迁移建议。"""
        sessions = await self.main.sessions.list_sessions()
        return {
            "accounts": await self._accounts_overview(sessions),
            "identity_map": await self.main.sessions.identity_map(),
            "identity_suggestions": await self._identity_suggestions(sessions),
        }

    @api_handler
    async def handover_get(self, request):
        """让渡状态（面板横幅）：active/setup/turns/max_turns/model/listen/started。"""
        chat_key = str(self._query(request, "chat_key") or "")
        state = await handover.get_state(self.sdk, chat_key)
        if not isinstance(state, dict):
            return {"active": False}
        out = dict(state)
        out.pop("role_prompt", None)
        return out

    @api_handler
    async def handover_stop(self, request):
        """结束让渡：走 Main.handover_stop（注记 + 剧情摘要同一套收场管线）。"""
        body = await read_json(request)
        chat_key = sget(body, "chat_key")
        if not chat_key:
            raise ApiError("chat_key required")
        if await handover.get_state(self.sdk, chat_key) is None:
            raise ApiError("no active handover for this session", 404)
        ok = await self.main.handover_stop(chat_key=chat_key)
        if not ok:
            raise ApiError("no active handover for this session", 404)
        await self.main.audit("handover_stop", {"chat_key": utils.truncate(chat_key, 120)})
        return {"ok": True}

    @api_handler
    async def subjobs_get(self, request):
        """后台子智能体任务列表：运行中（进程内）+ 终态（探针，新在前）。"""
        rows = await agent_tools.list_subjobs(self.main, limit=100)
        return {"jobs": rows, "total": len(rows)}

    @api_handler
    async def subjobs_cancel(self, request):
        """取消后台子智能体：任务 cancel，收场说明经 qvq.subagent_done 插回父会话。"""
        body = await read_json(request)
        sub_key = sget(body, "sub_key")
        if not sub_key:
            raise ApiError("sub_key required")
        ok = agent_tools.cancel_subjob(self.main, sub_key)
        if not ok:
            raise ApiError("subjob not running (finished or process restarted)", 404)
        await self.main.audit("subjob_cancel", {"sub_key": utils.truncate(sub_key, 120)})
        return {"ok": True}

    async def identity_set(self, request):
        """身份迁移：source 会话键的事件此后按 target 会话处理（历史/人格/记忆跟随）。"""
        body = await request.json()
        source = str((body or {}).get("source") or "").strip()
        target = str((body or {}).get("target") or "").strip()
        mode = str((body or {}).get("mode") or "alias").strip().lower()
        if not source or not target or source == target:
            return ({"error": "source/target required and must differ"}, 400)
        summary = await self.main.sessions.migrate_identity(source, target, mode)
        if not summary.get("ok"):
            return ({"error": summary.get("error") or "migrate failed"}, 400)
        return summary

    async def identity_remove(self, request):
        body = await request.json()
        source = str((body or {}).get("source") or "")
        return {"ok": await self.main.sessions.remove_identity(source)}

    async def _inbox_accounts(self, account: str = "") -> dict[str, int]:
        """收件箱账户与未读数：优先账户索引，索引不可用时回退全扫聚合。

        :param account: [str] 全扫不可用时的兜底账户（空为无兜底）
        :return: [dict[str, int]] {账户: 未读数}
        """
        loader = getattr(self.main, "_inbox_index_accounts", None)
        if callable(loader):
            try:
                result = await loader()
                if isinstance(result, dict):
                    return {str(k): int(v or 0) for k, v in result.items() if str(k)}
            except Exception:
                pass
        accounts: dict[str, int] = {}
        try:
            keys = [
                str(k)
                for k in (await self.sdk.storage.aget_all_keys() or [])
                if str(k).startswith(EVENT_INBOX_KEY) and str(k) != EVENT_INBOX_INDEX_KEY
            ]
        except Exception:
            keys = [EVENT_INBOX_KEY + account] if account else []
        stored_map: dict = {}
        for start in range(0, len(keys), INBOX_INDEX_MULTI_CHUNK):
            stored_map.update(await self.sdk.storage.aget_multi(keys[start : start + INBOX_INDEX_MULTI_CHUNK]))
        for key, stored in stored_map.items():
            if not isinstance(stored, list):
                continue
            accounts[key[len(EVENT_INBOX_KEY) :]] = sum(
                1 for e in stored if isinstance(e, dict) and not e.get("read")
            )
        return accounts

    async def _inbox_entries(self, kind: str = "", account: str = "") -> list:
        """聚合各账户收件箱条目（账户集合来自索引，不触发全表扫描）。

        :param kind: [str] 条目类型过滤（notice/request；空为全部）
        :param account: [str] 账户过滤（空为全部账户）
        :return: [list] 条目列表，附 account 字段，时间倒序
        """
        accounts = await self._inbox_accounts(account)
        owners = [account] if account and account in accounts else ([] if account else sorted(accounts))
        keys = [EVENT_INBOX_KEY + owner for owner in owners]
        stored_map: dict = {}
        for start in range(0, len(keys), INBOX_INDEX_MULTI_CHUNK):
            stored_map.update(await self.sdk.storage.aget_multi(keys[start : start + INBOX_INDEX_MULTI_CHUNK]))
        entries: list = []
        for key, stored in stored_map.items():
            if not isinstance(stored, list):
                continue
            owner = key[len(EVENT_INBOX_KEY) :]
            if account and owner != account:
                continue
            for entry in stored:
                if not isinstance(entry, dict):
                    continue
                if kind and str(entry.get("kind") or "") != kind:
                    continue
                item = dict(entry)
                item["account"] = owner
                entries.append(item)
        entries.sort(key=lambda e: (float(e.get("ts") or 0), str(e.get("id") or "")), reverse=True)
        return entries

    async def inbox_get(self, request):
        """事件收件箱面板：通知/请求列表（聚合多账户），支持类型过滤、offset/cursor 分页。

        默认把当前页标记已读（mark_read=0 关闭）；next_cursor 供下一页取数。
        """
        kind = str(self._query(request, "kind") or "").strip().lower()
        account = str(self._query(request, "account") or "").strip()
        try:
            limit = max(1, min(int(self._query(request, "limit") or 100), 500))
        except ValueError:
            limit = 100
        try:
            offset = max(0, int(self._query(request, "offset") or 0))
        except ValueError:
            offset = 0
        mark_read = str(self._query(request, "mark_read") or "1").strip() not in ("0", "false")
        entries = await self._inbox_entries(kind, account)
        total = len(entries)
        unread = sum(1 for e in entries if not e.get("read"))
        cursor_pos = self._inbox_cursor_decode(str(self._query(request, "cursor") or ""))
        if cursor_pos is not None:
            entries = [e for e in entries if (float(e.get("ts") or 0), str(e.get("id") or "")) < cursor_pos]
            offset = 0
        window = entries[offset : offset + limit] if limit else entries[offset:]
        next_cursor = ""
        if window and len(entries) > offset + len(window):
            next_cursor = self._inbox_cursor_encode(window[-1])
        if mark_read:
            marked: dict[str, set[str]] = {}
            for entry in window:
                if entry.get("read"):
                    continue
                entry["read"] = True
                marked.setdefault(str(entry.get("account") or "default"), set()).add(str(entry.get("id") or ""))
            for inbox_account, ids in marked.items():
                try:
                    changed = False
                    for item in await self.main._inbox_load(inbox_account):
                        if str(item.get("id") or "") in ids and not item.get("read"):
                            item["read"] = True
                            changed = True
                    if changed:
                        await self.main._inbox_save(inbox_account)
                        self._inbox_cache_drop(inbox_account)
                except Exception:
                    pass
        try:
            unread_map = await self._inbox_accounts()
        except Exception:
            unread_map = {}
        return {
            "events": window,
            "total": total,
            "unread": unread,
            "offset": offset,
            "limit": limit,
            "next_cursor": next_cursor,
            "unread_by_account": unread_map,
        }

    @staticmethod
    def _inbox_cursor_encode(entry: dict) -> str:
        """把条目位置编码为不透明分页游标（base64url 的 [ts, id]）。"""
        payload = _json.dumps(
            [float(entry.get("ts") or 0), str(entry.get("id") or "")],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return _base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii")

    @staticmethod
    def _inbox_cursor_decode(token: str) -> tuple[float, str] | None:
        """解析收件箱分页游标；非法输入返回 None。

        :param token: [str] _inbox_cursor_encode 产出的游标
        :return: tuple[float, str] | None (ts, id)；解析失败返回 None
        """
        try:
            data = _json.loads(_base64.urlsafe_b64decode(str(token or "").encode("ascii")).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        if not (isinstance(data, list) and len(data) == 2 and isinstance(data[1], str)):
            return None
        try:
            return (float(data[0]), data[1])
        except (TypeError, ValueError):
            return None

    @api_handler
    async def inbox_read(self, request):
        """标记收件箱已读：ids 指定条目；缺省标记可见范围内全部未读。

        :param request: [Any] 控制台请求，body 支持 account（限定账户）与 ids（条目 id 列表）
        :return: [dict] ok/read（本次标记数）/unread（剩余未读总数）
        """
        body = await read_json(request)
        account = sget(body, "account")
        ids_raw = (body or {}).get("ids")
        wanted = {str(x) for x in ids_raw if str(x)} if isinstance(ids_raw, list) else None
        accounts = await self._inbox_accounts()
        targets = [account] if account else sorted(accounts)
        read_count = 0
        for inbox_account in targets:
            try:
                changed = False
                for item in await self.main._inbox_load(inbox_account):
                    if item.get("read"):
                        continue
                    if wanted is not None and str(item.get("id") or "") not in wanted:
                        continue
                    item["read"] = True
                    changed = True
                    read_count += 1
                if changed:
                    await self.main._inbox_save(inbox_account)
                    self._inbox_cache_drop(inbox_account)
            except Exception:
                continue
        try:
            unread_map = await self._inbox_accounts()
        except Exception:
            unread_map = {}
        return {"ok": True, "read": read_count, "unread": sum(unread_map.values())}

    async def inbox_handle(self, request):
        """面板直接处置请求事件（同意/拒绝）：转调 handle_request 的路由逻辑"""
        body = await request.json()
        entry_id = str((body or {}).get("id") or "")
        action = str((body or {}).get("action") or "accept").lower()
        if action not in ("accept", "reject"):
            return ({"error": "action must be accept/reject"}, 400)
        entry = None
        for candidate in await self._inbox_entries("request", ""):
            if str(candidate.get("id") or "") == entry_id:
                entry = candidate
                break
        if entry is None:
            return ({"error": "request entry not found"}, 404)
        from ...agent.tools import ToolContext
        from ...shared.utils import resolve_account_name
        from ...tools_builtin.erispulse import _request_route_kwargs

        platform = str(entry.get("platform") or "")
        request_id = str(entry.get("request_id") or "")
        account = (
            resolve_account_name(
                self.sdk.adapter.get(platform) if platform else None,
                str(entry.get("account") or ""),
            )
            if platform
            else ""
        )
        ctx = ToolContext(
            main=self.main,
            sdk=self.sdk,
            config=self.main.cfg,
            chat_key=str(entry.get("chat_key") or ""),
            platform=platform,
            user_id=str(entry.get("user_id") or ""),
            origin="dashboard",
        )
        extra = await _request_route_kwargs(
            ctx, account, request_id, str(entry.get("sub_type") or ""), str(entry.get("group_id") or "")
        )
        adapter = self.sdk.adapter.get(platform) if platform else None
        if adapter is None:
            return {"ok": False, "error": texts.t("adapter_not_found", platform=platform)}
        try:
            request_dsl = adapter.Request(request_id)
            if account:
                request_dsl = request_dsl.Using(account)
            operation = getattr(request_dsl, action, None)
            if not callable(operation):
                return {"ok": False, "error": texts.t("request_action_invalid", action=action)}
            result = operation(**extra)
            import inspect as _inspect

            if _inspect.isawaitable(result):
                result = await result
        except Exception as e:
            return {"ok": False, "error": texts.t("request_failed", error=str(e))}
        if utils._send_failed(result):
            return {
                "ok": False,
                "error": texts.t(
                    "request_failed",
                    error=self._request_failure_reason(result) or texts.t("request_platform_rejected"),
                ),
            }
        try:
            inbox_account = str(entry.get("account") or "default")
            for item in await self.main._inbox_load(inbox_account):
                if str(item.get("id") or "") == entry_id:
                    item["read"] = True
            await self.main._inbox_save(inbox_account)
            self._inbox_cache_drop(inbox_account)
        except Exception:
            pass
        await self.main.audit(
            "inbox_handle", {"id": entry_id, "action": action, "platform": platform, "request_id": request_id}
        )
        return {"ok": True, "result": result}

    @staticmethod
    def _request_failure_reason(result: object) -> str:
        """提取 OneBot12 失败响应中的可读原因；缺字段时退回 retcode。"""
        if not isinstance(result, dict):
            return ""
        for key in ("message", "msg", "wording", "error"):
            detail = str(result.get(key) or "").strip()
            if detail:
                return detail
        retcode = result.get("retcode")
        return f"retcode {retcode}" if retcode is not None else ""

    def _inbox_cache_drop(self, account: str) -> None:
        self.main.rt.event_inbox.pop(account, None)

    async def inbox_delete(self, request):
        body = await request.json()
        account = str((body or {}).get("account") or "")
        entry_id = str((body or {}).get("id") or "")
        if not account or not entry_id:
            return ({"error": "account/id required"}, 400)
        key = EVENT_INBOX_KEY + account
        stored = await self.sdk.storage.aget(key)
        if not isinstance(stored, list):
            return {"ok": False}
        kept = [e for e in stored if not (isinstance(e, dict) and str(e.get("id") or "") == entry_id)]
        if len(kept) == len(stored):
            return {"ok": False}
        await self.sdk.storage.aset(key, kept)
        self._inbox_cache_drop(account)
        await self._inbox_index_sync(account)
        return {"ok": True}

    async def inbox_clear(self, request):
        body = await request.json()
        account = str((body or {}).get("account") or "")
        if account:
            await self.sdk.storage.aset(EVENT_INBOX_KEY + account, [])
            self._inbox_cache_drop(account)
            await self._inbox_index_sync(account)
            return {"ok": True}
        try:
            keys = [
                str(k) for k in (await self.sdk.storage.aget_all_keys() or []) if str(k).startswith(EVENT_INBOX_KEY)
            ]
        except Exception:
            keys = []
        cleared = 0
        for key in keys:
            if key == EVENT_INBOX_INDEX_KEY:
                continue
            await self.sdk.storage.aset(key, [])
            self._inbox_cache_drop(key[len(EVENT_INBOX_KEY) :])
            cleared += 1
        await self.sdk.storage.aset(EVENT_INBOX_INDEX_KEY, {"accounts": {}})
        return {"ok": True, "cleared": cleared}

    async def _inbox_index_sync(self, account: str) -> None:
        """把某账户收件箱的未读数同步进账户索引（面板侧删除/清空后调用）。"""
        sync = getattr(self.main, "_inbox_index_sync", None)
        if callable(sync):
            try:
                await sync(account)
                return
            except Exception:
                pass
        accounts = await self._inbox_accounts()
        accounts[str(account or "default")] = 0
        await self.sdk.storage.aset(EVENT_INBOX_INDEX_KEY, {"accounts": accounts})

    async def _accounts_overview(self, sessions: list) -> dict:
        counts: dict[str, dict] = {}
        for s in sessions:
            key = str(s.get("chat_key") or "")
            if "@" not in key or key.startswith("sub:"):
                continue
            base, _, acct = key.rpartition("@")
            if not acct or base.startswith("sub:"):
                continue
            platform = base.split(":", 1)[0] or "?"
            entry = counts.setdefault(acct, {"account": acct, "platforms": set(), "sessions": 0})
            entry["platforms"].add(platform)
            entry["sessions"] += 1
        adapters: list[dict] = []
        try:
            names = list(self.sdk.adapter.list_registered() or [])
        except Exception:
            names = []
        display_names: dict = {}
        summary: dict = {}
        try:
            summary = self.sdk.adapter.get_status_summary() or {}
        except Exception:
            summary = {}
        adapters_summary = summary.get("adapters") or {}
        for name in names:
            info = adapters_summary.get(str(name)) or {}
            bots_raw = info.get("bots") or {}
            bots = []
            for bot_id, meta in bots_raw.items():
                meta = meta if isinstance(meta, dict) else {}
                bots.append(
                    {
                        "id": str(bot_id),
                        "status": str(meta.get("status") or ""),
                        "last_active": meta.get("last_active"),
                        "nickname": str((meta.get("info") or {}).get("nickname") or ""),
                    }
                )
            adapters.append(
                {
                    "platform": str(name),
                    "status": str(info.get("status") or ""),
                    "enabled": bool(info.get("enabled", True)),
                    "bots": bots,
                    "persona": "",
                }
            )
        for platform_name, info in adapters_summary.items():
            if str(platform_name) in names or not isinstance(info, dict):
                continue
            adapters.append(
                {
                    "platform": str(platform_name),
                    "status": str(info.get("status") or ""),
                    "enabled": bool(info.get("enabled", False)),
                    "bots": [],
                    "persona": "",
                }
            )
        adapter_accounts: dict[str, list[str]] = {}
        try:
            for name in names:
                adapter = self.sdk.adapter.get(str(name))
                accounts_cfg = getattr(adapter, "accounts", None) if adapter is not None else None
                if isinstance(accounts_cfg, dict):
                    adapter_accounts[str(name)] = [str(k) for k in accounts_cfg if str(k)]
                    for acct_name, cfg in accounts_cfg.items():
                        bot_id = getattr(cfg, "bot_id", None)
                        if bot_id:
                            display_names[str(bot_id)] = str(acct_name)
        except Exception:
            adapter_accounts = {}
        persona_by_key: dict[str, str] = {}
        try:
            for bind_key, persona_id in (await self.main.personas.abindings() or {}).items():
                persona_by_key[str(bind_key)] = str(persona_id)
        except Exception:
            persona_by_key = {}
        for a in adapters:
            a["persona"] = persona_by_key.get(a["platform"] + ":*", "")
        merged: dict[str, dict] = {}
        for entry in counts.values():
            acct = entry["account"]
            canonical = display_names.get(acct, acct)
            slot = merged.setdefault(
                canonical,
                {"account": canonical, "platforms": set(), "sessions": 0, "aliases": set()},
            )
            slot["platforms"] |= entry["platforms"]
            slot["sessions"] += entry["sessions"]
            slot["aliases"].add(acct)
        for platform, accts in adapter_accounts.items():
            for acct in accts:
                if acct in merged:
                    merged[acct]["platforms"].add(platform)
                    continue
                merged[acct] = {
                    "account": acct,
                    "platforms": {platform},
                    "sessions": 0,
                    "aliases": {acct},
                }
        accounts = []
        for slot in sorted(merged.values(), key=lambda x: (-x["sessions"], x["account"])):
            acct = slot["account"]
            platforms = sorted(slot["platforms"])
            persona = ""
            for alias in [acct, *sorted(slot["aliases"])]:
                persona = persona_by_key.get("@" + alias, "")
                if persona:
                    break
            if not persona:
                for platform in platforms:
                    persona = persona_by_key.get(f"{platform}:*", "")
                    if persona:
                        break
            accounts.append(
                {
                    "account": acct,
                    "platforms": platforms,
                    "sessions": slot["sessions"],
                    "persona": persona,
                }
            )
        return {
            "adapters": adapters,
            "accounts": accounts,
            "display_names": display_names,
        }

    async def _identity_suggestions(self, sessions: list) -> list:

        try:
            mapped = set((await self.main.sessions.identity_map()).keys())
        except Exception:
            mapped = set()
        seen: dict[str, dict] = {}
        found: list = []
        for s in sessions:
            key = strip_isolation(str(s.get("chat_key") or ""))
            base = key.rsplit("@", 1)[0] if "@" in key.rsplit(":", 2)[-1] else key
            parts = base.split(":", 2)
            if len(parts) < 3:
                continue
            platform, dtype, tid = parts[0], parts[1], parts[2]
            if dtype not in ("private", "group") or not tid:
                continue
            slot = f"{dtype}:{tid}"
            first = seen.get(slot)
            if (
                first
                and first["platform"] != platform
                and first["key"] != key
                and first["key"] not in mapped
                and key not in mapped
            ):
                found.append({"source": first["key"], "target": key, "detail": slot})
            elif not first:
                seen[slot] = {"platform": platform, "key": key}
        return found[:8]

    async def identity_merge_account(self, request):
        """账户级批量归并：把 @from 账户名下的全部会话迁到 @to（历史/人格/记忆合并）。"""
        body = await request.json() or {}
        platform = str(body.get("platform") or "").strip()
        from_acct = str(body.get("from") or "").strip()
        to_acct = str(body.get("to") or "").strip()
        mode = str(body.get("mode") or "merge").strip().lower()
        if not platform or not from_acct or not to_acct or from_acct == to_acct:
            return ({"error": "platform/from/to required and from != to"}, 400)
        if mode not in ("merge", "overwrite"):
            return ({"error": "mode must be merge or overwrite"}, 400)
        migrated, failed = 0, []
        for session in await self.main.sessions.list_sessions():
            key = str(session.get("chat_key") or "")
            if not key.startswith(f"{platform}:") or not key.endswith(f"@{from_acct}"):
                continue
            target = key[: -len(f"@{from_acct}")] + f"@{to_acct}"
            summary = await self.main.sessions.migrate_identity(key, target, mode)
            if summary.get("ok"):
                migrated += 1
            else:
                failed.append({"chat_key": key, "error": summary.get("error")})
        return {"ok": not failed, "migrated": migrated, "failed": failed}
