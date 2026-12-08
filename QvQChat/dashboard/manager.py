from __future__ import annotations

import inspect
import secrets
from json import JSONDecodeError
from pathlib import Path
from urllib.parse import quote

from .. import texts, utils# noqa: F401 — utils 供后续扩展；texts 为 chat 附件注入使用
from .api_config import ConfigApiMixin
from .api_ops import OpsApiMixin, StorageApiMixin
from .api_sessions import SessionsApiMixin
from .trash import TrashStore, build_restore_registry
from .api_common import ApiError
TEMPLATES = Path(__file__).parent / "templates"

ICON_SVG = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="4" y="7" width="16" height="12" rx="2" stroke-dasharray="3 2"/>'
    '<circle cx="9" cy="13" r="1.2" fill="currentColor"/>'
    '<circle cx="15" cy="13" r="1.2" fill="currentColor"/>'
    '<path d="M12 7V4" stroke-dasharray="2 2"/>'
    '<circle cx="12" cy="3" r="1" fill="currentColor"/>'
    '<path d="M4 17l-2 2M20 17l2 2" stroke-dasharray="2 2"/>'
    "</svg>"
)

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
    'stroke="#3aa5dc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="4" y="7" width="16" height="12" rx="2"/>'
    '<circle cx="9" cy="13" r="1.2" fill="#3aa5dc"/>'
    '<circle cx="15" cy="13" r="1.2" fill="#3aa5dc"/>'
    '<path d="M12 7V4"/>'
    '<circle cx="12" cy="3" r="1" fill="#3aa5dc"/>'
    '<path d="M4 17l-2 2M20 17l2 2"/>'
    "</svg>"
)
FAVICON_HREF = "data:image/svg+xml," + quote(FAVICON_SVG)

TOKEN_KEY = "QvQChat:auth_token"
VIEW_ANNOUNCED_KEY = "QvQChat:view_announced"


# ===== 删除回收站（撤销删除）：暂存/还原实现见 trash.py（TrashStore + restore 注册表）=====


class TrashMixin:
    """回收站路由（暂存在 self._trash / 还原表在 self._restore_fns，DashboardManager 构造）。依赖宿主提供 self.main / self.sdk。"""

    async def _trash_put(self, kind: str, payload) -> str:
        return await self._trash.put(kind, payload)

    async def _trash_pop(self, token: str):
        return await self._trash.pop(token)

    async def trash_delete(self, request):
        body = await request.json()
        token = str((body or {}).get("token") or "")
        entry = await self._trash_pop(token)
        return {"ok": entry is not None}

    async def trash_list(self, request):
        """R9D 回收站浏览：kind/摘要/剩余秒（按 trash_retention_days 计）。"""
        days = int(getattr(self.main.cfg, "trash_retention_days", 14) or 0)
        return {"items": await self._trash.list(days), "retention_days": days}

    async def trash_restore(self, request):
        body = await request.json()
        entry = await self._trash_pop(str((body or {}).get("token") or ""))
        if entry is None:
            return ({"error": "undo expired or invalid"}, 410)
        kind = str(entry.get("kind") or "")
        restore = self._restore_fns.get(kind)
        if restore is None:
            return ({"error": f"unknown kind: {kind}"}, 400)
        try:
            result = restore(entry.get("payload"))
            if inspect.isawaitable(result):
                await result
        except Exception as e:
            return ({"error": str(e)}, 500)
        return {"ok": True, "kind": kind}


class DashboardManager(SessionsApiMixin, ConfigApiMixin, OpsApiMixin, StorageApiMixin, TrashMixin):
    """Dashboard 管理器（拆分后）。

    会话/配置/运维/存储四个 API 域分别在 api_sessions.py / api_config.py / api_ops.py（mixin），
    本文件保留：路由注册表、鉴权、视图与 OpenAI 兼容 / 聊天流式端点。
    HTTP 路径零变化。
    """

    def __init__(self, main):
        self.main = main
        self.sdk = main.sdk
        self._token_announced = False
        self._registered = False
        self._view_cache: tuple | None = None
# 存储总览 60s TTL 缓存（写操作后主动失效，见 api_ops.storage_overview）
        self._storage_overview: tuple | None = None
