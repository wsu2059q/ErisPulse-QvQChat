"""扩展基类、API 门面与声明式扩展。"""

from __future__ import annotations

from abc import ABC
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from typing import Any, ClassVar

from .constants import KIND_MODULE, KIND_PROCESS
from .contributions import Contributions, HookSpec, ToolSpec
from .errors import ExtensionError, PermissionDeniedError
from .hooks import HookDispatcher
from .manifest import ExtensionManifest
from .permissions import Permission, PermissionGrant
from .storage import ExtensionStorage, StorageBackend
from .tools import PublishResult, ToolCatalog

__all__ = [
    "DeclaredExtension",
    "Extension",
    "ExtensionAPI",
    "ExtensionFactory",
    "ExtensionSource",
    "ModuleCaller",
    "ModuleLoader",
]

ModuleCaller = Callable[..., Awaitable[Any]]
ExtensionFactory = Callable[["ExtensionAPI"], Awaitable["Extension"]]
ModuleLoader = Callable[[str], Awaitable[tuple[ExtensionManifest, Contributions] | None]]


class _NullLogger:
    def __getattr__(self, name: str) -> Callable[..., None]:
        return lambda *args, **kwargs: None


class ExtensionAPI:
    """扩展 API 门面

    :attribute manifest: [ExtensionManifest] 扩展清单
    :attribute extension_id: [str] 扩展 id
    :attribute logger: [Any] 日志对象
    :attribute storage: [ExtensionStorage] 扩展专属命名空间存储
    """

    def __init__(
        self,
        *,
        manifest: ExtensionManifest,
        grant: PermissionGrant,
        backend: StorageBackend,
        hooks: HookDispatcher,
        catalog: ToolCatalog,
        logger: Any = None,
        module_call: ModuleCaller | None = None,
        on_publish: Callable[[str, PublishResult], None] | None = None,
    ) -> None:
        """初始化门面

        :param manifest: [ExtensionManifest] 扩展清单
        :param grant: [PermissionGrant] 权限授予结果
        :param backend: [StorageBackend] 键值存储后端
        :param hooks: [HookDispatcher] 钩子分发器
        :param catalog: [ToolCatalog] 工具目录
        :param logger: [Any | None] 日志对象 (默认: None，使用空操作日志)
        :param module_call: [ModuleCaller | None] 跨模块调用函数 (默认: None，不可跨模块调用)
        :param on_publish: [Callable[[str, PublishResult], None] | None] 工具发布结果的记录回调，
            形态为 on_publish(扩展 id, 发布结果) (默认: None，不记录)
        """
        self.manifest = manifest
        self.grant = grant
        self.extension_id = manifest.id
        self.logger = logger if logger is not None else _NullLogger()
        self.storage = ExtensionStorage(backend, manifest.id, checker=self.require)
        self._hooks = hooks
        self._catalog = catalog
        self._module_call = module_call
        self._on_publish = on_publish

    def has_permission(self, permission: Permission | str) -> bool:
        """判断某权限是否已授予本扩展

        :param permission: [Permission | str] 权限
        :return: bool 已声明且未被拒绝时为 True
        """
        return self.grant.is_granted(Permission.parse(permission))

    def require(self, permission: Permission | str) -> None:
        """断言本扩展持有某权限

        :param permission: [Permission | str] 权限
        :raises PermissionDeniedError: 权限未授予时抛出
        """
        item = Permission.parse(permission)
        if not self.grant.is_granted(item):
            raise PermissionDeniedError(
                f"extension {self.extension_id} is not granted {item.value}",
                extension_id=self.extension_id,
                permission=item.value,
            )

    def publish_tools(self, specs: Iterable[ToolSpec]) -> PublishResult:
        """发布本扩展的当前全部工具，替换此前发布的工具

        :param specs: [Iterable[ToolSpec]] 工具贡献
        :return: PublishResult 发布处理结果；被扣留的工具同时记入该扩展的状态
        :raises PermissionDeniedError: 未持有 tools.register 权限时抛出
        """
        self.require(Permission.TOOLS_REGISTER)
        result = self._catalog.publish(self.extension_id, specs, granted=self.grant.granted)
        if self._on_publish is not None:
            self._on_publish(self.extension_id, result)
        return result

    def register_hook(self, spec: HookSpec) -> None:
        """登记一个管线钩子处理器，归属本扩展，随本扩展停用一并回收

        :param spec: [HookSpec] 钩子贡献
        :raises PermissionDeniedError: 未持有 hooks.register 权限时抛出
        """
        self.require(Permission.HOOKS_REGISTER)
        self._hooks.register(spec, owner=self.extension_id)

    async def call_module(
        self,
        module: str,
        service: str,
        *args: Any,
        timeout: float | None = None,
        **kwargs: Any,
    ) -> Any:
        """调用另一个 ErisPulse 模块的服务方法

        :param module: [str] 目标模块名
        :param service: [str] 目标模块的服务方法名
        :param args: [Any] 位置参数
        :param timeout: [float | None] 超时（秒），None 表示使用框架默认超时 (默认: None)
        :param kwargs: [Any] 关键字参数
        :return: Any 目标方法的返回值
        :raises PermissionDeniedError: 未持有 module.call 权限时抛出
        :raises ExtensionError: 当前环境未提供跨模块调用时抛出
        """
        self.require(Permission.MODULE_CALL)
        if self._module_call is None:
            raise ExtensionError("module calls are not available", extension_id=self.extension_id)
        return await self._module_call(module, service, *args, timeout=timeout, **kwargs)


