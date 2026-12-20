"""运维 API：用量、成本与运行态。"""

from __future__ import annotations

from ...shared.constants import COSTS_HISTORY_DAYS, USAGE_RECORDS_MAX_BLOBS
from ..host import DashboardHost


class UsageApiMixin(DashboardHost):
    async def usage_records_get(self, request):
        """AI 活动流水：最近活跃会话的 assistant 条目合并倒序（执行记录页数据源）。

        会话顺序来自元数据索引；会话 blob 读取数受 USAGE_RECORDS_MAX_BLOBS 约束，
        凑满 limit 且更靠后的会话不可能更新时提前停止。
        """
        try:
            limit = max(1, min(int(self._query(request, "limit") or 60), 200))
        except ValueError:
            limit = 60
        items = []
        reads = 0
        for session in await self.main.sessions.list_sessions():
            key = str(session.get("chat_key") or "")
            if key.startswith("sub:"):
                continue
            if reads >= USAGE_RECORDS_MAX_BLOBS:
                break
            if len(items) >= limit:
                oldest = min(float(item.get("ts") or 0) for item in items)
                if float(session.get("updated") or 0) < oldest:
                    break
            reads += 1
            try:
                contexts = await self.main.sessions.get_contexts(key)
            except Exception:
                continue
            name = str(session.get("name") or key)
            for entry in contexts[-6:]:
                if not isinstance(entry, dict) or entry.get("role") != "assistant":
                    continue
                meta = entry.get("meta") if isinstance(entry.get("meta"), dict) else {}
                usage = meta.get("usage") if isinstance(meta.get("usage"), dict) else {}
                preview = self.main.sessions._text_of(entry.get("content"))
                items.append(
                    {
                        "chat_key": key,
                        "name": name,
                        "ts": float(entry.get("ts") or 0),
                        "model": str(meta.get("model") or ""),
                        "tokens": usage.get("total_tokens"),
                        "preview": str(preview)[:140],
                    }
                )
        items.sort(key=lambda x: x.get("ts") or 0, reverse=True)
        return {"items": items[:limit]}

    async def usage_get(self, request):
        retention = int(getattr(self.main.cfg, "usage_retention_days", 14) or 14)
        try:
            days = int(self._query(request, "days") or 14)
        except ValueError:
            days = 14
        days = max(1, min(days, retention or 14))
        try:
            flow_days = int(self._query(request, "flow") or 2)
        except ValueError:
            flow_days = 2
        return {
            "days": await self.main._usage_history(days),
            "limit": int(getattr(self.main.cfg, "daily_token_limit", 0) or 0),
            "user_limit": int(getattr(self.main.cfg, "user_daily_budget", 0) or 0),
            "flow": await self.main._usage_flow(flow_days) if flow_days > 0 else [],
        }

    async def costs_get(self, request):
        """成本估算：按模型单价折算最近 COSTS_HISTORY_DAYS 天的用量历史（单次批量读取）。"""
        prices = {str(k).lower(): v for k, v in self.main.pool.model_costs().items()}
        daily: list[dict] = []
        by_model: dict[str, float] = {}
        total = 0.0
        for day in await self.main._usage_history(COSTS_HISTORY_DAYS):
            day_cost = 0.0
            for model_id, usage in (day.get("by_model") or {}).items():
                price = prices.get(str(model_id).lower())
                if not price or not isinstance(usage, dict):
                    continue
                cost = (int(usage.get("in", 0) or 0) / 1e6) * price["input"] + (
                    int(usage.get("out", 0) or 0) / 1e6
                ) * price["output"]
                day_cost += cost
                by_model[str(model_id)] = by_model.get(str(model_id), 0.0) + cost
            daily.append({"date": day.get("date"), "cost": round(day_cost, 4)})
            total += day_cost
        return {
            "daily": daily,
            "by_model": {k: round(v, 4) for k, v in sorted(by_model.items(), key=lambda kv: -kv[1])},
            "total": round(total, 4),
        }

    async def running_get(self, request):
        """运行流列表：默认只含运行中；include_finished=1 附带保留期内的已结束流。"""
        include_finished = str(self._query(request, "include_finished") or "").strip() == "1"
        return {"running": self._live.overview(include_finished=include_finished)}

    async def participation_get(self, request):
        status = getattr(self.main, "participation_status", None)
        if status is None:
            return {"enabled": False, "providers": [], "budget": {}, "decisions": []}
        try:
            return await status()
        except Exception as e:
            self.main.logger.debug(f"participation_status failed: {e}")
            return {"enabled": False, "providers": [], "budget": {}, "decisions": [], "error": str(e)}
