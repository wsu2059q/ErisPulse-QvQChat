"""运维 API：审计记录。"""

from __future__ import annotations

import base64 as _base64
import json as _json

from ..host import DashboardHost
from .common import AUDIT_STORAGE_KEY


class AuditApiMixin(DashboardHost):
    async def audit_get(self, request):
        """审计记录：最新在前；blob 单次读取，支持 before_ts 过滤与 cursor 分页。

        cursor 为 base64url 的原始序号（append-only 列表中的位置），追加不影响已发游标。
        """
        entries = await self.main.sdk.storage.aget(AUDIT_STORAGE_KEY, [])
        if not isinstance(entries, list):
            entries = []
        limit = 200
        try:
            limit = max(1, min(int(self._query(request, "limit") or 200), 500))
        except Exception:
            limit = 200
        try:
            offset = max(0, int(self._query(request, "offset") or 0))
        except Exception:
            offset = 0
        try:
            before_ts = float(self._query(request, "before_ts") or 0)
        except (TypeError, ValueError):
            before_ts = 0.0
        tool = str(self._query(request, "tool") or "").strip()
        keyword = str(self._query(request, "keyword") or "").strip().lower()
        since = self._query(request, "since") or ""
        until = self._query(request, "until") or ""
        cursor_index = self._audit_cursor_decode(str(self._query(request, "cursor") or ""))
        if cursor_index is not None:
            # 游标给出下一页的独占上界（原始列表序号）；切掉该序号及之后（含游标后新追加的记录）
            entries = entries[: max(0, min(cursor_index, len(entries)))]
            offset = 0

        def _hit(e) -> bool:
            if tool and str(e.get("tool") or "") != tool:
                return False
            if keyword:
                blob = " ".join(str(e.get(k) or "") for k in ("tool", "detail", "user_id", "chat_key")).lower()
                if keyword not in blob:
                    return False
            ts = float(e.get("ts") or 0)
            if since and ts < float(since):
                return False
            if until and ts > float(until):
                return False
            return not (before_ts > 0 and ts >= before_ts)

        if tool or keyword or since or until or before_ts > 0:
            entries = [e for e in entries if isinstance(e, dict) and _hit(e)]
        newest_first = list(reversed(entries))
        total = len(newest_first)
        page = newest_first[offset : offset + limit]
        next_cursor = ""
        if page and total > offset + len(page):
            next_cursor = self._audit_cursor_encode(len(entries) - offset - len(page))
        return {
            "entries": page,
            "total": total,
            "offset": offset,
            "limit": limit,
            "next_cursor": next_cursor,
        }

    @staticmethod
    def _audit_cursor_encode(next_index: int) -> str:
        """把下一页的独占上界编码为不透明游标（base64url 的原始列表序号）。"""
        payload = _json.dumps([max(0, int(next_index))], separators=(",", ":"))
        return _base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii")

    @staticmethod
    def _audit_cursor_decode(token: str) -> int | None:
        """解析审计分页游标为下一页的独占上界序号；非法输入返回 None。

        :param token: [str] _audit_cursor_encode 产出的游标
        :return: [int | None] 原始列表序号；解析失败返回 None
        """
        try:
            data = _json.loads(_base64.urlsafe_b64decode(str(token or "").encode("ascii")).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        if not (isinstance(data, list) and len(data) == 1):
            return None
        try:
            return int(data[0])
        except (TypeError, ValueError):
            return None

    async def audit_delete(self, request):
        """批删/清空审计。indexes 为前端「最新在前」序号；clear=true 清空全部。"""
        body = await request.json()
        entries = await self.main.sdk.storage.aget(AUDIT_STORAGE_KEY, [])
        if not isinstance(entries, list):
            entries = []
        if body.get("clear"):
            removed = len(entries)
            await self.main.sdk.storage.aset(AUDIT_STORAGE_KEY, [])
            return {"ok": True, "removed": removed, "cleared": True}
        indexes = body.get("indexes")
        if not isinstance(indexes, list) or not indexes:
            return ({"error": "indexes required"}, 400)
        total = len(entries)
        drop = set()
        for raw in indexes:
            try:
                newest_idx = int(raw)
            except (TypeError, ValueError):
                continue
            if 0 <= newest_idx < total:
                drop.add(total - 1 - newest_idx)
        if not drop:
            return {"ok": True, "removed": 0}
        kept = [e for i, e in enumerate(entries) if i not in drop]
        await self.main.sdk.storage.aset(AUDIT_STORAGE_KEY, kept)
        return {"ok": True, "removed": total - len(kept)}
