from __future__ import annotations

import asyncio
from types import SimpleNamespace

from QvQChat.agent.persona import PersonaManager
from QvQChat.agent.tools import ToolRegistry


class FakeStorage:
    def __init__(self):
        self._data = {}

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value

    def delete(self, key):
        self._data.pop(key, None)

    def keys(self):
        return list(self._data)

    # ===== 异步接口（与框架 storage 一致；直连本 dict，不经桥接） =====

    async def aget(self, key, default=None):
        return self.get(key, default)

    async def aset(self, key, value):
        return self.set(key, value)

    async def adelete(self, key):
        return self.delete(key)

    async def aget_all_keys(self):
        return self.keys()

    async def aget_multi(self, keys):
        return {k: self.get(k, None) for k in keys}

    async def aset_multi(self, mapping):
        for k, v in mapping.items():
            self.set(k, v)
        return True

    async def adelete_multi(self, keys):
        for k in keys:
            self.delete(k)
        return True


class FakeLogger:
    def __init__(self):
        self.records = []

    def info(self, *args, **kwargs):
        self.records.append(("info", args))

    def warning(self, *args, **kwargs):
        self.records.append(("warning", args))

    def error(self, *args, **kwargs):
        self.records.append(("error", args))

    def debug(self, *args, **kwargs):
        self.records.append(("debug", args))


class FakeModuleManager:
    def __init__(self, catalog=None, module_classes=None):
        self._catalog = catalog or {}
        self._instances = {}
        self._module_classes = dict(module_classes or {})# 模块注册名 → 模块类（插件设置端点读 ConfigClass 用）
        self.calls = []
        self.handlers = {}

    def services(self, module_name=None):
        return self._catalog

    def list_registered(self):
        return list(dict.fromkeys(list(self._instances) + list(self._catalog)))

    async def call(self, module, service, *args, **kwargs):
        self.calls.append((module, service, args, kwargs))
        key = (module, service)
        if key in self.handlers:
            handler = self.handlers[key]
            if callable(handler):
                return handler(**kwargs)
            return handler
        instance = self._instances.get(module)
        if instance is not None and hasattr(instance, service):
            result = getattr(instance, service)(**kwargs)
            if asyncio.iscoroutine(result):
                result = await result
            return result
        raise RuntimeError(f"module {module} not available")

    def __contains__(self, name):
        return name in self._catalog or name in self._instances

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        if name in self._instances:
            return self._instances[name]
        try:
            return self._catalog[name]
        except KeyError:
            raise AttributeError(name) from None


class FakeLifecycle:
    def __init__(self):
        self.registered = []
        self.emitted = []

    def register(self, event, handler):
        self.registered.append((event, handler))

    def unregister(self, event, handler):
        self.registered = [
            (e, h) for e, h in self.registered if not (e == event and h == handler)
        ]

    async def emit(self, event, data=None, **kwargs):
        self.emitted.append((event, data))
# 与框架一致：emit 等待全部已注册处理器执行完毕（异常吞掉，不改写载荷）
        for registered_event, handler in list(self.registered):
            if registered_event != event:
                continue
            try:
                result = handler(data)
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                pass
        return data


class FakeClient:
    def __init__(self):
        self.requests = []
        self.status = 200
        self._json = {}
        self._text = ""
        self._data = b""

    async def post(self, url, **kwargs):
        self.requests.append(("POST", url, kwargs))
        return self

    async def json(self, **kwargs):
        return self._json

    async def text(self, encoding=None):
        return self._text

    async def read(self):
        return self._data


class _Pending:
    def __init__(self, value):
        self._value = value

    def __await__(self):
        async def _inner():
            return self._value
        return _inner().__await__()


