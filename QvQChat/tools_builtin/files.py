"""文件工作区沙箱：AI 的全部文件活动框死在 data/QvQChat/work/<会话>/。"""

from __future__ import annotations

import asyncio
import fnmatch
import re as _re
import urllib.request
import zipfile
from pathlib import Path

from ..shared import utils
from ..chat.documents import DocumentText
from ..shared.constants import WORK_SESSION_MAX_BYTES
from ..shared.net import ensure_public_url, public_opener
from .agent import Tool, ToolContext

SANDBOX_ROOT = Path("data/QvQChat/work")
_UNSAFE_NAME_RE = _re.compile(r"[^A-Za-z0-9._-]+")
ZIP_MAX_MEMBERS = 500
ZIP_MAX_TOTAL_BYTES = 100 * 1024 * 1024
DOWNLOAD_CHUNK = 64 * 1024


def sandbox_root(ctx: ToolContext) -> Path:
    """本会话的工作区根目录（按需创建）。chat_key 中的非法字符替换为 _。"""
    base = str(getattr(ctx.config, "file_workdir", "") or SANDBOX_ROOT)
    name = _UNSAFE_NAME_RE.sub("_", str(getattr(ctx, "chat_key", "") or "default"))
    root = Path(base).resolve() / name
    root.mkdir(parents=True, exist_ok=True)
    return root


def _extra_send_dirs(ctx: ToolContext) -> list[Path]:
    result = []
    for item in getattr(ctx.config, "file_extra_dirs", []) or []:
        text = str(item or "").strip()
        if not text:
            continue
        try:
            result.append(Path(text).expanduser().resolve())
        except OSError:
            continue
    data_root = Path("data").resolve()
    if data_root not in result:
        result.append(data_root)
    return result


def sandbox_resolve(ctx: ToolContext, path: str, *, must_exist: bool = False, allow_extra: bool = False) -> Path:
    """把相对路径解析到沙箱内；越界抛 ValueError（消息可直接回给模型）。"""
    root = sandbox_root(ctx).resolve()
    text = str(path or "").strip()
    if not text:
        raise ValueError("path is required")
    candidate = Path(text)
    if not candidate.is_absolute():
        candidate = root / candidate
    try:
        resolved = candidate.resolve()
    except OSError as e:
        raise ValueError(f"invalid path: {path} ({e})")
    if resolved != root and root not in resolved.parents:
        if allow_extra:
            for extra in _extra_send_dirs(ctx):
                if resolved == extra or extra in resolved.parents:
                    return resolved
        if allow_extra:
            allowed = "、".join(str(p) for p in _extra_send_dirs(ctx)) or "-"
            raise ValueError(
                f"path not sendable: {path} — allowed dirs: {sandbox_root(ctx)}、{allowed} "
                f"(add the module's output dir to file_extra_dirs in settings if needed)"
            )
        raise ValueError(f"path escapes the work sandbox: {path} (all file paths must stay inside list_files root)")
    if must_exist and not resolved.exists():
        raise ValueError(f"file not found: {path} (use list_files to inspect the sandbox)")
    return resolved


def _legacy_upload_target(ctx: ToolContext, path: str) -> Path | None:
    text = str(path or "").replace("\\", "/")
    marker = "QvQChat/uploads/"
    if marker not in text:
        return None
    name = text.rsplit("/", 1)[-1].strip()
    if not name:
        return None
    candidate = sandbox_root(ctx) / "uploads" / name
    return candidate if candidate.is_file() else None


def _sensitive_match(ctx: ToolContext, path: Path) -> str | None:
    patterns = getattr(ctx.config, "sensitive_paths", []) or []
    text = str(path)
    name = path.name
    for pattern in patterns:
        pat = str(pattern).strip()
        if not pat:
            continue
        if fnmatch.fnmatch(text, pat) or fnmatch.fnmatch(name, pat):
            return pat
        if pat.startswith(".") and name.endswith(pat):
            return pat
    return None


def _workspace_used(root: Path) -> int:
    total = 0
    if not root.exists():
        return 0
    for item in root.rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total