# 回收站：暂存 + per-kind 还原注册表（新删除类型在 trash.build_restore_registry 注册）
        self._trash = TrashStore(self.sdk)
        self._restore_fns = build_restore_registry(main)
        from .live import LiveRegistry

        self._live = getattr(main, "live_registry", None) or LiveRegistry()

    def register(self) -> None:
        if getattr(self, "_registered", False):
            return
        self._registered = True
        router = self.sdk.router
        routes = [
            ("GET", "/api/qvq/auth", self.auth),
            ("GET", "/api/qvq/status", self.status),
            ("GET", "/api/qvq/models", self.models_get),
            ("POST", "/api/qvq/chain/save", self.chain_save),
            ("POST", "/api/qvq/models/detect", self.models_detect),
            ("POST", "/api/qvq/models/enrich", self.models_enrich),
            ("POST", "/api/qvq/providers/save", self.providers_save),
            ("POST", "/api/qvq/providers/toggle", self.provider_toggle),
            ("POST", "/api/qvq/providers/delete", self.providers_delete),
            ("POST", "/api/qvq/providers/remote-models", self.providers_remote_models),
            ("GET", "/api/qvq/skills", self.skills_get),
            ("POST", "/api/qvq/skills/save", self.skills_save),
            ("POST", "/api/qvq/skills/delete", self.skills_delete),
            ("POST", "/api/qvq/skills/enabled", self.skills_enabled),
            ("GET", "/api/qvq/skills/export", self.skills_export),
            ("GET", "/api/qvq/onboarding", self.onboarding_get),
            ("POST", "/api/qvq/onboarding", self.onboarding_set),
            ("POST", "/api/qvq/models/test", self.models_test),
            ("GET", "/api/qvq/personas", self.personas_get),
            ("POST", "/api/qvq/personas/save", self.personas_save),
            ("POST", "/api/qvq/personas/delete", self.personas_delete),
            ("POST", "/api/qvq/personas/bind", self.personas_bind),
            ("GET", "/api/qvq/tools", self.tools_get),
            ("POST", "/api/qvq/tools/refresh", self.tools_refresh),
            ("GET", "/api/qvq/mcp", self.mcp_get),
            ("POST", "/api/qvq/mcp/save", self.mcp_save),
            ("POST", "/api/qvq/mcp/delete", self.mcp_delete),
            ("POST", "/api/qvq/mcp/connect", self.mcp_connect),
            ("POST", "/api/qvq/mcp/disconnect", self.mcp_disconnect),
            ("GET", "/api/qvq/extensions", self.extensions_get),
            ("GET", "/api/qvq/eco_panel", self.eco_panel_get),
            ("GET", "/api/qvq/usage", self.usage_get),
            ("GET", "/api/qvq/export", self.export_data),
            ("POST", "/api/qvq/import", self.import_data),
            ("POST", "/api/qvq/import/zip", self.import_zip),
            ("POST", "/api/qvq/kb/search", self.kb_search),
            ("GET", "/api/qvq/tasks", self.tasks_get),
            ("POST", "/api/qvq/tasks/delete", self.tasks_delete),
            ("POST", "/api/qvq/tasks/run", self.tasks_run),
            ("POST", "/api/qvq/tasks/save", self.tasks_save),
            ("GET", "/api/qvq/breakers", self.breakers_get),
            ("POST", "/api/qvq/breakers/reset", self.breakers_reset),
            ("GET", "/api/qvq/costs", self.costs_get),
            ("GET", "/api/qvq/running", self.running_get),
            ("GET", "/api/qvq/participation", self.participation_get),
            ("GET", "/api/qvq/kb", self.kb_get),
            ("POST", "/api/qvq/kb/add", self.kb_add),
            ("POST", "/api/qvq/kb/update", self.kb_update),
            ("POST", "/api/qvq/kb/delete", self.kb_delete),
            ("GET", "/api/qvq/kb/export", self.kb_export),
            ("POST", "/api/qvq/kb/import", self.kb_import),
            ("POST", "/api/qvq/session/routes", self.session_routes),
            ("GET", "/api/qvq/memory", self.memory_get),
            ("POST", "/api/qvq/memory/delete", self.memory_delete),
            ("POST", "/api/qvq/profile/clear", self.profile_clear),
            ("GET", "/api/qvq/sessions", self.sessions_get),
            ("POST", "/api/qvq/identity/set", self.identity_set),
            ("POST", "/api/qvq/identity/remove", self.identity_remove),
            ("POST", "/api/qvq/identity/merge_account", self.identity_merge_account),
# 让渡 / 后台子智能体：面板横幅、编排页任务区与围观入口
            ("GET", "/api/qvq/handover", self.handover_get),
            ("POST", "/api/qvq/handover/stop", self.handover_stop),
            ("GET", "/api/qvq/subjobs", self.subjobs_get),
            ("POST", "/api/qvq/subjobs/cancel", self.subjobs_cancel),
            ("GET", "/api/qvq/inbox", self.inbox_get),
            ("POST", "/api/qvq/inbox/handle", self.inbox_handle),
            ("POST", "/api/qvq/inbox/delete", self.inbox_delete),
            ("POST", "/api/qvq/inbox/clear", self.inbox_clear),
            ("GET", "/api/qvq/session/messages", self.session_messages),
            ("GET", "/api/qvq/prompt/preview", self.prompt_preview),
            ("GET", "/api/qvq/usage/records", self.usage_records_get),
            ("POST", "/api/qvq/profile/edit", self.profile_edit),
            ("POST", "/api/qvq/session/messages/delete", self.session_message_delete),
            ("POST", "/api/qvq/session/context/edit", self.session_context_edit),
            ("POST", "/api/qvq/session/rewind", self.session_rewind),
            ("POST", "/api/qvq/session/flags", self.session_flags),
            ("POST", "/api/qvq/session/settings", self.session_settings),
            ("POST", "/api/qvq/takeover/say", self.takeover_say),
            ("POST", "/api/qvq/session/policy", self.session_policy),
# 会话 TODO（与 AI 的 todo_* 工具同库 TodoStore），需在路由表注册后前端可用
            ("GET", "/api/qvq/todo", self.todo_list),
            ("POST", "/api/qvq/todo/save", self.todo_save),
            ("POST", "/api/qvq/todo/update", self.todo_update),
            ("POST", "/api/qvq/todo/delete", self.todo_delete),
            ("POST", "/api/qvq/todo/add", self.todo_add),
            ("POST", "/api/qvq/sessions/delete", self.sessions_delete),
            ("POST", "/api/qvq/sessions/delete-archived", self.sessions_delete_archived),
            ("POST", "/api/qvq/session/compact", self.session_compact),
            ("POST", "/api/qvq/sessions/create", self.sessions_create),
            ("GET", "/api/qvq/settings/defaults", self.settings_defaults_get),
            ("POST", "/api/qvq/settings/defaults", self.settings_defaults_set),
            ("POST", "/api/qvq/session/share", self.session_share),
            ("POST", "/api/qvq/session/share/revoke", self.session_share_revoke),
            ("POST", "/api/qvq/sessions/reset", self.sessions_reset),
            ("POST", "/api/qvq/session/rename", self.session_rename),
            ("POST", "/api/qvq/session/regenerate", self.session_regenerate),
            ("POST", "/api/qvq/trash/restore", self.trash_restore),
            ("GET", "/api/qvq/trash/list", self.trash_list),
            ("POST", "/api/qvq/trash/delete", self.trash_delete),
            ("GET", "/api/qvq/audit", self.audit_get),
            ("POST", "/api/qvq/audit/delete", self.audit_delete),
            ("POST", "/api/qvq/kb/batch-delete", self.kb_batch_delete),
            ("POST", "/api/qvq/skills/batch-delete", self.skills_batch_delete),
            ("POST", "/api/qvq/sessions/batch-delete", self.sessions_batch_delete),
            ("POST", "/api/qvq/kb/organize", self.kb_organize),
            ("POST", "/api/qvq/skills/organize", self.skills_organize),
            ("GET", "/api/qvq/config", self.config_get),
            ("POST", "/api/qvq/config", self.config_set),
            ("GET", "/api/qvq/storage", self.storage_get),
            ("GET", "/api/qvq/storage/keys", self.storage_keys),
            ("GET", "/api/qvq/storage/entry", self.storage_entry),
            ("POST", "/api/qvq/storage/delete", self.storage_delete),
            ("POST", "/api/qvq/storage/cleanup", self.storage_cleanup),
            ("POST", "/api/qvq/reset", self.reset_all),
            ("POST", "/api/qvq/storage/slim", self.storage_slim),
            ("GET", "/api/qvq/plugin_settings", self.plugin_settings_get),
            ("POST", "/api/qvq/plugin_settings/save", self.plugin_settings_save),
            ("POST", "/api/qvq/chat", self.chat_post),
            ("POST", "/api/qvq/chat/stream", self.chat_stream),
            ("GET", "/api/qvq/chat/live", self.chat_live),
            ("POST", "/api/qvq/chat/cancel", self.chat_cancel),
            ("GET", "/api/qvq/chat/live/subscribe", self.chat_live_subscribe),
        ]
        for method, path, handler in routes:
            self._register_one(router, method, path, self._guard(handler))
        public_routes = [
            ("GET", "/api/qvq/share/messages", self.share_messages),
            ("POST", "/api/qvq/share/chat", self.share_chat),
            ("GET", "/share", self.share_page),
            ("GET", "/v1/models", self.v1_models),
            ("POST", "/v1/chat/completions", self.v1_chat_completions),
# 厂商图标是公开 favicon 缓存：<img> 无法带 Bearer 头，走公开路由（无敏感数据）
            ("GET", "/api/qvq/logo", self.logo),
        ]
        for method, path, handler in public_routes:
            self._register_one(router, method, path, handler)