class Extension(ABC):
    """进程内扩展基类

    :attribute MANIFEST: [ClassVar[ExtensionManifest]] 扩展清单，由子类声明
    :attribute api: [ExtensionAPI] 内核注入的 API 门面
    :attribute logger: [Any] 日志对象
    :attribute storage: [ExtensionStorage] 扩展专属命名空间存储
    """

    MANIFEST: ClassVar[ExtensionManifest]

    def __init__(self, api: ExtensionAPI) -> None:
        """初始化扩展

        :param api: [ExtensionAPI] 内核注入的 API 门面
        """
        self.api = api
        self.logger = api.logger
        self.storage = api.storage

    @property
    def manifest(self) -> ExtensionManifest:
        """扩展清单

        :return: ExtensionManifest 类属性 MANIFEST
        """
        return self.MANIFEST

    def contributions(self) -> Contributions:
        """声明本扩展的静态贡献

        :return: Contributions 贡献；默认不含任何贡献
        """
        return Contributions()

    async def on_activate(self) -> None:
        """激活回调。内核在登记静态贡献之后调用，用于建立连接、预热缓存等异步准备；

        :raises Exception: 任何异常都使激活失败，扩展进入 FAILED 状态
        """

    async def on_deactivate(self) -> None:
        """停用回调。内核在回收本扩展全部贡献之前调用；异常与超时不阻断回收"""


class DeclaredExtension(Extension):
    """声明式扩展：清单与贡献在构造时给出

    :attribute declared: [Contributions] 声明的贡献
    """

    declared: Contributions

    def __init__(
        self,
        api: ExtensionAPI,
        manifest: ExtensionManifest,
        contributions: Contributions | None = None,
        *,
        on_activate: Callable[[DeclaredExtension], Awaitable[None]] | None = None,
        on_deactivate: Callable[[DeclaredExtension], Awaitable[None]] | None = None,
    ) -> None:
        """初始化声明式扩展

        :param api: [ExtensionAPI] 内核注入的 API 门面
        :param manifest: [ExtensionManifest] 扩展清单
        :param contributions: [Contributions | None] 声明的贡献 (默认: None)
        :param on_activate: [Callable | None] 激活回调 (默认: None)
        :param on_deactivate: [Callable | None] 停用回调 (默认: None)
        """
        super().__init__(api)
        self._manifest = manifest
        self.declared = contributions or Contributions()
        self._on_activate = on_activate
        self._on_deactivate = on_deactivate

    @property
    def manifest(self) -> ExtensionManifest:
        """扩展清单

        :return: ExtensionManifest 构造时给出的清单
        """
        return self._manifest

    def contributions(self) -> Contributions:
        """声明本扩展的静态贡献

        :return: Contributions 构造时给出的贡献
        """
        return self.declared

    async def on_activate(self) -> None:
        """激活回调：执行构造时给出的回调

        :raises Exception: 回调抛出的任何异常使激活失败
        """
        if self._on_activate is not None:
            await self._on_activate(self)

    async def on_deactivate(self) -> None:
        """停用回调：执行构造时给出的回调；回调异常记入本扩展日志，不向外传播"""
        if self._on_deactivate is not None:
            try:
                await self._on_deactivate(self)
            except Exception as e:
                self.logger.warning(f"on_deactivate failed: {type(e).__name__}: {e}")


