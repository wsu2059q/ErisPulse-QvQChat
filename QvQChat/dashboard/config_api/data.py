"""配置 API：数据导入导出。"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import re
import zipfile
import time
from dataclasses import fields as dc_fields
from pathlib import Path
from typing import Any

from ..host import DashboardHost
from ..export_jobs import ExportJobs, ExportProgress
from ...shared import texts, utils
from ...runtime.config import QvQConfig
from ...shared.constants import (
    EXPORT_ESTIMATE_BASE_SECS,
    EXPORT_ESTIMATE_KEYS_PER_SEC,
    EXPORT_ESTIMATE_PACK_BYTES_PER_SEC,
    EXPORT_JOB_MAX_KEEP,
    EXPORT_JOB_TTL_SECS,
    EXPORT_READ_CHUNK,
    MODEL_PROBE_LEVELS,
    MODEL_PROBE_LEVEL_TIMEOUT_SECS,
    MODEL_PROBE_MAX_TOKENS,
    TRANSLATE_CACHE_MAX,
    TRANSLATE_ITEMS_MAX,
    TRANSLATE_TEXT_MAX_CHARS,
    TRANSLATE_TIMEOUT_SECS,
)
from ...engine.base import ChatRequest, TaskSpec
from ...extensions.host import POLICY_CONFIG_KEYS
from .common import _sanitize_payload


class DataApiMixin(DashboardHost):
    async def export_data(self, request):
        """同步导出：format 缺省为 JSON，zip 时打包文件域。"""
        qp = getattr(request, "query_params", None)
        qp_get = qp.get if hasattr(qp, "get") else (lambda name, default="": default)
        sanitize, domains, want = self._export_options(
            str(qp_get("sanitize", "") or "") in ("1", "true", "yes"), qp_get("domains", "") or ""
        )
        dump_keys, file_domains = await self._export_dump_keys(want)
        payload = await self._collect_export(dump_keys, want, sanitize, domains)
        if str(qp_get("format", "") or "") != "zip":
            return payload
        data = await asyncio.to_thread(self._export_zip_bytes, payload, sanitize, file_domains, None, None)
        return self._zip_response(data, sanitize)

    @staticmethod
    def _export_options(sanitize: bool, domains_raw) -> tuple[bool, set[str], Any]:
        """解析导出选项。

        :param sanitize: [bool] 是否脱敏
        :param domains_raw: [Any] 逗号分隔的域名字符串或域名字符串列表
        :return: tuple (脱敏开关, 域集合, 按域名判定是否导出的函数)
        """
        items = domains_raw if isinstance(domains_raw, (list, tuple, set)) else str(domains_raw or "").split(",")
        domains = {str(item).strip() for item in items if str(item).strip()}
        want = (lambda section: True) if not domains else (lambda section: section in domains)
        return sanitize, domains, want

    async def _export_dump_keys(self, want) -> tuple[list[str], list[tuple[str, str]]]:
        """挑出参与导出的存储键与文件域。

        :param want: [Callable[[str], bool]] 按域名判定是否导出
        :return: tuple (存储键列表, (域名, 目录) 列表)
        """
        from ..api_ops import PROTECTED_KEYS, STORAGE_FILE_DOMAINS, _storage_domain_of
        from ...conversation.memory import MEM_PREFIX

        dump_keys = []
        for key in await self.sdk.storage.aget_all_keys():
            if not isinstance(key, str) or key in PROTECTED_KEYS:
                continue
            if want(_storage_domain_of(key)) and (key.startswith(MEM_PREFIX) or key.startswith("QvQChat:")):
                dump_keys.append(key)
        file_domains = [item for item in STORAGE_FILE_DOMAINS if want(item[0])]
        return dump_keys, file_domains

    async def _collect_export(self, dump_keys, want, sanitize: bool, domains: set[str], progress=None) -> dict:
        """分批读取存储并组装导出数据。

        :param dump_keys: [list[str]] 参与导出的存储键
        :param want: [Callable[[str], bool]] 按域名判定是否导出
        :param sanitize: [bool] 是否脱敏
        :param domains: [set[str]] 选定的域；为空表示全部
        :param progress: [ExportProgress | None] 传入时按批回报 collect 阶段进度
        :return: [dict] 导出数据
        """
        from ...conversation.memory import MEM_PREFIX

        memory: dict = {}
        storage_dump: dict = {}
        total = max(1, len(dump_keys))
        for start in range(0, len(dump_keys), EXPORT_READ_CHUNK):
            chunk = dump_keys[start : start + EXPORT_READ_CHUNK]
            values = await self.sdk.storage.aget_multi(chunk)
            for key, value in values.items():
                if sanitize and key.startswith("QvQChat:runs:"):
                    continue
                if key.startswith(MEM_PREFIX):
                    if value:
                        memory[key[len(MEM_PREFIX) :]] = value
                else:
                    storage_dump[key] = value
            if progress is not None:
                progress.report("collect", 0.08 + 0.32 * (start + len(chunk)) / total)
        payload = {
            "version": 4,
            "exported_at": utils.now_ts(),
            "sanitize": sanitize,
            "providers": self.main.pool.list_providers() if want("models") else [],
            "chain": self.main.pool.model_chain() if want("models") else [],
            "personas": {
                pid: data for pid, data in ((await self.sdk.storage.aget("QvQChat:personas", {})) or {}).items()
            }
            if want("personas")
            else {},
            "tasks": await self.main.scheduler.list() if want("tasks") else [],
            "memory": memory if want("memory") else {},
            "mcp": await self.main.mcp.list_servers() if want("mcp") else [],
            "skills": await self.main.skills.list_skills() if want("skills") else [],
            "config": self._config_snapshot() if want("config") else {},
            "storage": storage_dump,
        }
        if domains:
            payload["domains"] = sorted(domains)
        if sanitize:
            payload = _sanitize_payload(payload)
        return payload

    async def export_job_create(self, request):
        """创建导出任务：body 的 format（json | zip，缺省 zip）、sanitize、domains。"""
        body = await request.json()
        body = body if isinstance(body, dict) else {}
        fmt = "json" if str(body.get("format") or "zip") == "json" else "zip"
        sanitize, domains, want = self._export_options(bool(body.get("sanitize")), body.get("domains"))
        stamp = time.strftime("%Y%m%d-%H%M%S")
        name = f"qvqchat-export-{stamp}{'-sanitized' if sanitize else ''}.{fmt}"
        media_type = "application/zip" if fmt == "zip" else "application/json"
        job = await self._exports().submit(
            name, media_type, lambda progress: self._export_job_work(progress, fmt, sanitize, domains, want)
        )
        return {"job": job}

    async def export_jobs_list(self, request):
        """导出任务列表（面板轮询）。"""
        return {"jobs": self._exports().views()}

    async def export_job_download(self, request):
        """领取成品：job 为任务号；任务未完成或已过保留期返回 404。"""
        job = self._exports().take(str(self._query(request, "job") or ""))
        if job is None:
            return ({"error": "export job not found or expired"}, 404)
        from starlette.responses import Response

        return Response(
            job.data,
            media_type=job.media_type,
            headers={"Content-Disposition": f"attachment; filename={job.name}"},
        )

    async def export_job_cancel(self, request):
        """取消导出任务或丢弃其成品：body 的 job 为任务号。"""
        body = await request.json()
        ok = self._exports().cancel(str(body.get("job") or "")) if isinstance(body, dict) else False
        return {"ok": ok}

    def _exports(self) -> ExportJobs:
        """导出任务运行器（按需创建，随管理器实例存活）。"""
        jobs = getattr(self, "_export_runner", None)
        if jobs is None:
            jobs = ExportJobs(
                ttl=EXPORT_JOB_TTL_SECS,
                max_keep=EXPORT_JOB_MAX_KEEP,
                spawn=self.main.spawn,
            )
            self._export_runner = jobs
        return jobs

    async def _export_job_work(
        self, progress: ExportProgress, fmt: str, sanitize: bool, domains: set[str], want
    ) -> bytes:
        """导出任务的工作协程：扫描、读取、打包三个阶段回报进度。

        :param progress: [ExportProgress] 进度回报对象
        :param fmt: [str] json 或 zip
        :param sanitize: [bool] 是否脱敏
        :param domains: [set[str]] 选定的域
        :param want: [Callable[[str], bool]] 按域名判定是否导出
        :return: [bytes] 成品字节
        """
        progress.report("scan", 0.01)
        dump_keys, file_domains = await self._export_dump_keys(want)
        files, nbytes = (0, 0)
        if fmt == "zip":
            files, nbytes = await asyncio.to_thread(self._count_files, [path for _, path in file_domains])
        eta = (
            EXPORT_ESTIMATE_BASE_SECS
            + len(dump_keys) / EXPORT_ESTIMATE_KEYS_PER_SEC
            + nbytes / EXPORT_ESTIMATE_PACK_BYTES_PER_SEC
        )
        progress.report("scan", 0.08, eta_total=eta)
        payload = await self._collect_export(dump_keys, want, sanitize, domains, progress)
        if fmt != "zip":
            progress.report("pack", 0.95)
            return json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        progress.report("pack", 0.4)
        packing = asyncio.create_task(asyncio.to_thread(self._export_zip_bytes, payload, sanitize, file_domains, files, progress))
        try:
            return await asyncio.shield(packing)
        except asyncio.CancelledError:
            progress.cancelled.set()
            await packing
            raise

    @staticmethod
    def _count_files(paths) -> tuple[int, int]:
        """统计目录下的文件数与总字节数。

        :param paths: [list[str]] 目录列表
        :return: tuple (文件数, 总字节数)
        """
        count = 0
        size = 0
        for raw in paths:
            root = Path(raw)
            if not root.exists():
                continue
            for item in root.rglob("*"):
                try:
                    if item.is_file():
                        count += 1
                        size += item.stat().st_size
                except OSError:
                    continue
        return count, size

    def _export_zip_bytes(
        self, payload: dict, sanitize: bool, file_domains=None, total_files=None, progress=None
    ) -> bytes:
        """打包导出 zip（data.json、文件域与 manifest）；在 worker 线程执行。

        :param payload: [dict] 已组装的导出数据
        :param sanitize: [bool] 是否已脱敏（写入 manifest）
        :param file_domains: [list | None] 参与打包的文件域；None 表示全部
        :param total_files: [int | None] 文件总数（进度回报用）
        :param progress: [ExportProgress | None] 传入时按文件回报 pack 阶段进度
        :return: [bytes] zip 字节
        """
        from ..api_ops import STORAGE_FILE_DOMAINS

        domains = STORAGE_FILE_DOMAINS if file_domains is None else file_domains
        buf = io.BytesIO()
        files_included = 0
        written = 0
        expected = max(1, int(total_files or 0))
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("data.json", json.dumps(payload, ensure_ascii=False, default=str))
            for domain, path in domains:
                root = Path(path)
                if not root.exists():
                    continue
                for item in root.rglob("*"):
                    if progress is not None and progress.cancelled.is_set():
                        return b""
                    if not item.is_file():
                        continue
                    try:
                        arc = f"{domain}/{item.relative_to(root).as_posix()}"
                        zf.write(item, arc)
                    except OSError:
                        continue
                    files_included += 1
                    written += item.stat().st_size
                    if progress is not None:
                        ratio = min(1.0, files_included / expected)
                        progress.report("pack", 0.4 + 0.58 * ratio, files=files_included, bytes=written)
            zf.writestr(
                "manifest.json",
                json.dumps(
                    {
                        "module": "ErisPulse-QvQChat",
                        "version": utils.module_version(),
                        "exported_at": utils.now_ts(),
                        "sanitize": sanitize,
                        "files_included": files_included,
                    },
                    ensure_ascii=False,
                ),
            )
        return buf.getvalue()

    @staticmethod
    def _zip_response(data: bytes, sanitize: bool):
        """把 zip 字节包装为附件响应。

        :param data: [bytes] zip 字节
        :param sanitize: [bool] 是否已脱敏（决定文件名后缀）
        :return: [Response] zip 附件响应
        """
        from datetime import datetime as _dt

        from starlette.responses import Response

        stamp = _dt.now().strftime("%Y%m%d-%H%M%S")
        name = f"qvqchat-export-{stamp}{'-sanitized' if sanitize else ''}.zip"
        return Response(
            data,
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename={name}"},
        )

    async def import_data(self, request):
        body = await request.json()
        data = (body or {}).get("data") if isinstance(body, dict) else None
        if not isinstance(data, dict):
            return ({"error": "data object required"}, 400)
        sections = (body or {}).get("sections")
        strategies = (body or {}).get("strategies") or {}
        applied, errors = await self._apply_import(data, sections, strategies)
        if applied:
            await self.main.audit("import_data", {"sections": applied})
        result = {"ok": True, "applied": applied}
        if errors:
            result["errors"] = errors
        return result

    def _mode_of(self, strategies, section: str) -> str:
        mode = ""
        if isinstance(strategies, dict):
            mode = str(strategies.get(section) or "").strip().lower()
        return mode if mode in ("overwrite", "append", "skip") else "overwrite"

    async def _apply_import(self, data: dict, sections, strategies) -> tuple[list, dict]:
        applied = []
        errors: dict = {}

        def want(section: str) -> bool:
            return not isinstance(sections, (list, set)) or section in sections

        if want("models"):
            mode = self._mode_of(strategies, "models")
            if mode != "skip":
                known_ids = {p.get("id") for p in self.main.pool.list_providers()}
                if isinstance(data.get("providers"), list):
                    for provider in data["providers"]:
                        if not isinstance(provider, dict):
                            continue
                        if mode == "append" and provider.get("id") in known_ids:
                            continue
                        try:
                            await self.main.pool.save_provider(provider)
                        except Exception as e:
                            errors.setdefault("providers", []).append(str(e))
                    applied.append("providers")
                elif isinstance(data.get("models"), list):
                    for model in data["models"]:
                        try:
                            await self.main.pool.save_provider(
                                {
                                    "id": "imported",
                                    "name": "Imported",
                                    "base_url": model.get("base_url", ""),
                                    "api_key": model.get("api_key", ""),
                                    "models": [{"id": model.get("model", ""), "enabled": True}],
                                }
                            )
                        except Exception as e:
                            errors.setdefault("models", []).append(str(e))
                    applied.append("models")
                if isinstance(data.get("chain"), list) and mode == "overwrite":
                    await self.main.pool.save_chain(data["chain"])
                    applied.append("chain")

        if want("personas") and isinstance(data.get("personas"), dict):
            mode = self._mode_of(strategies, "personas")
            if mode != "skip":
                stored = await self.sdk.storage.aget("QvQChat:personas", {})
                if not isinstance(stored, dict):
                    stored = {}
                for pid, persona in data["personas"].items():
                    if mode == "append" and pid in stored:
                        continue
                    stored[pid] = persona
                await self.sdk.storage.aset("QvQChat:personas", stored)
                applied.append("personas")

        if want("tasks") and isinstance(data.get("tasks"), list):
            mode = self._mode_of(strategies, "tasks")
            if mode != "skip":
                existing = await self.main.scheduler.list()
                if mode == "overwrite":
                    replaced = []
                    for task in data["tasks"]:
                        if isinstance(task, dict):
                            task.setdefault("managed_by", "")
                            task.setdefault("cron_ref", "")
                            replaced.append(task)
                    existing = replaced
                else:
                    known = {t.get("id") for t in existing}
                    for task in data["tasks"]:
                        if isinstance(task, dict) and task.get("id") not in known:
                            task.setdefault("managed_by", "")
                            task.setdefault("cron_ref", "")
                            existing.append(task)
                if data["tasks"]:
                    await self.main.scheduler._save(existing)
                applied.append("tasks")

        if want("memory") and isinstance(data.get("memory"), dict):
            mode = self._mode_of(strategies, "memory")
            if mode != "skip":
                from ...conversation.memory import MEM_PREFIX

                mem_keys = [
                    MEM_PREFIX + str(chat_key)
                    for chat_key in data["memory"]
                    if isinstance(data["memory"].get(chat_key), list)
                ]
                olds = await self.sdk.storage.aget_multi(mem_keys) if mem_keys else {}
                merged: dict = {}
                for chat_key, entries in data["memory"].items():
                    if not isinstance(entries, list):
                        continue
                    key = MEM_PREFIX + str(chat_key)
                    if mode == "append":
                        old = olds.get(key, [])
                        old = old if isinstance(old, list) else []
                        seen = {json.dumps(e, sort_keys=True, default=str) for e in old}
                        for entry in entries:
                            mark = json.dumps(entry, sort_keys=True, default=str)
                            if mark not in seen:
                                old.append(entry)
                                seen.add(mark)
                        merged[key] = old
                    else:
                        merged[key] = entries
                if merged:
                    await self.sdk.storage.aset_multi(merged)
                applied.append("memory")

        if want("mcp") and isinstance(data.get("mcp"), list) and data["mcp"]:
            mode = self._mode_of(strategies, "mcp")
            if mode != "skip":
                servers = [s for s in data["mcp"] if isinstance(s, dict)]
                if mode == "append":
                    existing = {s.get("name"): s for s in await self.main.mcp.list_servers() if isinstance(s, dict)}
                    for server in servers:
                        if server.get("name") not in existing:
                            existing[server.get("name")] = server
                    await self.main.mcp.replace_servers(list(existing.values()))
                else:
                    await self.main.mcp.replace_servers(servers)
                applied.append("mcp")

        if want("skills") and isinstance(data.get("skills"), list):
            mode = self._mode_of(strategies, "skills")
            if mode != "skip":
                known_names = {s.get("name") for s in await self.main.skills.list_skills()}
                for s in data["skills"]:
                    if not (isinstance(s, dict) and s.get("name")):
                        continue
                    if mode == "append" and s.get("name") in known_names:
                        continue
                    try:
                        await self.main.skills.save_skill(
                            str(s.get("name")),
                            str(s.get("description") or ""),
                            str(s.get("body") or ""),
                        )
                    except (ValueError, OSError) as e:
                        errors.setdefault("skills", []).append(f"{s.get('name')}: {e}")
                applied.append("skills")

        if want("config") and isinstance(data.get("config"), dict) and data["config"]:
            mode = self._mode_of(strategies, "config")
            if mode != "skip":
                applied_cfg, rejected = [], {}
                for key, value in data["config"].items():
                    ok, coerced, err = QvQConfig.coerce(str(key), value)
                    if ok:
                        self.sdk.config.setConfig(f"QvQChat.{key}", coerced)
                        applied_cfg.append(str(key))
                    else:
                        rejected[str(key)] = err
                if applied_cfg:
                    applied.append("config")
                if rejected:
                    errors["config"] = rejected

        if want("storage") and isinstance(data.get("storage"), dict) and data["storage"]:
            mode = self._mode_of(strategies, "storage")
            if mode != "skip":
                from ..api_ops import PROTECTED_KEYS

                candidates = {
                    key: value
                    for key, value in data["storage"].items()
                    if isinstance(key, str) and key.startswith("QvQChat:") and key not in PROTECTED_KEYS
                }
                if mode == "append" and candidates:
                    existing = await self.sdk.storage.aget_multi(list(candidates))
                    candidates = {k: v for k, v in candidates.items() if existing.get(k, None) is None}
                if candidates:
                    from ...conversation.repository import CONV_PREFIX

                    repository = getattr(getattr(self.main, "conversations", None), "repository", None)
                    conv_items = {k: v for k, v in candidates.items() if k.startswith(CONV_PREFIX)}
                    if repository is not None:
                        for conv_key, value in conv_items.items():
                            await repository.adopt_state(conv_key[len(CONV_PREFIX) :], value)
                        candidates = {k: v for k, v in candidates.items() if k not in conv_items}
                    if candidates:
                        await self.sdk.storage.aset_multi(candidates)
                    applied.append("storage")
        if applied:
            warm = getattr(self, "_refresh_model_catalog", None)
            if warm is not None:
                try:
                    await warm()
                except Exception:
                    pass
        return applied, errors

    async def import_zip(self, request):
        """zip 导入：data_b64（base64）+ sections/strategies；peek=1 只探测不落盘。"""
        import base64
        import json as _json

        body = await request.json()
        body = body or {}
        try:
            zf = zipfile.ZipFile(io.BytesIO(base64.b64decode(str(body.get("data_b64") or ""))))
        except Exception:
            return ({"error": "invalid zip"}, 400)
        try:
            payload = _json.loads(zf.read("data.json").decode("utf-8"))
        except KeyError:
            return ({"error": "data.json missing in zip"}, 400)
        except Exception as e:
            return ({"error": f"data.json parse failed: {e}"}, 400)
        if not isinstance(payload, dict):
            return ({"error": "data.json invalid"}, 400)
        sections = body.get("sections")
        strategies = body.get("strategies") or {}
        if body.get("peek"):
            return {
                "sections": [
                    k
                    for k in ("models", "personas", "tasks", "memory", "mcp", "skills", "config", "storage")
                    if isinstance(payload.get(k), (list, dict)) and payload.get(k)
                ],
                "files": sorted({n.split("/", 1)[0] for n in zf.namelist() if "/" in n and not n.endswith("/")}),
                "version": payload.get("version"),
                "sanitize": bool(payload.get("sanitize")),
            }
        applied, errors = await self._apply_import(payload, sections, strategies)
        file_mode = self._mode_of(strategies, "files")
        files_restored = 0
        if file_mode != "skip":
            from ..api_ops import STORAGE_FILE_DOMAINS

            paths = {domain: Path(path) for domain, path in STORAGE_FILE_DOMAINS}
            for name in zf.namelist():
                if "/" not in name or name.endswith("/"):
                    continue
                domain, rel = name.split("/", 1)
                root = paths.get(domain)
                if root is None or not rel or ".." in Path(rel).parts:
                    continue
                target = root / rel
                if file_mode == "append" and target.exists():
                    continue
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(zf.read(name))
                    files_restored += 1
                except OSError as e:
                    errors.setdefault("files", []).append(f"{name}: {e}")
        result = {"ok": True, "applied": applied, "files_restored": files_restored}
        if errors:
            result["errors"] = errors
        return result
