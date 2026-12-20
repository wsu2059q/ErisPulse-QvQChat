"""运维 API：任务、用量、审计、知识库与运行态。"""

from __future__ import annotations

import asyncio

from .host import DashboardHost
from ..shared import texts, utils
from ..runtime.migrations import MIGRATION_REPORT_KEY, MIGRATION_STATE_KEY
from .ops_api.audit import AuditApiMixin
from .ops_api.knowledge import KnowledgeApiMixin
from .ops_api.organize import OrganizeApiMixin
from .ops_api.tasks import TasksApiMixin
from .ops_api.usage import UsageApiMixin

AUDIT_STORAGE_KEY = "QvQChat:audit"


class OpsApiMixin(
    UsageApiMixin,
    TasksApiMixin,
    KnowledgeApiMixin,
    AuditApiMixin,
    OrganizeApiMixin,
):
    """依赖宿主提供 self.main / self.sdk / self._query / self._live。"""


STORAGE_DOMAINS: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = [
    ("sessions", ("QvQChat:conv:", "QvQChat:conv_meta:"), ("QvQChat:conv_index", "QvQChat:routes")),
    ("memories", ("QvQChat:mem:",), ()),
    ("profiles", ("QvQChat:profile:",), ()),
    ("personas", ("QvQChat:binding:",), ("QvQChat:personas", "QvQChat:default_persona")),
    ("knowledge", ("QvQChat:kbvec:",), ("QvQChat:kb",)),
    ("audit", (), ("QvQChat:audit",)),
    ("usage", ("QvQChat:usage:",), ()),
    ("tasks", ("QvQChat:task_runs:",), ("QvQChat:tasks", "QvQChat:task_runs")),
    ("participation", ("QvQChat:participation:",), ()),
    ("shares", (), ("QvQChat:shares",)),
    ("trash", ("QvQChat:trash:",), ()),
    ("recall", ("QvQChat:user_seen:", "QvQChat:recall_last:"), ()),
    ("pending", ("QvQChat:pending_send:", "QvQChat:inflight:"), ()),
    (
        "models",
        (),
        (
            "QvQChat:models",
            "QvQChat:models_enriched_at",
            "QvQChat:modelsdev",
            "QvQChat:providers",
            "QvQChat:model_chain",
        ),
    ),
    ("mcp", (), ("QvQChat:mcp_servers",)),
    ("docs", (), ("QvQChat:docs_meta",)),
    ("settings", (), ("QvQChat:ui_defaults",)),
    ("migrations", ("QvQChat:migrations:",), ()),
]
PROTECTED_KEYS = {"QvQChat:auth_token"}
STORAGE_FILE_DOMAINS = [
    ("uploads", "data/QvQChat/uploads"),
    ("docs_cache", "data/QvQChat/docs"),
    ("work", "data/QvQChat/work"),
]
MAX_ENTRY_CHARS = 200_000


def _kv_size(value) -> int:
    import json as _json

    try:
        return len(_json.dumps(value, ensure_ascii=False, default=str))
    except Exception:
        return len(repr(value))


def _storage_domain_of(key: str) -> str:
    for domain, prefixes, exacts in STORAGE_DOMAINS:
        if key in exacts:
            return domain
        for prefix in prefixes:
            if key.startswith(prefix):
                return domain
    return "other"