def _ensure_quota(ctx: ToolContext, extra: int, target: Path | None = None) -> None:
    root = sandbox_root(ctx)
    used = _workspace_used(root)
    if target is not None and target.is_file():
        try:
            used -= target.stat().st_size
        except OSError:
            pass
    if used + max(0, extra) > WORK_SESSION_MAX_BYTES:
        raise ValueError(
            f"workspace quota exceeded ({used + max(0, extra)} > {WORK_SESSION_MAX_BYTES} bytes); "
            "delete old files in the sandbox first"
        )


async def _audit(ctx: ToolContext, action: str, detail: dict) -> None:
    audit = getattr(ctx.main, "audit", None)
    if callable(audit):
        try:
            await audit(f"file_{action}", detail, ctx)
        except Exception:
            pass


async def list_files(ctx: ToolContext, subdir: str = "") -> str:
    root = sandbox_root(ctx)
    target = sandbox_resolve(ctx, subdir or ".", must_exist=True)
    if not target.is_dir():
        raise ValueError(f"not a directory: {subdir}")
    entries = []
    for item in sorted(target.iterdir(), key=lambda p: (p.is_file(), p.name.lower())):
        try:
            size = item.stat().st_size if item.is_file() else None
        except OSError:
            size = None
        entries.append(
            {
                "name": item.name + ("/" if item.is_dir() else ""),
                "bytes": size,
            }
        )
    return utils.to_text(
        {
            "sandbox": str(root),
            "cwd": str(target.relative_to(root)) or ".",
            "entries": entries,
        }
    )


async def read_file(ctx: ToolContext, path: str) -> str:
    try:
        target = sandbox_resolve(ctx, path, must_exist=True)
    except ValueError:
        target = _legacy_upload_target(ctx, path)
        if target is None:
            raise
    if target.is_dir():
        raise ValueError(f"{path} is a directory (use list_files)")
    hit = _sensitive_match(ctx, target)
    if hit:
        await _audit(ctx, "read_denied", {"path": str(target), "pattern": hit})
        raise ValueError(f"blocked by sensitive-path policy (matched '{hit}'): reading this file is not allowed")
    limit = max(1000, int(getattr(ctx.config, "file_max_read_chars", 20000) or 20000))
    if DocumentText.is_supported(target):
        text = await asyncio.to_thread(DocumentText.extract, target, limit)
        return text or f"[no extractable text in {target.name}]"
    if target.suffix.lower() in DocumentText.LEGACY_SUFFIXES:
        raise ValueError(
            f"{target.suffix.lower()} is a legacy binary format; convert it to {target.suffix.lower()}x before reading"
        )
    data = target.read_bytes()
    if len(data) > limit * 4 and b"\0" in data[:4096]:
        return f"[binary file, {len(data)} bytes — text preview not available]"
    text = data.decode("utf-8", errors="replace")
    if len(text) > limit:
        text = text[:limit] + f"\n…[truncated at {limit} chars, total {len(text)}]"
    return text