class FakeSendChain:
    def __init__(self, sends=("Markdown", "Text"), fail_on=()):
        self.calls = []
        self._sends = set(sends)
        self._fail_on = set(fail_on)

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)

        def record(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            if name in self._fail_on:
                raise RuntimeError(f"{name} send failed")
            if name in self._sends:
                return _Pending({"status": "ok", "sent": name})
            return self

        return record


class FakeAdapter:
    def __init__(self, chain, sends):
        self.Send = chain
        self._sends = list(sends)

    async def call_api(self, endpoint, **params):
        return {"endpoint": endpoint, **params}

    def Request(self, request_id):
        self._request_calls = [request_id]

        class _Req:
            def __init__(self, outer):
                self._outer = outer

            def accept(self):
                self._outer._request_calls.append("accept")
                return {"accepted": True}

            def reject(self):
                self._outer._request_calls.append("reject")
                return {"accepted": False}

        return _Req(self)


class FakeAdapterManager:
    def __init__(self):
        self._adapters = {}
        self._sends = {}
        # 单适配器多账户隔离：默认单 bot（不加 @后缀）；测试可改为多 bot 触发隔离
        self.bots = {"bot": {"status": "running"}}

    def add(self, name, chain, sends=("Markdown", "Text")):
        self._adapters[name] = FakeAdapter(chain, sends)
        self._sends[name] = list(sends)

    def get(self, name):
        return self._adapters.get(name)

    def list_sends(self, name):
        return list(self._sends.get(name, []))

    def list_bots(self, platform):
        return {platform: self.bots}

    def get_status_summary(self):
        return {"adapters": {
            name: {"status": "started", "enabled": True,
                   "bots": {bid: {"status": "online", "last_active": 0, "info": {}} for bid in self.bots}}
            for name in self._adapters
        }}

    def list_registered(self):
        return list(self._adapters)


class FakeChatEvent:
    def __init__(self, text="", images=None, platform="onebot11", group=True,
                 group_id="1", user_id="u1", user_name="群主", at=False, account="bot",
                 reply_message_id="", reply_sender=""):
        self._text = text
        self._images = images or []
        self._platform = platform
        self._group = group
        self._gid = group_id
        self._uid = user_id
        self._name = user_name
        self._at = at
        self._account = str(account)
        self._reply_mid = str(reply_message_id)
        self._reply_sender = str(reply_sender)
        self.replies = []
        self.claimed = False

    def get_alt_message(self):
        return self._text

    def is_group_message(self):
        return self._group

    def is_private_message(self):
        return not self._group

    def is_at_message(self):
        return self._at

    def is_command(self):
        return False

    def get_group_id(self):
        return self._gid

    def get_platform(self):
        return self._platform

    def get_user_id(self):
        return self._uid

    def get_user_nickname(self):
        return self._name

    def get_sender(self):
        return {"nickname": self._name}

    def get_self_account_id(self):
        return self._account

    def supports(self, method):
        return method == "Text"

    def done(self, *args, **kwargs):
        self.claimed = True

    async def reply(self, content, method="Text", quote=False):
        self.replies.append((method, content))

    async def history(self, n):
        return []

    def get(self, key, default=None):
        return default

    def get_message(self):
        segments = []
        if self._reply_mid:
            data = {"message_id": self._reply_mid}
            if self._reply_sender:
                data["sender"] = {"user_id": self._reply_sender}
            segments.append({"type": "reply", "data": data})
        for url in self._images:
            segments.append({"type": "image", "data": {"url": url}})
        if self._text:
            segments.append({"type": "text", "data": {"text": self._text}})
        return segments


class FakeInteraction:
    @staticmethod
    def make_key(event):
        return "fake:interaction:key"


class FakePlatformEvent:
    """非消息事件桩（notice/request 共用）：OB12 口径 type/detail_type/sub_type。"""

    def __init__(self, ev_type="notice", detail_type="notify", sub_type="poke",
                 platform="onebot11", group_id="", user_id="u1", operator_id="",
                 target_id="", account="bot", nickname="路人", event_id="",
                 request_id="", comment="", raw=None, time_ts=0):
        self._d = {
            "id": event_id or f"{ev_type}-evt-1",
            "time": time_ts,
            "type": ev_type,
            "detail_type": detail_type,
            "sub_type": sub_type,
            "group_id": group_id,
            "user_id": user_id,
            "operator_id": operator_id,
            "target_id": target_id,
            "request_id": request_id,
            "comment": comment,
            f"{platform}_raw": raw if raw is not None else {"detail_type": detail_type},
        }
        self._platform = platform
        self._account = str(account)
        self._nickname = nickname
        self.replies = []
        self.claimed = False

    def get(self, key, default=None):
        return self._d.get(key, default)

    def get_type(self):
        return self._d["type"]

    def get_detail_type(self):
        return self._d["detail_type"]

    def get_platform(self):
        return self._platform

    def get_group_id(self):
        return self._d["group_id"]

    def get_user_id(self):
        return self._d["user_id"]

    def get_operator_id(self):
        return self._d["operator_id"]

    def get_target_id(self):
        return self._d["target_id"]

    def get_user_nickname(self):
        return self._nickname

    def get_sender(self):
        return {"nickname": self._nickname}

    def get_self_account_id(self):
        return self._account

    def get_request_id(self):
        return self._d["request_id"]

    def get_comment(self):
        return self._d["comment"]

    def get_alt_message(self):
        return ""

    def get_message(self):
        return []

    def is_group_message(self):
        return bool(self._d["group_id"])

    def is_private_message(self):
        return not self.is_group_message()

    def is_at_message(self):
        return False

    def supports(self, method):
        return method == "Text"

    def done(self, *args, **kwargs):
        self.claimed = True

    async def reply(self, content, method="Text", quote=False):
        self.replies.append((method, content))


def FakeNoticeEvent(**kw):
    kw.setdefault("ev_type", "notice")
    return FakePlatformEvent(**kw)


def FakeRequestEvent(**kw):
    kw.setdefault("ev_type", "request")
    kw.setdefault("detail_type", "friend")
    kw.setdefault("request_id", "req-1")
    return FakePlatformEvent(**kw)


class FakeConfig:
    """sdk.config 替身：getConfig(key) 取整节（含点路径子键合并），setConfig 记录调用。"""

    def __init__(self):
        self._data = {}
        self.sets = []

    def getConfig(self, key, default=None):
        result = {}
        base = self._data.get(key)
        if isinstance(base, dict):
            result.update(base)
        prefix = key + "."
        for stored_key, value in self._data.items():
            if isinstance(stored_key, str) and stored_key.startswith(prefix):
                result[stored_key[len(prefix):]] = value
        return result if result else default

    def setConfig(self, key, value):
        self.sets.append((key, value))
        self._data[key] = value


class FakeSDK:
    def __init__(self, catalog=None):
        self.storage = FakeStorage()
        self.logger = FakeLogger()
        self.module = FakeModuleManager(catalog)
        self.lifecycle = FakeLifecycle()
        self.client = FakeClient()
        self.adapter = FakeAdapterManager()
        self.interaction = SimpleNamespace(make_key=lambda event: "fake:interaction:key")
        self.config_sets = []# 兼容旧断言（与 config.sets 同一列表）
        self.config = FakeConfig()
        self.config.sets = self.config_sets


def make_config(**overrides):
    base = dict(
        default_model="",
        temperature=0.7,
        max_tokens=0,
        model_failover=True,
        reply_private=True,
        reply_at=True,
        wake_prefixes=[],
        admins=[],
        admin_tools=[],
        safe_tools=[],
        safe_commands=["ping *"],
        security_level="standard",
        trust_agent=False,
        sensitive_paths=["config", ".env", "*.key", "*.pem", "*.db", "*.sqlite*"],
        self_config=True,
        work_dirs=[],
        command_timeout=30,
        blocked_patterns=[],
        confirm_timeout=60,
        context_limit=30,
        history_seed=20,
        forward_platforms=["*"], no_forward_platforms=[],
        forward_min_messages=3,
        forward_threshold=600,
        context_summary=True,
        context_compress_tokens=128000,
        tool_notice_mode="brief",
        aggregate_window=5.0,
# H2 分级窗口缺省走回退（0=用 aggregate_window），让既有按 aggregate_window 调时的测试保持语义
        debounce_group_seconds=0.0,
        debounce_mention_seconds=0.0,
        humanize_echo_filter=True,
        interrupt_mode="queue",
        max_concurrent_requests=0,
        interject_stale_seconds=90,
        file_tools_enabled=True,
        file_workdir="data/QvQChat/work",
        file_max_read_chars=20000,
        file_max_write_chars=200000,
        file_max_download_mb=20,
        provider_load_steering=True,
        provider_steer_active=2,
        provider_steer_keep=[],
        log_debug=False,
        persist_thinking=True,
        effort_smalltalk="",
        usage_warn_at=80,
        profile_enabled=True,
        profile_consolidate_hours=6,
        storage_auto_maintain=True,
        storage_maintain_hours=24,
        trash_retention_days=14,
        work_retention_days=30,
        skills_dir="data/QvQChat/skills",
        skills_disabled=[],
        memory_max=200,
        memory_recall=6,
        tool_timeout=120,
        max_tool_rounds=50,
        max_tool_calls=150,
        disabled_tools=[],
        eco_exclude=["QvQChat"],
        eco_include=[],
        mcp_timeout=30,
        extra_prompts=[],
        owner_only=False,
        user_rate_limit=0,
        group_isolation=False,
        stt_provider="",
        stt_module="",
        whisper_model="base",
        stt_language="zh",
        kb_auto_inject=True,
        kb_top_k=2,
        task_check_interval=20,
        task_use_cron_module=True,
        view_token="",
        daily_token_limit=0,
        usage_retention_days=14,
        think_prefill_text="",
    )
    base.update(overrides)
    return SimpleNamespace(**base)


class FakeMain:
    def __init__(self, catalog=None, **config_overrides):
        from QvQChat.conversation.memory import MemoryStore
        from QvQChat.conversation.service import ConversationService
        from QvQChat.engine.pool import ModelPool
        from QvQChat.scheduler import Scheduler

        self.sdk = FakeSDK(catalog)
        self.cfg = make_config(**config_overrides)
        self.logger = self.sdk.logger
        self.registry = ToolRegistry()
        self.personas = PersonaManager(self.sdk)
        self.conversations = ConversationService(self)
        self.sessions = self.conversations
        from QvQChat.conversation.delivery import Delivery
        self.delivery = Delivery(self)
        self.memory = MemoryStore(self.sdk, self.cfg)
        from QvQChat.conversation.knowledge import KnowledgeBase
        self.knowledge = KnowledgeBase(self.sdk, self.cfg)
        self.pool = ModelPool(self.sdk, self.cfg)
        self.scheduler = Scheduler(self)
        from QvQChat.triggers import TriggerManager

        self.triggers = TriggerManager(self)
        from QvQChat.bridge.mcp import MCPManager
        from QvQChat.skills import SkillManager

        self.skills = SkillManager(self.sdk, self.cfg)
        self.mcp = MCPManager(self)
        from QvQChat.runtime_state import RuntimeState

        self.rt = RuntimeState()
        self.takeover = {}
        self.plugin_settings_catalog = {}
        self.audits = []
        self.tasks_fired = []
        self.prompts = []
        self.spawned = []

    def spawn(self, coro):
# 与框架 Module.spawn 对齐：后台任务立即调度（测试可 await main.spawned 收敛）
        task = asyncio.ensure_future(coro)
        self.spawned.append(task)
        return task

    def is_admin(self, user_id, origin="chat", platform=""):
        from QvQChat.runtime.authorization import is_admin_user

        return is_admin_user(self.cfg, user_id, origin, platform)

    def audit(self, tool, detail, ctx=None):
        # 双模兼容：Main.audit 已 async，面板 handler 会 await；而尚未迁移的
        # tools_builtin 仍同步直调。同步立即记账 + 返回可 await 的 _Pending，
        # 两种调用形态都生效（真实现统一 async 后此桩可整体改 async）。
        self.audits.append({"tool": tool, "detail": detail})
        return _Pending(None)

    async def record_usage(self, chat_key, usage, model="", origin=""):
        from QvQChat.Main import Main

        await Main.record_usage(self, chat_key, usage, model, origin=origin)

    async def _usage_today(self):
        from QvQChat.Main import Main

        return await Main._usage_today(self)

    async def _prune_usage(self, today: str) -> None:
        from QvQChat.Main import Main

        await Main._prune_usage(self, today)

    async def _append_flow(self, today: str, chat_key: str, origin: str, model: str, usage: dict) -> None:
        from QvQChat.Main import Main

        await Main._append_flow(self, today, chat_key, origin, model, usage)

    async def _usage_flow(self, days: int = 7):
        from QvQChat.Main import Main

        return await Main._usage_flow(self, days)

    async def _usage_history(self, days=14):
        from QvQChat.Main import Main

        return await Main._usage_history(self, days)

    async def run_task(self, task):
        self.tasks_fired.append(task)

    async def run_prompt(self, chat_key, prompt, **kwargs):
        self.prompts.append((chat_key, prompt, kwargs))
        return "ok"


class FakePool:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    async def chat(self, request):
        self.requests.append(request)
        return self.responses.pop(0)


CTX_KEYS = {
    "main", "sdk", "config", "chat_key", "session_key", "platform",
    "detail_type", "target_id", "user_id", "event", "origin", "confirmer",
}


def make_ctx(main=None, **overrides):
    from QvQChat.agent.tools import ToolContext

    ctx_fields = {k: v for k, v in overrides.items() if k in CTX_KEYS}
    cfg_fields = {k: v for k, v in overrides.items() if k not in CTX_KEYS}
    if main is None:
        main = FakeMain(**cfg_fields)
    elif cfg_fields:
        data = vars(main.cfg).copy()
        data.update(cfg_fields)
        main.cfg = SimpleNamespace(**data)
    base = dict(
        main=main,
        sdk=main.sdk,
        config=main.cfg,
        chat_key="test:private:1",
        session_key="test:bot:1:1",
        platform="test",
        detail_type="private",
        target_id="1",
        user_id="1",
        event=None,
        origin="chat",
        confirmer=None,
    )
    base.update(ctx_fields)
    return ToolContext(**base)


class FakeRequest:
    def __init__(self, token=None, bearer=None, body=None, query=None):
        self.method = "POST" if body is not None else "GET"
        self.headers = {}
        if bearer:
            self.headers["Authorization"] = f"Bearer {bearer}"
        self.query_params = {"token": token} if token else {}
        self.query_params.update(query or {})
        self._body = body if body is not None else {}

    async def json(self):
        return self._body


def make_console_host(**config_overrides) -> FakeMain:
    """带齐面板接口所需部件的替身宿主。

    在 FakeMain 上补生态桥、参与管理器、扩展宿主，并让状态查询沿用 Main 的实现。
    返回后需自行 await host.extensions.start()。
    """
    from types import MethodType

    from QvQChat.bridge.ecosystem import EcosystemBridge
    from QvQChat.extensions import ExtensionHost
    from QvQChat.Main import Main
    from QvQChat.participation import ParticipationManager
    from QvQChat.runtime.flows import FlowRuntime

    main = FakeMain(**config_overrides)
    main.eco = EcosystemBridge(main)
    main.flows = FlowRuntime(main)
    main.run_data_migrations = MethodType(Main.run_data_migrations, main)
    main.participation = ParticipationManager(main)
    main.extensions = ExtensionHost(main)
    main.get_status = MethodType(Main.get_status, main)
    main.participation_status = MethodType(Main.participation_status, main)
    return main


class FakeRouter:
    """sdk.router 替身：按 (方法, 完整路径) 记录登记的处理器。"""

    def __init__(self):
        self.routes: dict[tuple[str, str], object] = {}

    def register_http_route(self, module_name, path, handler, methods=None):
        for method in methods or ["POST"]:
            self.routes[(method, f"/{module_name}{path}")] = handler


class NoopDashboard:
    """sdk.Dashboard 替身：视图注册不做任何事。"""

    def unregister_view(self, *args, **kwargs):
        return None

    def register_view(self, *args, **kwargs):
        return None


def wire_dashboard(manager) -> dict[tuple[str, str], object]:
    """让 DashboardManager 把路由登记到 FakeRouter 上；返回 (方法, 完整路径) 到已包裹鉴权的处理器的映射。"""
    router = FakeRouter()
    manager.sdk.router = router
    manager.sdk.Dashboard = NoopDashboard()
    manager.register()
    return router.routes