class StorageApiMixin(DashboardHost):
    """依赖宿主提供 self.main / self.sdk / self._query。"""

    async def _kv_keys(self) -> list[str]:
        out = []
        for key in await self.sdk.storage.aget_all_keys():
            if isinstance(key, str) and key.startswith("QvQChat:") and key not in PROTECTED_KEYS:
                out.append(key)
        return out

    async def _domain_keys(self, domain: str) -> list[str]:
        if domain in ("uploads", "docs_cache"):
            return []
        return [k for k in await self._kv_keys() if _storage_domain_of(k) == domain]

    def _dir_stats(self, path: str) -> dict:
        from pathlib import Path

        root = Path(path)
        files = bytes_total = 0
        if root.exists():
            for item in root.rglob("*"):
                try:
                    if item.is_file():
                        files += 1
                        bytes_total += item.stat().st_size
                except OSError:
                    continue
        return {"files": files, "bytes": bytes_total}

    async def migrations_get(self, request):
        """遗留数据迁移报告：最近一次运行结果 + 逐步骤最近状态。"""
        return {
            "report": await self.sdk.storage.aget(MIGRATION_REPORT_KEY, None),
            "state": await self.sdk.storage.aget(MIGRATION_STATE_KEY, {}),
        }

    async def migrations_run(self, request):
        """手动执行一次遗留数据迁移（幂等）。"""
        report = await self.main.run_data_migrations("manual")
        changed = sum(int(step.get("changed", 0) or 0) for step in report.get("steps", []))
        await self.main.audit("migrations_run", {"changed": changed})
        return {"ok": True, "report": report}

    async def storage_get(self, request):
        import time as _time

        now = _time.time()
        cached = self._storage_overview
        if cached and now - cached[0] < 60:
            return cached[1]
        kv_keys = await self._kv_keys()
        kv_values = await self.sdk.storage.aget_multi(kv_keys) if kv_keys else {}
        stats: dict[str, dict] = {}
        for key in kv_keys:
            domain = _storage_domain_of(key)
            entry = stats.setdefault(domain, {"keys": 0, "bytes": 0})
            entry["keys"] += 1
            try:
                entry["bytes"] += _kv_size(kv_values.get(key))
            except Exception:
                continue
        files = []
        for domain, path in STORAGE_FILE_DOMAINS:
            info = await asyncio.to_thread(self._dir_stats, path)
            info.update({"id": domain, "path": path})
            files.append(info)
        total = sum(v["bytes"] for v in stats.values()) + sum(f["bytes"] for f in files)
        payload = {
            "domains": [
                {"id": domain, "keys": stats[domain]["keys"], "bytes": stats[domain]["bytes"]}
                for domain in sorted(stats, key=lambda d: -stats[d]["bytes"])
            ],
            "files": files,
            "total_bytes": total,
        }
        self._storage_overview = (now, payload)
        return payload

    def _storage_overview_invalidate(self) -> None:
        self._storage_overview = None

    async def storage_keys(self, request):
        domain = self._query(request, "domain") or ""
        if not domain or domain in ("uploads", "docs_cache"):
            return ({"error": "bad domain"}, 400)
        keys = []
        domain_keys = await self._domain_keys(domain)
        values = await self.sdk.storage.aget_multi(domain_keys) if domain_keys else {}
        for key in domain_keys:
            try:
                size = _kv_size(values.get(key))
            except Exception:
                size = 0
            keys.append({"key": key, "bytes": size})
        keys.sort(key=lambda item: (-item["bytes"], item["key"]))
        return {"domain": domain, "keys": keys[:600], "total": len(keys)}

    async def storage_entry(self, request):
        import json as _json

        key = self._query(request, "key") or ""
        if not key or not key.startswith("QvQChat:") or key in PROTECTED_KEYS:
            return ({"error": "bad key"}, 400)
        value = await self.sdk.storage.aget(key, None)
        try:
            text = _json.dumps(value, ensure_ascii=False, indent=1, default=str)
        except Exception:
            text = repr(value)
        truncated = len(text) > MAX_ENTRY_CHARS
        return {"key": key, "value": text[:MAX_ENTRY_CHARS], "truncated": truncated, "bytes": len(text)}

    async def storage_delete(self, request):
        self._storage_overview_invalidate()
        body = await request.json()
        wanted = [str(k) for k in ((body or {}).get("keys") or []) if isinstance(k, str)]
        wanted = [k for k in wanted if k.startswith("QvQChat:") and k not in PROTECTED_KEYS]
        removed = freed = 0
        try:
            values = await self.sdk.storage.aget_multi(wanted) if wanted else {}
            for key, value in values.items():
                freed += _kv_size(value)
            if wanted:
                await self.sdk.storage.adelete_multi(wanted)
            removed = len(wanted)
        except Exception:
            pass
        await self._refresh_model_catalog()
        return {"ok": True, "removed": removed, "freed": freed}

    async def storage_cleanup(self, request):
        """分域清理 / 一键重置。reset=true 时清全部域（keep 列表除外）；否则清 domains 列表。"""
        self._storage_overview_invalidate()
        body = await request.json() or {}
        keep = {str(k) for k in (body.get("keep") or [])}
        if body.get("reset"):
            domains = [d for d, _, _ in STORAGE_DOMAINS if d not in keep] + [
                d for d, _ in STORAGE_FILE_DOMAINS if d not in keep
            ]
        else:
            domains = [str(d) for d in (body.get("domains") or [])]
        removed = freed = 0
        for domain in domains:
            if domain in ("uploads", "docs_cache"):
                removed += await asyncio.to_thread(self._clear_dir, dict(STORAGE_FILE_DOMAINS)[domain])
                continue
            keys = await self._domain_keys(domain)
            if not keys:
                continue
            try:
                values = await self.sdk.storage.aget_multi(keys)
                for key, value in values.items():
                    freed += _kv_size(value)
                await self.sdk.storage.adelete_multi(keys)
                removed += len(keys)
            except Exception:
                continue
        await self._refresh_model_catalog()
        return {"ok": True, "domains": domains, "removed": removed, "freed": freed}

    async def _refresh_model_catalog(self) -> None:
        pool = getattr(self.main, "pool", None)
        warm = getattr(pool, "amigrate_and_refresh", None) if pool is not None else None
        if warm is not None:
            try:
                await warm()
            except Exception as e:
                self.main.logger.debug(f"model catalog refresh failed: {e}")
        personas = getattr(self.main, "personas", None)
        arefresh = getattr(personas, "arefresh", None) if personas is not None else None
        if arefresh is not None:
            try:
                await arefresh()
            except Exception as e:
                self.main.logger.debug(f"persona cache refresh failed: {e}")

    def _clear_dir(self, path: str) -> int:
        from pathlib import Path

        root = Path(path)
        if not root.exists():
            return 0
        count = 0
        for item in root.iterdir():
            try:
                if item.is_dir():
                    import shutil

                    shutil.rmtree(item)
                else:
                    item.unlink()
                count += 1
            except OSError:
                continue
        return count

    async def reset_all(self, request):
        """统一重置：按域清空业务数据，可选把配置恢复出厂默认。"""
        body = await request.json() or {}
        scopes = [str(x) for x in (body.get("scopes") or []) if isinstance(x, str)]
        reset_config = bool(body.get("config")) or "config" in scopes
        known = {d for d, _, _ in STORAGE_DOMAINS}
        scopes = [d for d in scopes if d in known]
        removed = 0
        freed = 0
        for domain in scopes:
            keys = await self._domain_keys(domain)
            if not keys:
                continue
            try:
                values = await self.sdk.storage.aget_multi(keys)
                for value in values.values():
                    freed += _kv_size(value)
                await self.sdk.storage.adelete_multi(keys)
                removed += len(keys)
            except Exception:
                continue
        config_keys: list[str] = []
        if reset_config:
            from ..runtime.config import QvQConfig

            preserved = {"view_token", "admins"}
            defaults = QvQConfig()
            for key, value in vars(defaults).items():
                if key in preserved:
                    continue
                try:
                    self.sdk.config.setConfig(f"QvQChat.{key}", value)
                    config_keys.append(key)
                except Exception:
                    continue
        if scopes or config_keys:
            try:
                await self._refresh_model_catalog()
            except Exception:
                pass
        await self.main.audit("reset_all", {"scopes": scopes, "config": bool(config_keys), "removed": removed})
        return {"ok": True, "scopes": scopes, "removed": removed, "freed": freed, "config_keys": config_keys}

    async def storage_slim(self, request):
        """瘦身：压缩历史消息体积，但保留对话正文。"""
        self._storage_overview_invalidate()
        from ..conversation.service import CONV_PREFIX

        keep = max(6, int(getattr(self.main.cfg, "context_limit", 30) or 30))
        freed = changed = 0
        all_keys = await self._kv_keys()
        conv_keys = [k for k in all_keys if k.startswith(CONV_PREFIX)]
        states = await self.sdk.storage.aget_multi(conv_keys) if conv_keys else {}
        slimmed: dict = {}
        for key, state in states.items():
            if not isinstance(state, dict) or not isinstance(state.get("contexts"), list):
                continue
            contexts = state["contexts"]
            dirty = False
            for idx, entry in enumerate(contexts):
                if not isinstance(entry, dict):
                    continue
                if entry.get("rounds") and entry.get("trace"):
                    freed += _kv_size(entry["trace"])
                    del entry["trace"]
                    dirty = True
                if idx < len(contexts) - keep:
                    if entry.get("rounds"):
                        freed += _kv_size(entry["rounds"])
                        del entry["rounds"]
                        dirty = True
                    if entry.get("trace"):
                        freed += _kv_size(entry["trace"])
                        del entry["trace"]
                        dirty = True
                    content = entry.get("content")
                    if isinstance(content, str) and len(content) > 2000:
                        entry["content"] = content[:1200] + "…[瘦身截断]…" + content[-600:]
                        dirty = True
            if dirty:
                slimmed[key] = state
        if slimmed:
            await self.sdk.storage.aset_multi(slimmed)
            changed = len(slimmed)
        return {"ok": True, "sessions": changed, "freed": freed}
