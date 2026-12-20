"""用量记账：按日记录 token、调用数、会话与模型用量。"""

from __future__ import annotations

import time
from datetime import datetime, timedelta

from .host import ChatHost
from ..shared import texts, utils

USAGE_LAST_PRUNE_KEY = "QvQChat:usage:last_prune"


class UsageMixin(ChatHost):
    """Main 的用量记账 mixin。依赖宿主提供 self.sdk / self.cfg / self.logger。"""

    async def _usage_today(self) -> dict:
        data = await self.sdk.storage.aget(f"QvQChat:usage:{time.strftime('%Y-%m-%d')}", {})
        return data if isinstance(data, dict) else {}

    async def record_usage(self, chat_key: str, usage: dict, model: str = "", origin: str = "") -> None:
        try:
            today = time.strftime("%Y-%m-%d")
            key = f"QvQChat:usage:{today}"
            tokens = int(usage.get("total_tokens", 0) or 0)
            user_id = str(usage.get("user_id") or "")
            origin = str(origin or "chat")

            def _merge(data: dict) -> dict:
                if not isinstance(data, dict):
                    data = {}
                data["tokens"] = int(data.get("tokens", 0) or 0) + tokens
                data["calls"] = int(data.get("calls", 0) or 0) + 1
                by_chat = data.get("by_chat")
                if not isinstance(by_chat, dict):
                    by_chat = {}
                by_chat[chat_key] = int(by_chat.get(chat_key, 0) or 0) + tokens
                data["by_chat"] = by_chat
                if user_id:
                    by_user = data.get("by_user")
                    if not isinstance(by_user, dict):
                        by_user = {}
                    by_user[user_id] = int(by_user.get(user_id, 0) or 0) + tokens
                    data["by_user"] = by_user
                by_origin = data.get("by_origin")
                if not isinstance(by_origin, dict):
                    by_origin = {}
                o_entry = by_origin.get(origin)
                o_entry = {"tokens": 0, "calls": 0} if not isinstance(o_entry, dict) else o_entry
                o_entry["tokens"] = int(o_entry.get("tokens", 0) or 0) + tokens
                o_entry["calls"] = int(o_entry.get("calls", 0) or 0) + 1
                by_origin[origin] = o_entry
                data["by_origin"] = by_origin
                if model:
                    by_model = data.get("by_model")
                    if not isinstance(by_model, dict):
                        by_model = {}
                    entry = by_model.get(model)
                    entry = {"tokens": 0, "in": 0, "out": 0} if not isinstance(entry, dict) else entry
                    entry["tokens"] = int(entry.get("tokens", 0) or 0) + tokens
                    entry["in"] = int(entry.get("in", 0) or 0) + int(usage.get("prompt_tokens", 0) or 0)
                    entry["out"] = int(entry.get("out", 0) or 0) + int(usage.get("completion_tokens", 0) or 0)
                    by_model[model] = entry
                    data["by_model"] = by_model
                return data

            data = await utils.storage_aupdate(self.sdk, key, _merge, {})
            await self._append_flow(today, chat_key, origin, model, usage)
            await self._prune_usage(today)
            await self._usage_warn_check(chat_key, int(data.get("tokens", 0) or 0), today)
            execution = getattr(self, "execution", None)
            if execution is not None:
                await execution.emit("usage.changed", "", {"chat_key": chat_key})
        except Exception as e:
            self.logger.debug(f"record_usage failed: {e}")

    async def _append_flow(self, today: str, chat_key: str, origin: str, model: str, usage: dict) -> None:
        flow_key = f"QvQChat:usageflow:{today}"

        def _append(flow) -> list:
            if not isinstance(flow, list):
                flow = []
            flow.append(
                {
                    "ts": utils.now_ts(),
                    "chat_key": chat_key,
                    "origin": origin,
                    "model": model,
                    "in": int(usage.get("prompt_tokens", 0) or 0),
                    "out": int(usage.get("completion_tokens", 0) or 0),
                }
            )
            cap = int(getattr(self.cfg, "usage_flow_limit", 500) or 0)
            if cap > 0 and len(flow) > cap:
                flow = flow[-cap:]
                flow[0]["truncated"] = True
            return flow

        try:
            await utils.storage_aupdate(self.sdk, flow_key, _append, [])
        except Exception as e:
            self.logger.debug(f"usage flow append failed: {e}")

    async def _usage_warn_check(self, chat_key: str, tokens_today: int, today: str) -> None:
        limit = int(getattr(self.cfg, "daily_token_limit", 0) or 0)
        warn_at = int(getattr(self.cfg, "usage_warn_at", 80) or 0)
        if limit <= 0 or warn_at <= 0:
            return
        pct = tokens_today * 100 // limit
        marker_key = f"QvQChat:usage:warned:{today}"
        crossed: list = []

        def _mark(warned) -> dict:
            if not isinstance(warned, dict):
                warned = {}
            if pct >= 100 and not warned.get("100"):
                warned["100"] = True
                crossed.append(("100", texts.t("usage_warn_100", limit=limit)))
            elif pct >= warn_at and not warned.get(str(warn_at)):
                warned[str(warn_at)] = True
                crossed.append((str(warn_at), texts.t("usage_warn_80", at=warn_at, pct=pct, limit=limit)))
            return warned

        try:
            await utils.storage_aupdate(self.sdk, marker_key, _mark, {})
        except Exception as e:
            self.logger.debug(f"usage warn marker failed: {e}")
            return
        if not crossed:
            return
        logger = self.logger
        for _, message in crossed:
            logger.info(f"usage warn: {message}")
        main = getattr(self, "main", None)
        sender = getattr(main, "speak", None) if main is not None else None
        if callable(sender):
            coro = sender(chat_key, reason="usage warn", prompt=message)
            spawn = getattr(main, "spawn", None) if main is not None else None
            if not callable(spawn):
                spawn = getattr(self, "spawn", None)
            try:
                if callable(spawn):
                    spawn(coro)
                else:
                    coro.close()
                    logger.debug("usage warn skipped: no task spawner")
            except Exception as e:
                coro.close()
                logger.warning(f"usage warn spawn failed: {e}")

    async def _prune_usage(self, today: str) -> None:
        days = int(getattr(self.cfg, "usage_retention_days", 14) or 0)
        if days <= 0:
            return
        if await self.sdk.storage.aget(USAGE_LAST_PRUNE_KEY, "") == today:
            return
        try:
            cutoff = datetime.strptime(today, "%Y-%m-%d") - timedelta(days=days)
        except ValueError:
            return
        stale: list[str] = []
        for key in await self.sdk.storage.aget_all_keys():
            if isinstance(key, str) and key.startswith("QvQChat:usage:"):
                date_part = key.rsplit(":", 1)[-1]
                try:
                    if datetime.strptime(date_part, "%Y-%m-%d") < cutoff:
                        stale.append(key)
                except ValueError:
                    continue
        if stale:
            await self.sdk.storage.adelete_multi(stale)
        await self.sdk.storage.aset(USAGE_LAST_PRUNE_KEY, today)

    async def _usage_history(self, days: int = 14) -> list[dict]:
        """逐日用量历史：单次批量读取全部日期键。

        :param days: [int] 取最近天数（含今天）
        :return: [list[dict]] 每日 {date, tokens, calls, by_chat, by_model, by_user, by_origin}
        """
        dates = [(datetime.now() - timedelta(days=offset)).strftime("%Y-%m-%d") for offset in range(days - 1, -1, -1)]
        keys = [f"QvQChat:usage:{date}" for date in dates]
        values = await self.sdk.storage.aget_multi(keys) if keys else {}
        history = []
        for date in dates:
            data = values.get(f"QvQChat:usage:{date}")
            if not isinstance(data, dict):
                data = {}
            history.append(
                {
                    "date": date,
                    "tokens": int(data.get("tokens", 0) or 0),
                    "calls": int(data.get("calls", 0) or 0),
                    "by_chat": data.get("by_chat", {}),
                    "by_model": data.get("by_model", {}),
                    "by_user": data.get("by_user", {}),
                    "by_origin": data.get("by_origin", {}),
                }
            )
        return history

    async def _usage_flow(self, days: int = 7) -> list[dict]:
        keys = [(datetime.now() - timedelta(days=offset)).strftime("%Y-%m-%d") for offset in range(days)]
        rows_map = await self.sdk.storage.aget_multi([f"QvQChat:usageflow:{d}" for d in keys])
        flow: list[dict] = []
        for d in keys:
            rows = (rows_map or {}).get(f"QvQChat:usageflow:{d}")
            if isinstance(rows, list):
                flow.extend(rows)
        return flow