async def write_file(ctx: ToolContext, path: str, content: str, append: bool = False) -> str:
    target = sandbox_resolve(ctx, path)
    limit = max(1000, int(getattr(ctx.config, "file_max_write_chars", 200000) or 200000))
    content = str(content or "")
    if len(content) > limit:
        raise ValueError(f"content too large ({len(content)} chars, limit {limit})")
    _ensure_quota(ctx, len(content.encode("utf-8")), target=target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a" if append else "w", encoding="utf-8") as fh:
        fh.write(content)
    await _audit(ctx, "write", {"path": str(target), "bytes": len(content), "append": bool(append)})
    return f"written: {target.relative_to(sandbox_root(ctx))} ({len(content)} chars)"


async def delete_file(ctx: ToolContext, path: str) -> str:
    target = sandbox_resolve(ctx, path, must_exist=True)
    if target == sandbox_root(ctx).resolve():
        raise ValueError("cannot delete the sandbox root")
    if target.is_dir():
        raise ValueError(f"{path} is a directory; delete files one by one")
    target.unlink()
    await _audit(ctx, "delete", {"path": str(target)})
    return f"deleted: {path}"


async def download_file(ctx: ToolContext, url: str, path: str = "") -> str:
    try:
        await asyncio.to_thread(ensure_public_url, url)
    except ValueError as e:
        await _audit(ctx, "download_denied", {"url": url, "reason": str(e)})
        raise ValueError(f"download blocked: {e}") from e
    limit_bytes = max(1, int(getattr(ctx.config, "file_max_download_mb", 20) or 20)) * 1024 * 1024
    target = sandbox_resolve(ctx, path or (_re.sub(r"[^A-Za-z0-9._-]+", "_", url.rsplit("/", 1)[-1] or "download.bin")))
    if target.is_dir():
        raise ValueError(f"{path} is a directory")
    used = _workspace_used(sandbox_root(ctx))
    if target.is_file():
        try:
            used -= target.stat().st_size
        except OSError:
            pass
    limit_bytes = min(limit_bytes, max(0, WORK_SESSION_MAX_BYTES - used))
    if limit_bytes <= 0:
        raise ValueError("workspace quota exceeded; delete old files in the sandbox first")

    def _run() -> int:
        ensure_public_url(url)
        request = urllib.request.Request(url, headers={"User-Agent": f"QvQChat/{utils.module_version()}"})
        part = target.with_name(target.name + ".part")
        total = 0
        try:
            with public_opener().open(request, timeout=30) as resp:
                ensure_public_url(str(resp.geturl() or url))
                target.parent.mkdir(parents=True, exist_ok=True)
                with part.open("wb") as fh:
                    while True:
                        chunk = resp.read(DOWNLOAD_CHUNK)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > limit_bytes:
                            raise ValueError(f"download exceeds size limit ({limit_bytes // (1024 * 1024)} MB)")
                        fh.write(chunk)
            part.replace(target)
            return total
        finally:
            if part.exists():
                try:
                    part.unlink()
                except OSError:
                    pass

    try:
        total = await asyncio.to_thread(_run)
    except ValueError as e:
        await _audit(ctx, "download_denied", {"url": url, "reason": str(e)})
        raise
    await _audit(ctx, "download", {"url": url, "path": str(target), "bytes": total})
    return f"downloaded {total} bytes -> {target.relative_to(sandbox_root(ctx))}"


async def zip_files(ctx: ToolContext, paths: list, out_name: str = "archive.zip") -> str:
    out = sandbox_resolve(ctx, out_name or "archive.zip")
    if out.suffix.lower() != ".zip":
        raise ValueError("out_name must end with .zip")

    def _run() -> int:
        root = sandbox_root(ctx).resolve()
        out_resolved = out.resolve()
        members: list[tuple[Path, str]] = []
        seen: set[str] = set()
        for item in paths or []:
            resolved = sandbox_resolve(ctx, str(item), must_exist=True)
            if resolved.is_dir():
                for member in sorted(resolved.rglob("*")):
                    if not member.is_file() or member.resolve() == out_resolved:
                        continue
                    try:
                        safe = sandbox_resolve(ctx, str(member))
                    except ValueError:
                        continue
                    arc = safe.relative_to(root).as_posix()
                    if arc not in seen:
                        seen.add(arc)
                        members.append((safe, arc))
            elif resolved.is_file() and resolved.resolve() != out_resolved:
                arc = resolved.name
                if arc not in seen:
                    seen.add(arc)
                    members.append((resolved, arc))
        if not members:
            raise ValueError("no files to archive (paths must be files or directories inside the sandbox)")
        estimated = 0
        for member, _ in members:
            try:
                estimated += member.stat().st_size
            except OSError:
                continue
        _ensure_quota(ctx, estimated, target=out)
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for member, arcname in members:
                zf.write(member, arcname=arcname)
        return len(members)

    count = await asyncio.to_thread(_run)
    await _audit(ctx, "zip", {"out": str(out), "count": count})
    return f"archived {count} files -> {out.relative_to(sandbox_root(ctx))}"


async def unzip_file(ctx: ToolContext, path: str, dest: str = "") -> str:
    source = sandbox_resolve(ctx, path, must_exist=True)
    target_dir = sandbox_resolve(ctx, dest) if dest else source.parent / (source.stem + "_extracted")

    def _run() -> int:
        target_dir.mkdir(parents=True, exist_ok=True)
        total = 0
        with zipfile.ZipFile(source) as zf:
            names = zf.namelist()
            if len(names) > ZIP_MAX_MEMBERS:
                raise ValueError(f"too many entries ({len(names)}, limit {ZIP_MAX_MEMBERS}) — possible zip bomb")
            for info in zf.infolist():
                member = (target_dir / info.filename).resolve()
                if target_dir.resolve() not in member.parents and member != target_dir.resolve():
                    raise ValueError(f"zip entry escapes destination: {info.filename}")
                total += info.file_size
            if total > ZIP_MAX_TOTAL_BYTES:
                raise ValueError(f"uncompressed size {total} exceeds limit {ZIP_MAX_TOTAL_BYTES} — possible zip bomb")
            _ensure_quota(ctx, total)
            zf.extractall(target_dir)
        return len(names)

    count = await asyncio.to_thread(_run)
    await _audit(ctx, "unzip", {"source": str(source), "dest": str(target_dir), "entries": count})
    return f"extracted {count} entries -> {target_dir.relative_to(sandbox_root(ctx))}"


def _schema(properties: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": properties, "required": required}


def _s(**kw) -> dict:
    return kw


SANDBOX_PATH_DESC = "Path RELATIVE to this chat's work sandbox (see list_files). Absolute paths and '..' are rejected."


def register(registry, main) -> None:
    if not bool(getattr(main.cfg, "file_tools_enabled", True)):
        return
    registry.register(
        Tool(
            name="list_files",
            access="safe",
            description="List files in this chat's private work sandbox (where uploaded/generated files live). Use this first to discover what exists.",
            parameters=_schema({"subdir": _s(type="string", description="Optional subdirectory (relative)")}, []),
            handler=list_files,
        )
    )
    registry.register(
        Tool(
            name="read_file",
            access="safe",
            description="Read a text file or document from this chat's work sandbox. "
            "Plain text is returned as-is; PDF/DOCX/XLSX/PPTX are converted to text. "
            + SANDBOX_PATH_DESC
            + " Sensitive-looking files (*.env/*.db/config) are blocked.",
            parameters=_schema({"path": _s(type="string", description="File path (relative to sandbox)")}, ["path"]),
            handler=read_file,
        )
    )
    registry.register(
        Tool(
            name="write_file",
            access="safe",
            description="Create or overwrite a text file inside this chat's work sandbox (parent dirs auto-created). "
            + SANDBOX_PATH_DESC,
            parameters=_schema(
                {
                    "path": _s(type="string", description="File path (relative to sandbox)"),
                    "content": _s(type="string", description="Full text content to write"),
                    "append": _s(type="boolean", description="Append instead of overwrite (default false)"),
                },
                ["path", "content"],
            ),
            handler=write_file,
        )
    )
    registry.register(
        Tool(
            name="delete_file",
            access="safe",
            description="Delete a single file inside this chat's work sandbox (directories not supported).",
            parameters=_schema({"path": _s(type="string", description="File path (relative to sandbox)")}, ["path"]),
            handler=delete_file,
        )
    )
    registry.register(
        Tool(
            name="download_file",
            access="safe",
            description="Download an http(s) URL into this chat's work sandbox (internal/private network addresses are blocked; size capped).",
            parameters=_schema(
                {
                    "url": _s(type="string", description="http(s) URL"),
                    "path": _s(
                        type="string", description="Optional target path (relative); defaults to the URL filename"
                    ),
                },
                ["url"],
            ),
            handler=download_file,
        )
    )
    registry.register(
        Tool(
            name="zip_files",
            access="safe",
            description="Pack sandbox files into a .zip (send it to the user afterwards via send_message file_path).",
            parameters=_schema(
                {
                    "paths": _s(type="array", description="File paths (relative to sandbox)"),
                    "out_name": _s(type="string", description="Archive name, must end with .zip"),
                },
                ["paths"],
            ),
            handler=zip_files,
        )
    )
    registry.register(
        Tool(
            name="unzip_file",
            access="safe",
            description="Extract a .zip inside the sandbox (zip-bomb and path-escape protected).",
            parameters=_schema(
                {
                    "path": _s(type="string", description="Zip path (relative to sandbox)"),
                    "dest": _s(type="string", description="Optional destination directory (relative)"),
                },
                ["path"],
            ),
            handler=unzip_file,
        )
    )