# /view 是面板唯一入口：必须最后兜底注册成功，任何前面的路由冲突不得拖垮它
        self._register_one(router, "GET", "/view", self.view_page)
        self._register_view()

    def _register_one(self, router, method: str, path: str, handler) -> None:
        """单条路由注册：SDK 对重复注册抛 ValueError（真机曾因 logo 双注册炸掉 /view），
        这里降级为日志，保证其余路由与面板入口不受单条失败影响。"""
        try:
            router.register_http_route("QvQChat", path, handler, methods=[method])
        except (ValueError, TypeError) as e:
            self.main.logger.warning(f"route {method} {path} skipped: {e}")

    def unregister(self) -> None:
        try:
            self.sdk.Dashboard.unregister_view("QvQChat")
        except Exception:
            pass

    def _register_view(self) -> None:
        try:
# 先注销残留注册（崩溃退出后重载会撞 Dashboard 的 already registered 覆盖告警）
            self.sdk.Dashboard.unregister_view("QvQChat")
        except Exception:
            pass
        self.sdk.Dashboard.register_view(
            id="QvQChat",
            title="QvQChat 智能体",
            title_en="QvQChat Agent",
            icon_svg=ICON_SVG,
            iframe_url="/QvQChat/view",
            group="qvq",
        )


    async def _own_token(self) -> str:
        configured = str(getattr(self.main.cfg, "view_token", "") or "")
        if configured:
            return configured
        stored = await self.sdk.storage.aget(TOKEN_KEY, "")
        if stored:
            return str(stored)
        token = secrets.token_urlsafe(24)
        await self.sdk.storage.aset(TOKEN_KEY, token)
        return token

    async def _announce_token(self) -> None:
        """面板入口公告（对齐 Dashboard 风格：令牌脱敏、只在令牌变更后的首次公告）。

        config 已显式配 view_token 时不公告（用户自设，无需提醒）。
        公告过的令牌记入存储 QvQChat:view_announced：同令牌不重复打扰；
        令牌变更（重置/换存储）才会再次公告。
        """
        if self._token_announced:
            return
        self._token_announced = True
        if getattr(self.main.cfg, "view_token", ""):
            return
        token = await self._own_token()
        try:
            announced = await self.sdk.storage.aget(VIEW_ANNOUNCED_KEY, "")
        except Exception:
            announced = ""
        if announced == token:
            return
        try:
            await self.sdk.storage.aset(VIEW_ANNOUNCED_KEY, token)
        except Exception:
            pass
        masked = (token[:4] + "****" + token[-4:]) if len(token) > 8 else "******"
        if self._dashboard_module() is None:
# 独立访问（Dashboard 未启用）：这是拿到令牌的唯一渠道，仅此一次给出全文
            self.main.logger.warning(
                "──────────────────────────────────────────────\n"
                " QvQChat 智能体面板\n"
                " 访问地址: /QvQChat/view\n"
                f" 访问令牌: {token}（仅本次完整显示，重载不再重复）\n"
                " 固定令牌: config 设 view_token 后不再变化\n"
                "──────────────────────────────────────────────"
            )
        else:
            self.main.logger.warning(
                "──────────────────────────────────────────────\n"
                " QvQChat 智能体面板（经 /Dashboard 免令牌进入）\n"
                " 独立地址: /QvQChat/view\n"
                f" 访问令牌: {masked}（已脱敏）\n"
                " 完整令牌: 存储 QvQChat:auth_token 或 config 的 view_token\n"
                "──────────────────────────────────────────────"
            )

    @staticmethod
    def _query(request, name: str) -> str | None:

        try:
            raw = getattr(request, "raw", request)
            qp = raw.query_params
        except Exception:
            qp = getattr(request, "query_params", None)
        if qp is None:
            return None
        try:
            value = qp.get(name)
        except Exception:
            return None
        if isinstance(value, str) and value.startswith(name + "="):
            value = value[len(name) + 1:]
        return value or None

    @staticmethod
    def _extract_token(request) -> str | None:
        raw = getattr(request, "raw", request)
        try:
            auth = raw.headers.get("Authorization", "")
        except Exception:
            auth = ""
        if isinstance(auth, str) and auth.startswith("Bearer "):
            return auth[7:]
        try:
            query = raw.query_params
            return query.get("token") if query is not None else None
        except Exception:
            return None

    def _dashboard_module(self):
        try:
            if "Dashboard" in self.sdk.module:
                return self.sdk.module.Dashboard
        except Exception:
            return None
        return None

    async def _authorized(self, request) -> bool:
        provided = self._extract_token(request)
        if not provided:
            return False
        provided = str(provided)
        dashboard = self._dashboard_module()
        if dashboard is not None:
            try:
                raw = getattr(request, "raw", request)
                if hasattr(dashboard, "verify_request") and dashboard.verify_request(raw):
                    return True
                if hasattr(dashboard, "verify_token") and dashboard.verify_token(provided):
                    return True
            except Exception:
                pass
        return secrets.compare_digest(provided, await self._own_token())

    def _guard(self, handler):
        async def wrapped(request):
            await self._announce_token()
            if not await self._authorized(request):
                return ({"error": "Unauthorized"}, 401)
            try:
                return await handler(request)
            except ApiError as e:
                return ({"error": str(e)}, e.status)
            except JSONDecodeError as e:
# 请求体不是合法 JSON：多为网关/代理吞掉 body 或空 POST；带请求头线索便于定位
                try:
                    raw = getattr(request, "raw", request)
                    headers = raw.headers
                    self.main.logger.warning(
                        f"api json body empty/invalid: {getattr(raw, 'url', '')} "
                        f"content-length={headers.get('content-length')} content-type={headers.get('content-type')}"
                    )
                except Exception:
                    pass
                return ({"error": "request body is missing or not valid JSON", "detail": str(e)}, 400)
            except Exception as e:
# 统一错误形状：意外异常不再裸 500，面板能读到原因；服务端留日志
                try:
                    self.main.logger.error(f"api handler failed: {type(e).__name__}: {e}")
                except Exception:
                    pass
                return ({"error": f"{type(e).__name__}: {e}"}, 500)

        return wrapped

    def _view_html(self) -> str:
# 模板组装缓存：/view 每请求读 ~30 个文件是面板打开慢的主因之一；
# 签名只 stat 文件（mtime_ns），无变化直接回缓存
        sig = self._view_sig()
        cached = self._view_cache
        if cached is not None and cached[0] == sig:
            return cached[1]
        try:
            html = self._vue_view_html()
        except OSError as e:
            # 模板文件缺失（安装不完整/覆盖升级残留）：给出可诊断页面而不是 500
            hint = (
                "<h2>QvQChat 前端模板缺失</h2>"
                f"<p>读取模板失败：{e}</p>"
                "<p>请完整重装模块：pip install --force-reinstall ErisPulse-QvQChat</p>"
            )
            return (
                "<!DOCTYPE html><html><head><meta charset='utf-8'><title>QvQChat</title></head>"
                "<body style='font-family:sans-serif;background:#0f1115;color:#e8ecf1;"
                "display:flex;align-items:center;justify-content:center;min-height:100vh'>"
                f"<div style='max-width:560px'>{hint}</div></body></html>"
            )
        self._view_cache = (sig, html)
        return html

    @staticmethod
    def _view_sig() -> tuple:
        web = TEMPLATES / "web"
        sig = []
        try:
            for p in sorted(web.rglob("*")):
                if p.is_file():
                    sig.append((p.name, p.stat().st_mtime_ns))
        except OSError:
            return ()
        return tuple(sig)

    @staticmethod
    def _inline_script(text: str) -> str:
        return "<script>" + text.replace("</script", "<\\/script") + "</script>"

    def _vue_view_html(self) -> str:
        web = TEMPLATES / "web"
        vendor = "".join(
            self._inline_script((web / "vendor" / name).read_text(encoding="utf-8"))
            for name in ("vue.global.prod.js", "naive-ui.prod.js")
        )
        css = (web / "styles" / "app.css").read_text(encoding="utf-8")
        html = (web / "app.html").read_text(encoding="utf-8")
        order = (
            "i18n", "store", "api", "theme", "md",
            "components/AppShell", "components/LoginPage", "components/PageOverview",
            "components/PageChat", "components/PageProviders", "components/PagePlatforms",
            "components/PagePersonas", "components/PageConfig", "components/PagePlugins",
            "components/PageSkills", "components/PageTasks", "components/PageMemory",
            "components/PageKnowledge", "components/PageSessions", "components/PageAudit",
            "components/PageStorage", "components/PageTools", "components/PageMcp",
            "components/PageOrchestrate", "components/BackupPanel", "components/PageInbox",
            "components/PageUsage",
            "components/SettingsSection", "components/SchemaForm", "components/QuickPanel",
            "components/Mascot", "main",
        )
        js = "".join(
            self._inline_script((web / f"{name}.js").read_text(encoding="utf-8"))
            for name in order
        )
        return (
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>QvQChat</title>"
            f"<link rel='icon' type='image/svg+xml' href='{FAVICON_HREF}'>"
            f"<style>html,body{{margin:0;padding:0;height:100%}}{css}</style>"
            f"</head><body>{html}{vendor}{js}</body></html>"
        )

    async def view_page(self, request):
        from starlette.responses import HTMLResponse

        return HTMLResponse(self._view_html(), headers={"Cache-Control": "no-store"})


    async def status(self, request):
        data = await self.main.get_status()
        data["takeovers"] = len(self.main.takeover)
        data["dashboard_auth"] = self._dashboard_module() is not None
        today = await self.main._usage_today()
        data["usage_today"] = {
            "tokens": int(today.get("tokens", 0) or 0),
            "calls": int(today.get("calls", 0) or 0),
            "limit": int(getattr(self.main.cfg, "daily_token_limit", 0) or 0),
        }
        return data

    async def logo(self, request):
        """供应商图标：正缓存直回本地字节；未命中立即 404 并后台补拉（请求零阻塞）。

        拉取失败的域写负缓存标记（24h），期间不再重试外网——被墙域名不会拖慢面板。
        """
        import re
        import threading
        import time
        from starlette.responses import Response

        domain = str(request.query_params.get("domain") or "").strip().lower()
        if not re.match(r"^[a-z0-9][a-z0-9.-]{2,78}$", domain):
            return Response(status_code=400)
        cache_dir = Path.home() / ".cache" / "erispulse-qvqchat" / "logos"
        cache_file = cache_dir / f"{domain}.bin"
        fail_file = cache_dir / f"{domain}.failed"
        headers = {"Cache-Control": "public, max-age=2592000, immutable"}
        if cache_file.exists():
            data = cache_file.read_bytes()
            if data:
                return Response(content=data, media_type=self._image_type(data), headers=headers)
        if fail_file.exists() and time.time() - fail_file.stat().st_mtime < 86400:
            return Response(status_code=404)
        threading.Thread(target=self._logo_fetch, args=(domain, cache_dir, cache_file, fail_file),
                         daemon=True).start()
        return Response(status_code=404)

    @staticmethod
    def _domain_family(domain: str) -> list:
        """API 域 → 图标候选域族：api.deepseek.com → [api.deepseek.com, deepseek.com, www.deepseek.com]。

        一般 LLM 网关域不放 favicon，回落主站根域保证有一个图标可拿。
        """
        parts = [p for p in domain.split(".") if p]
        root = ".".join(parts[-2:]) if len(parts) > 2 else domain
        family = [domain]
        if root != domain and root not in family:
            family.append(root)
        www = "www." + root
        if www not in family:
            family.append(www)
        return family

    def _logo_fetch(self, domain: str, cache_dir: Path, cache_file: Path, fail_file: Path) -> None:
        """后台补拉 favicon（每个源 4s 超时，成功写正缓存、失败写负缓存）。

        依次尝试本域 favicon → 本域 DDG → 根域 favicon → 根域 DDG → www 根域 → Google S2。
        """
        family = self._domain_family(domain)
        sources = []
        for d in family:
            sources.append(f"https://{d}/favicon.ico")
            sources.append(f"https://icons.duckduckgo.com/ip3/{d}.ico")
        sources.append(f"https://www.google.com/s2/favicons?sz=128&domain={family[-1].removeprefix('www.')}")
        data = b""
        for url in sources:
            try:
                resp = self._client_get_sync(url)
            except Exception:
                continue
            if resp is not None and len(resp) > 64 and self._image_type(resp):
                data = resp
                break
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            if data:
                cache_file.write_bytes(data)
                fail_file.unlink(missing_ok=True)
            else:
                fail_file.write_text("")
        except Exception:
            pass

    @staticmethod
    def _client_get_sync(url: str) -> bytes | None:
        """后台线程用同步 HTTP（urllib，4s 超时）补拉 favicon。"""
        try:
            import urllib.request as _ur

            req = _ur.Request(url, headers={"User-Agent": "ErisPulse-QvQChat/1.0"})
            with _ur.urlopen(req, timeout=4) as resp:
                if getattr(resp, "status", 200) == 200:
                    return resp.read()
        except Exception:
            return None
        return None

    @staticmethod
    def _image_type(data: bytes) -> str:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if data[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return "image/gif"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        if data[:5] == b"<svg " or data[:4] == b"<svg":
            return "image/svg+xml"
        return "image/x-icon"

    async def auth(self, request):
        return {"ok": True}

# ===== OpenAI 兼容端点：Bearer=view_token，映射 run_dashboard_chat =====

    async def _v1_authorized(self, request) -> bool:
        raw = getattr(request, "raw", request)
        try:
            auth = raw.headers.get("Authorization", "")
        except Exception:
            auth = ""
        token = await self._own_token()
        return bool(token) and auth == f"Bearer {token}"

    @staticmethod
    def _v1_message_text(content) -> str:
        return utils.content_text(content, sep="\n")

    async def v1_models(self, request):
        if not await self._v1_authorized(request):
            return ({"error": {"message": "Invalid API key", "type": "auth_error"}}, 401)
        data = [
            {"id": m["id"], "object": "model", "owned_by": "QvQChat"}
            for m in self.main.pool.list_models()
        ]
        return {"object": "list", "data": data}

    async def v1_chat_completions(self, request):
        import asyncio as _asyncio
        import json as _json

        if not await self._v1_authorized(request):
            return ({"error": {"message": "Invalid API key", "type": "auth_error"}}, 401)
        body = await request.json()
        messages = (body or {}).get("messages") or []
        user_text = ""
        for msg in reversed(messages):
            if isinstance(msg, dict) and msg.get("role") == "user":
                user_text = self._v1_message_text(msg.get("content"))
                break
        if not user_text.strip():
            return ({"error": {"message": "messages must contain a user message", "type": "invalid_request_error"}}, 400)
        api_user = str((body or {}).get("user") or "").strip()
        session = "dashboard:private:api" + (f"_{utils.sanitize_name(api_user)}" if api_user else "")
        model = str((body or {}).get("model") or "")
        comp_id = "chatcmpl-" + utils.new_id()
        created = int(utils.now_ts())

        def base_chunk():
            return {
                "id": comp_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model,
                "choices": [{"index": 0, "delta": {}, "finish_reason": None}],
            }

        if (body or {}).get("stream"):
            queue: _asyncio.Queue = _asyncio.Queue()

            def on_delta(piece: str) -> None:
                if piece:
                    queue.put_nowait(piece)

            async def runner():
                try:
                    await self.main.run_dashboard_chat(session, user_text, model=model, on_delta=on_delta)
                    queue.put_nowait(None)
                except Exception as e:
                    queue.put_nowait(e)

            async def gen():
                _asyncio.get_running_loop().create_task(runner())
                started = False
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    if isinstance(item, Exception):
                        yield "data: " + _json.dumps({"error": {"message": str(item)}}, ensure_ascii=False) + "\n\n"
                        yield "data: [DONE]\n\n"
                        return
                    delta = {"role": "assistant", "content": item} if not started else {"content": item}
                    started = True
                    piece = base_chunk()
                    piece["choices"][0]["delta"] = delta
                    yield "data: " + _json.dumps(piece, ensure_ascii=False) + "\n\n"
                if not started:
                    piece = base_chunk()
                    piece["choices"][0]["delta"] = {"role": "assistant", "content": ""}
                    yield "data: " + _json.dumps(piece, ensure_ascii=False) + "\n\n"
                last = base_chunk()
                last["choices"][0]["delta"] = {}
                last["choices"][0]["finish_reason"] = "stop"
                yield "data: " + _json.dumps(last, ensure_ascii=False) + "\n\n"
                yield "data: [DONE]\n\n"

            from starlette.responses import StreamingResponse

            return StreamingResponse(gen(), media_type="text/event-stream")

        try:
            reply = await self.main.run_dashboard_chat(session, user_text, model=model)
        except Exception as e:
            return ({"error": {"message": str(e), "type": "internal_error"}}, 500)
        return {
            "id": comp_id,
            "object": "chat.completion",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }

    UPLOAD_DIR = Path("data/QvQChat/uploads")

    def _save_upload(self, name: str, data: str) -> str | None:
        return self.main.conversations.save_upload(name, data)

    def _parse_chat_body(self, body: dict):

        body = body or {}
        text = str(body.get("text") or "").strip()
        images: list[str] = []
        file_blocks: list[str] = []
        for att in body.get("attachments") or []:
            if not isinstance(att, dict):
                continue
            name = str(att.get("name") or "file")
            mime = str(att.get("mime") or "").lower()
            data = str(att.get("data") or "")
            if not data:
                continue
            if mime.startswith("image/"):
                if len(images) < 3 and len(data) <= 7_000_000:
                    images.append(data if data.startswith("data:") else f"data:{mime};base64,{data}")
                saved = self._save_upload(name, data)
                if saved:
                    size = Path(saved).stat().st_size
                    file_blocks.append(texts.t("attachment_saved", name=name, path=saved, size=size))
            elif len(data) <= 20000 and not data.startswith("data:"):
                file_blocks.append(f"[attachment {name}]\n{data[:20000]}")
            else:
                saved = self._save_upload(name, data)
                if saved:
                    size = Path(saved).stat().st_size
                    file_blocks.append(
                        texts.t("attachment_saved", name=name, path=saved, size=size)
                    )
                else:
                    file_blocks.append(f"[attachment {name}]（保存失败，内容不可用）")
        if file_blocks:
            text = (text + "\n\n" + "\n\n".join(file_blocks)).strip()
        if not text and not images:
            return ({"error": "empty text"}, 400)
        session = str(body.get("session") or "dashboard:private:web")
        skills = [str(s) for s in (body.get("skills") or []) if str(s)]
        mcp_tools = [str(t) for t in (body.get("mcp_tools") or []) if str(t)]
        persona_id = str(body.get("persona") or "")
        model = str(body.get("model") or "")
        temperature = body.get("temperature")
        try:
            temperature = float(temperature) if temperature is not None else None
        except (TypeError, ValueError):
            temperature = None
        return text, images, session, skills, mcp_tools, persona_id, model, temperature

    async def chat_post(self, request):
        body = await request.json()
        parsed = self._parse_chat_body(body)
        if len(parsed) == 2 and isinstance(parsed[0], dict):
            return parsed
        text, images, session, skills, mcp_tools, persona_id, model, temperature = parsed
        if self._live.busy(session):
            return ({"error": "session busy"}, 409)
        try:
            reply = await self.main.run_dashboard_chat(
                session,
                text,
                images=images,
                skill_names=skills,
                mcp_tools=mcp_tools,
                persona_id=persona_id,
                model=model,
                temperature=temperature,
            )
        except Exception as e:
            return ({"error": str(e)}, 500)
        return {"reply": reply, "session": session}

    async def chat_stream(self, request):
        import asyncio as _asyncio
        import json as _json

        from starlette.responses import StreamingResponse

        from . import live as live_mod

        body = await request.json()
        parsed = self._parse_chat_body(body)
        if len(parsed) == 2 and isinstance(parsed[0], dict):
            return parsed
        text, images, session, skills, mcp_tools, persona_id, model, temperature = parsed
        if self._live.busy(session):
            return ({"error": "session busy"}, 409)

        run_live = self._live.start(session)
        on_delta, on_reset, on_tool_event, on_reasoning = live_mod.bind(run_live)

        async def run():
            try:
                reply = await self.main.run_dashboard_chat(
                    session,
                    text,
                    images=images,
                    skill_names=skills,
                    mcp_tools=mcp_tools,
                    persona_id=persona_id,
                    model=model,
                    temperature=temperature,
                    on_delta=on_delta,
                    on_reset=on_reset,
                    on_tool_event=on_tool_event,
                    on_reasoning=on_reasoning,
                )
                run_live.reply = reply
                run_live.status = "done"
                run_live.publish("done", {"reply": reply, "session": session})
            except _asyncio.CancelledError:
                partial, trace, rounds = run_live.partial_record()
                # 只调了工具、还没说话就被中止：也要落一条 assistant（带 rounds），
                # 否则上下文里最后一条是用户消息，刷新后看起来像"回答丢了"
                if partial or rounds or trace:
                    try:
                        await self.main.sessions.append(session, "assistant", partial, trace=trace, rounds=rounds)
                    except Exception:
                        pass
                run_live.reply = partial or None
                run_live.status = "done"
                run_live.publish("done", {"reply": partial, "session": session})
                raise
            except Exception as e:
                run_live.status = "error"
                run_live.error = str(e)
                run_live.publish("error", {"error": str(e)})
            finally:
                run_live.publish("end", {"status": run_live.status})

        async def gen():
            queue: _asyncio.Queue = _asyncio.Queue()
            run_live.subscribers.add(queue)
            task = _asyncio.create_task(run())
            run_live.task = task
            try:
                yield ": connected\n\n"
                yield f"event: meta\ndata: {_json.dumps({'session': session}, ensure_ascii=False)}\n\n"
                while True:
                    try:
                        event, data = await _asyncio.wait_for(queue.get(), timeout=15.0)
                    except _asyncio.TimeoutError:
                        yield ": ping\n\n"
                        continue
                    if event == "end":
                        break
                    yield f"event: {event}\ndata: {_json.dumps(data, ensure_ascii=False)}\n\n"
            finally:
                run_live.subscribers.discard(queue)

        return StreamingResponse(
            gen(),
            media_type="text/event-stream",
            # Content-Encoding: identity 让 gzip 中间件跳过 SSE（否则事件被攒成一坨才下发，前端看起来是"一大段一起蹦出来"）
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Content-Encoding": "identity"},
        )

    async def chat_cancel(self, request):
        body = await request.json()
        session = str((body or {}).get("session") or "")
        live = self._live.get(session) if session else None
        if live is None:
            return ({"error": "no live stream"}, 404)
        cancelled = live.cancel()
        return {"ok": cancelled}

    async def chat_live(self, request):
        session = self._query(request, "session")
        live = self._live.get(session) if session else None
        if live is None:
            return {"status": "idle"}
        return live.snapshot()

    async def chat_live_subscribe(self, request):
        import asyncio as _asyncio
        import json as _json

        from starlette.responses import StreamingResponse

        session = self._query(request, "session")
        live = self._live.get(session) if session else None
        if live is None:
            return ({"error": "no live stream"}, 404)

        async def gen():
            queue: _asyncio.Queue = _asyncio.Queue()
            live.subscribers.add(queue)
            try:
                yield "event: snapshot\ndata: " + _json.dumps(live.snapshot(), ensure_ascii=False) + "\n\n"
                while True:
                    try:
                        event, data = await _asyncio.wait_for(queue.get(), timeout=15.0)
                    except _asyncio.TimeoutError:
                        yield ": ping\n\n"
                        continue
                    if event == "end":
                        yield "event: end\ndata: " + _json.dumps({"status": live.status}, ensure_ascii=False) + "\n\n"
                        break
                    yield f"event: {event}\ndata: {_json.dumps(data, ensure_ascii=False)}\n\n"
            finally:
                live.subscribers.discard(queue)

        return StreamingResponse(
            gen(),
            media_type="text/event-stream",
            # Content-Encoding: identity 让 gzip 中间件跳过 SSE（否则事件被攒成一坨才下发，前端看起来是"一大段一起蹦出来"）
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Content-Encoding": "identity"},
        )

