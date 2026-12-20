"""5.0 启动数据迁移：把 4.x 遗留的存储形态归一化为当前形态，并产出可查询的报告。"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any, Awaitable, Callable

from ..shared import utils
from ..shared.constants import UI_DEFAULTS_KEY
from ..shared.version import __version__

_LEGACY_UPLOAD_RE = re.compile(r"data[\\/]+QvQChat[\\/]+uploads[\\/]+([^\s（(\"'<>]+)")

MIGRATION_REPORT_KEY = "QvQChat:migrations:report"
MIGRATION_STATE_KEY = "QvQChat:migrations:state"

__all__ = ["LegacyMigrator", "MIGRATION_REPORT_KEY", "MIGRATION_STATE_KEY"]


class LegacyMigrator:
    """按固定顺序执行遗留数据迁移步骤。

    :param main: 模块主编排器，需具备 sdk / pool / personas / conversations
    """

    def __init__(self, main: Any):
        self.main = main
        self.sdk = main.sdk

    def _steps(self) -> tuple[tuple[str, Callable[[], Awaitable[dict]]], ...]:
        return (
            ("models_legacy", self._step_models_legacy),
            ("persona_mirror", self._step_persona_mirror),
            ("policy_defaults", self._step_policy_defaults),
            ("legacy_uploads", self._step_legacy_uploads),
            ("conv_state", self._step_conv_state),
            ("conv_index", self._step_conv_index),
            ("conv_meta", self._step_conv_meta),
            ("mcp_transport", self._step_mcp_transport),
            ("ui_defaults", self._step_ui_defaults),
        )

    async def run(self, trigger: str = "manual") -> dict:
        """执行全部步骤并落盘报告。

        :param trigger: [str] startup / manual，写入报告供面板区分触发来源
        :return: [dict] {at, trigger, version, steps: [{id, status, changed, at, detail}]}
        """
        steps: list[dict] = []
        for step_id, step in self._steps():
            at = utils.now_ts()
            try:
                detail = await step() or {}
                status = "ok"
                changed = int(detail.get("changed", 0) or 0)
            except Exception as e:
                status, changed, detail = "error", 0, {"error": str(e)}
            steps.append({"id": step_id, "status": status, "changed": changed, "at": at, "detail": detail})
        report = {"at": utils.now_ts(), "trigger": trigger, "version": __version__, "steps": steps}
        state = await self.sdk.storage.aget(MIGRATION_STATE_KEY, {})
        if not isinstance(state, dict):
            state = {}
        for item in steps:
            state[item["id"]] = {
                "status": item["status"],
                "changed": item["changed"],
                "at": item["at"],
                "trigger": trigger,
            }
        await self.sdk.storage.aset(MIGRATION_REPORT_KEY, report)
        await self.sdk.storage.aset(MIGRATION_STATE_KEY, state)
        return report

    async def _step_models_legacy(self) -> dict:
        from ..engine.catalog import LEGACY_KEY, POOL_KEY

        providers = await self.sdk.storage.aget(POOL_KEY, [])
        if isinstance(providers, list) and providers:
            return {"changed": 0}
        legacy = await self.sdk.storage.aget(LEGACY_KEY, [])
        models = [item for item in legacy if isinstance(item, dict)] if isinstance(legacy, list) else []
        if not models:
            return {"changed": 0}
        first = models[0]
        provider = {
            "id": "custom",
            "name": "Custom",
            "base_url": str(first.get("base_url") or "") or "https://api.openai.com/v1",
            "api_key": str(first.get("api_key") or ""),
            "models": [
                {
                    "id": str(item.get("model") or ""),
                    "enabled": True,
                    "temperature": item.get("temperature"),
                    "max_tokens": item.get("max_tokens"),
                }
                for item in models
            ],
        }
        await self.main.pool.save_provider(provider)
        return {"changed": 1, "models": len(provider["models"])}

    async def _step_persona_mirror(self) -> dict:
        moved = await self.main.personas.migrate_state_mirror()
        return {"changed": moved}

    async def _step_policy_defaults(self) -> dict:
        from ..conversation.policy import migrate_legacy_policy_defaults

        removed = await migrate_legacy_policy_defaults(self.sdk)
        return {"changed": removed}

    @staticmethod
    def _legacy_upload_root() -> Path:
        return Path("data/QvQChat/uploads")

    async def _step_legacy_uploads(self) -> dict:
        from ..agent.tools import ToolContext
        from ..conversation.repository import CONV_PREFIX
        from ..tools_builtin.files import sandbox_root

        legacy_root = self._legacy_upload_root()
        if not legacy_root.is_dir():
            return {"changed": 0, "missing": 0}
        keys = [
            key
            for key in await self.sdk.storage.aget_all_keys()
            if isinstance(key, str) and key.startswith(CONV_PREFIX)
        ]
        values = await self.sdk.storage.aget_multi(keys) if keys else {}
        copied = 0
        missing = 0
        for key, raw in (values or {}).items():
            if not isinstance(raw, dict):
                continue
            contexts = raw.get("contexts")
            if not isinstance(contexts, list):
                continue
            text = "\n".join(utils.content_text(item.get("content")) for item in contexts if isinstance(item, dict))
            names = {match.group(1) for match in _LEGACY_UPLOAD_RE.finditer(text)}
            if not names:
                continue
            chat_key = key[len(CONV_PREFIX) :] if key.startswith(CONV_PREFIX) else key
            target_dir = await asyncio.to_thread(
                sandbox_root, ToolContext(main=self.main, config=self.main.cfg, chat_key=chat_key)
            )
            target_dir = target_dir / "uploads"
            for name in names:
                source = legacy_root / name
                if not source.is_file():
                    missing += 1
                    continue
                target = target_dir / name
                if target.exists():
                    continue
                try:
                    target_dir.mkdir(parents=True, exist_ok=True)
                    await asyncio.to_thread(target.write_bytes, source.read_bytes())
                    copied += 1
                except OSError:
                    missing += 1
        return {"changed": copied, "missing": missing}

    async def _step_conv_state(self) -> dict:
        from ..conversation.repository import CONV_PREFIX, SessionRepository

        keys = [
            key
            for key in await self.sdk.storage.aget_all_keys()
            if isinstance(key, str) and key.startswith(CONV_PREFIX)
        ]
        values = await self.sdk.storage.aget_multi(keys) if keys else {}
        changed = 0
        for key, raw in (values or {}).items():
            if not isinstance(raw, dict):
                continue
            before = json.dumps(raw, ensure_ascii=False, sort_keys=True, default=str)
            normalized = SessionRepository._normalize_state(dict(raw))
            after = json.dumps(normalized, ensure_ascii=False, sort_keys=True, default=str)
            if after != before:
                await self.sdk.storage.aset(key, normalized)
                changed += 1
        return {"changed": changed, "scanned": len(keys)}

    async def _step_conv_index(self) -> dict:
        repo = self.main.conversations.repository
        before = await repo.a_index_load()
        await repo.rebuild_index()
        after = await repo.a_index_load()
        changed = 1 if before is None or before != after else 0
        return {"changed": changed, "keys": len(after or [])}

    async def _step_conv_meta(self) -> dict:
        """为缺元数据的会话回填 `QvQChat:conv_meta:<chat_key>`（会话列表索引化）。"""
        from ..conversation.repository import SessionRepository
        from ..conversation.service import CONV_PREFIX
        from ..shared.constants import CONV_META_PREFIX, SESSION_META_MULTI_CHUNK

        conv_keys = [
            key
            for key in await self.sdk.storage.aget_all_keys()
            if isinstance(key, str) and key.startswith(CONV_PREFIX)
        ]
        meta_keys = {
            key
            for key in await self.sdk.storage.aget_all_keys()
            if isinstance(key, str) and key.startswith(CONV_META_PREFIX)
        }
        missing = [key for key in conv_keys if CONV_META_PREFIX + key[len(CONV_PREFIX) :] not in meta_keys]
        values: dict = {}
        for start in range(0, len(missing), SESSION_META_MULTI_CHUNK):
            values.update(await self.sdk.storage.aget_multi(missing[start : start + SESSION_META_MULTI_CHUNK]))
        backfilled: dict = {}
        for key, raw in values.items():
            if not isinstance(raw, dict):
                continue
            chat_key = key[len(CONV_PREFIX) :]
            state = SessionRepository._normalize_state(dict(raw))
            backfilled[CONV_META_PREFIX + chat_key] = SessionRepository.build_meta(chat_key, state)
        items = list(backfilled.items())
        for start in range(0, len(items), SESSION_META_MULTI_CHUNK):
            await self.sdk.storage.aset_multi(dict(items[start : start + SESSION_META_MULTI_CHUNK]))
        if backfilled:
            repo = getattr(self.main.conversations, "repository", None)
            if repo is not None:
                repo.index.invalidate()
        return {"changed": len(backfilled), "scanned": len(conv_keys)}

    async def _step_mcp_transport(self) -> dict:
        from ..bridge.mcp import SERVERS_KEY

        servers = await self.sdk.storage.aget(SERVERS_KEY, [])
        if not isinstance(servers, list):
            return {"changed": 0}
        out: list = []
        changed = 0
        for entry in servers:
            if not isinstance(entry, dict):
                out.append(entry)
                continue
            item = dict(entry)
            transport = str(item.get("transport") or "").lower()
            if transport not in ("stdio", "http"):
                item["transport"] = (
                    "http" if str(item.get("url") or "") and not str(item.get("command") or "") else "stdio"
                )
                changed += 1
            out.append(item)
        if changed:
            await self.sdk.storage.aset(SERVERS_KEY, out)
        return {"changed": changed, "servers": len(out)}

    async def _step_ui_defaults(self) -> dict:

        raw = await self.sdk.storage.aget(UI_DEFAULTS_KEY, None)
        if raw is None:
            return {"changed": 0}
        normalized = dict(raw) if isinstance(raw, dict) else {}
        changed = 0 if isinstance(raw, dict) else 1
        for field in ("density", "model", "effort"):
            if field not in normalized or isinstance(normalized[field], str):
                continue
            value = normalized[field]
            if value is None:
                normalized.pop(field, None)
            else:
                normalized[field] = str(value)
            changed += 1
        if changed:
            await self.sdk.storage.aset(UI_DEFAULTS_KEY, normalized)
        return {"changed": changed}