@dataclass
class ExtensionSource:
    """扩展来源

    :attribute factory: [ExtensionFactory] 把 ExtensionAPI 变成扩展实例的工厂
    :attribute kind: [str] 来源类别："builtin"、"process" 或 "module"
    :attribute key: [str] 来源键：进程内来源为扩展 id，模块来源为模块名
    :attribute manifest: [ExtensionManifest | None] 已知的清单；远程来源在解析前为 None
    :attribute resolver: [Callable[[], Awaitable[ExtensionManifest | None]] | None] 清单解析器
    """

    factory: ExtensionFactory
    kind: str = KIND_PROCESS
    key: str = ""
    manifest: ExtensionManifest | None = None
    resolver: Callable[[], Awaitable[ExtensionManifest | None]] | None = None

    @classmethod
    def of(cls, extension_cls: type[Extension], *, kind: str = KIND_PROCESS) -> ExtensionSource:
        """以扩展类构造来源

        :param extension_cls: [type[Extension]] 扩展类，须声明类属性 MANIFEST
        :param kind: [str] 来源类别，取值 KIND_* (默认: KIND_PROCESS)
        :return: ExtensionSource 来源
        """

        async def factory(api: ExtensionAPI) -> Extension:
            return extension_cls(api)

        manifest = getattr(extension_cls, "MANIFEST", None)
        if not isinstance(manifest, ExtensionManifest):
            raise ExtensionError(f"{extension_cls.__name__} must declare a MANIFEST of type ExtensionManifest")
        return cls(factory=factory, kind=kind, key=manifest.id, manifest=manifest)

    @classmethod
    def declared(
        cls,
        manifest: ExtensionManifest,
        contributions: Contributions | None = None,
        *,
        on_activate: Callable[[DeclaredExtension], Awaitable[None]] | None = None,
        on_deactivate: Callable[[DeclaredExtension], Awaitable[None]] | None = None,
        kind: str = KIND_PROCESS,
    ) -> ExtensionSource:
        """以清单与贡献直接构造来源

        :param manifest: [ExtensionManifest] 扩展清单
        :param contributions: [Contributions | None] 声明的贡献 (默认: None)
        :param on_activate: [Callable | None] 激活回调 (默认: None)
        :param on_deactivate: [Callable | None] 停用回调 (默认: None)
        :param kind: [str] 来源类别，取值 KIND_* (默认: KIND_PROCESS)
        :return: ExtensionSource 来源
        """

        async def factory(api: ExtensionAPI) -> Extension:
            return DeclaredExtension(api, manifest, contributions, on_activate=on_activate, on_deactivate=on_deactivate)

        return cls(factory=factory, kind=kind, key=manifest.id, manifest=manifest)

    @classmethod
    def module(cls, module_name: str, loader: ModuleLoader) -> ExtensionSource:
        """以 ErisPulse 模块构造来源。清单与贡献在每次激活时由 loader 从模块读取

        :param module_name: [str] 模块名
        :param loader: [ModuleLoader] 读取模块清单与贡献的函数
        :return: ExtensionSource 来源
        """
        holder: dict[str, Any] = {}

        async def resolve() -> ExtensionManifest | None:
            loaded = await loader(module_name)
            if loaded is None:
                holder.pop("payload", None)
                return None
            holder["payload"] = loaded
            return loaded[0]

        async def factory(api: ExtensionAPI) -> Extension:
            payload = holder.get("payload")
            if payload is None:
                raise ExtensionError(f"module {module_name} provides no extension", extension_id=api.extension_id)
            return DeclaredExtension(api, payload[0], payload[1])

        return cls(factory=factory, kind=KIND_MODULE, key=module_name, manifest=None, resolver=resolve)
