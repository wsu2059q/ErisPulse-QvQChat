"""扩展注册表：登记、校验、激活与贡献回收。"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from .constants import (
    EXTENSION_ACTIVATE_TIMEOUT_SECS,
    EXTENSION_DEACTIVATE_TIMEOUT_SECS,
    KIND_BUILTIN,
    KIND_MODULE,
    KIND_PROCESS,
    SYNC_INVALID,
    SYNC_REMOVED,
)
from .contributions import Contributions
from .errors import ApiVersionError, ExtensionNotFoundError, ExtensionStateError, ManifestError
from .extension import Extension, ExtensionAPI, ExtensionSource, ModuleCaller
from .hooks import HookDispatcher
from .manifest import ExtensionManifest
from .permissions import SENSITIVE_PERMISSIONS, Permission, PermissionGrant, PermissionPolicy
from .storage import MemoryStorage, StorageBackend
from .tools import WITHHELD_PERMISSION, PublishResult, ToolCatalog, ToolRecord

__all__ = [
    "COLLECT_HOOKS",
    "COLLECT_KNOWLEDGE",
    "COLLECT_MEDIA",
    "COLLECT_MEMORIES",
    "COLLECT_PANEL",
    "COLLECT_PERSONAS",
    "COLLECT_PROMPTS",
    "COLLECT_PROVIDERS",
    "COLLECT_SKILLS",
    "KIND_BUILTIN",
    "KIND_MODULE",
    "KIND_PROCESS",
    "ExtensionEntry",
    "ExtensionRegistry",
    "ExtensionState",
]

COLLECT_HOOKS = "hooks"
COLLECT_PROMPTS = "prompts"
COLLECT_SKILLS = "skills"
COLLECT_KNOWLEDGE = "knowledge"
COLLECT_MEMORIES = "memories"
COLLECT_PERSONAS = "personas"
COLLECT_MEDIA = "media"
COLLECT_PROVIDERS = "providers"
COLLECT_PANEL = "panel"


class ExtensionState(StrEnum):
    """扩展状态

    :attribute REGISTERED: 已登记且可激活，当前未激活
    :attribute WAITING_DEPENDENCIES: 等待清单声明依赖的 ErisPulse 模块加载
    :attribute PENDING_APPROVAL: 等待运营方批准
    :attribute ACTIVE: 已激活，贡献已生效
    :attribute FAILED: 最近一次激活失败
    :attribute DISABLED: 被运营方停用
    """

    REGISTERED = "registered"
    WAITING_DEPENDENCIES = "waiting_dependencies"
    PENDING_APPROVAL = "pending_approval"
    ACTIVE = "active"
    FAILED = "failed"
    DISABLED = "disabled"


@dataclass
class ExtensionEntry:
    """注册表中的一个扩展

    :attribute manifest: [ExtensionManifest] 扩展清单
    :attribute state: [ExtensionState] 当前状态
    :attribute kind: [str] 来源类别："builtin"、"process" 或 "module"
    :attribute module: [str] 承载该扩展的模块名，非模块来源为空串
    :attribute grant: [PermissionGrant] 权限授予结果
    :attribute detail: [str] 状态说明：等待依赖时为缺失的模块名，等待审批时为触发审批的权限名
    :attribute error: [str] 最近一次激活失败的原因
    :attribute failures: [int] 累计激活失败次数
    :attribute contributions: [Contributions] 当前生效的贡献
    :attribute withheld_tools: [dict[str, str]] 被扣留的工具名到原因的映射
    :attribute activated_at: [float] 最近一次激活成功的时间戳（秒），从未激活为 0.0
    :attribute instance: [Extension | None] 当前激活的扩展实例
    :attribute order: [int] 登记序号，按登记先后递增
    :attribute dropped: [dict[str, int]] 因权限未授予而未登记的贡献类别到数量的映射
    """

    manifest: ExtensionManifest
    state: ExtensionState
    kind: str
    module: str = ""
    grant: PermissionGrant = field(default_factory=lambda: PermissionGrant(declared=frozenset()))
    detail: str = ""
    error: str = ""
    failures: int = 0
    contributions: Contributions = field(default_factory=Contributions)
    withheld_tools: dict[str, str] = field(default_factory=dict)
    dropped: dict[str, int] = field(default_factory=dict)
    activated_at: float = 0.0
    instance: Extension | None = None
    order: int = 0

    def status(self) -> dict[str, Any]:
        """导出状态摘要

        :return: dict[str, Any] 含清单字段、状态、权限授予结果、贡献数量与被扣留的工具
        """
        return {
            **self.manifest.to_dict(),
            "state": self.state.value,
            "kind": self.kind,
            "module": self.module,
            "granted": sorted(item.value for item in self.grant.granted),
            "denied": sorted(item.value for item in self.grant.denied),
            "detail": self.detail,
            "error": self.error,
            "failures": self.failures,
            "counts": self.contributions.counts(),
            "withheld_tools": dict(self.withheld_tools),
            "dropped": dict(self.dropped),
            "activated_at": self.activated_at,
        }


class _ContributionStore:
    def __init__(self) -> None:
        self._items: dict[str, dict[str, tuple[Any, ...]]] = {}

    def put(self, kind: str, owner: str, items: tuple[Any, ...]) -> None:
        self._items.setdefault(kind, {})[owner] = items

    def remove(self, owner: str) -> int:
        removed = 0
        for owners in self._items.values():
            removed += len(owners.pop(owner, ()))
        return removed

    def all(self, kind: str) -> tuple[tuple[str, Any], ...]:
        return tuple((owner, item) for owner, items in self._items.get(kind, {}).items() for item in items)

    def clear(self) -> None:
        self._items.clear()


class ExtensionRegistry:
    """扩展注册表

    :ivar hooks: [HookDispatcher] 钩子分发器，已激活扩展的钩子处理器登记于此
    :ivar catalog: [ToolCatalog] 工具目录，已激活扩展的工具发布于此
    :ivar policy: [PermissionPolicy] 权限授予策略
    """

    def __init__(
        self,
        *,
        policy: PermissionPolicy | None = None,
        backend: StorageBackend | None = None,
        logger: Any = None,
        clock: Callable[[], float] = time.time,
        module_call: ModuleCaller | None = None,
        available_modules: Callable[[], Iterable[str]] | None = None,
        activate_timeout: float = EXTENSION_ACTIVATE_TIMEOUT_SECS,
        deactivate_timeout: float = EXTENSION_DEACTIVATE_TIMEOUT_SECS,
    ) -> None:
        """初始化注册表

        :param policy: [PermissionPolicy | None] 权限授予策略 (默认: None，声明即授予)
        :param backend: [StorageBackend | None] 扩展存储后端 (默认: None，使用内存存储)
        :param logger: [Any | None] 日志对象，需提供 info、warning、debug 方法 (默认: None，不输出日志)
        :param clock: [Callable[[], float] 墙上时钟，用于记录激活时间 (默认: time.time)
        :param module_call: [ModuleCaller | None] 跨模块调用函数，经 ExtensionAPI 提供给扩展 (默认: None)
        :param available_modules: [Callable[[], Iterable[str]] | None] 返回当前已加载模块名的函数；
            None 表示不检查模块依赖 (默认: None)
        :param activate_timeout: [float] 解析清单、构造扩展与激活回调各自的超时（秒）
            (默认: EXTENSION_ACTIVATE_TIMEOUT_SECS)
        :param deactivate_timeout: [float] 停用回调的超时（秒） (默认: EXTENSION_DEACTIVATE_TIMEOUT_SECS)
        """
        self.hooks = HookDispatcher(logger=logger)
        self.catalog = ToolCatalog()
        self.policy = policy or PermissionPolicy()
        self._backend = backend or MemoryStorage()
        self._logger = logger
        self._clock = clock
        self._module_call = module_call
        self._available_modules = available_modules
        self._activate_timeout = activate_timeout
        self._deactivate_timeout = deactivate_timeout
        self._sources: dict[str, ExtensionSource] = {}
        self._entries: dict[str, ExtensionEntry] = {}
        self._seq = 0
        self._store = _ContributionStore()

    @property
    def entries(self) -> tuple[ExtensionEntry, ...]:
        """全部已登记的扩展

        :return: tuple[ExtensionEntry, ...] 按登记先后排列
        """
        return tuple(sorted(self._entries.values(), key=lambda entry: entry.order))

    def get(self, extension_id: str) -> ExtensionEntry:
        """按扩展 id 查询

        :param extension_id: [str] 扩展 id
        :return: ExtensionEntry 扩展条目
        :raises ExtensionNotFoundError: 扩展未登记时抛出
        """
        entry = self._entries.get(extension_id)
        if entry is None:
            raise ExtensionNotFoundError(f"extension not registered: {extension_id}", extension_id=extension_id)
        return entry

    def active_ids(self) -> tuple[str, ...]:
        """已激活扩展的 id

        :return: tuple[str, ...] 按激活先后排列
        """
        return tuple(entry.manifest.id for entry in self.entries if entry.state is ExtensionState.ACTIVE)

    def tools(self, *, available_only: bool = True) -> list[ToolRecord]:
        """列出工具目录中的工具

        :param available_only: [bool] 为 True 时只返回可用工具 (默认: True)
        :return: list[ToolRecord] 工具条目
        """
        return self.catalog.records(available_only=available_only)

    def collect(self, kind: str) -> tuple[tuple[str, Any], ...]:
        """汇集某类贡献

        :param kind: [str] 贡献类别：prompts、skills、knowledge、memories、personas、media、providers 或 panel，
            对应常量 COLLECT_*
        :return: tuple[tuple[str, Any], ...] 形如 ((扩展 id, 条目), ...)，按扩展激活先后排列
        """
        return self._store.all(kind)

    def status(self) -> list[dict[str, Any]]:
        """导出全部扩展的状态摘要

        :return: list[dict[str, Any]] 每个扩展一项，按登记先后排列；字段见 ExtensionEntry.status()，
            另含 tools：该扩展在工具目录中的工具数，含被扣留的
        """
        tools: dict[str, int] = {}
        for record in self.catalog.records(available_only=False):
            tools[record.owner] = tools.get(record.owner, 0) + 1
        return [{**entry.status(), "tools": tools.get(entry.manifest.id, 0)} for entry in self.entries]

    async def add(self, source: ExtensionSource, *, activate: bool = True) -> ExtensionEntry | None:
        """登记一个扩展来源

        :param source: [ExtensionSource] 扩展来源
        :param activate: [bool] 登记后是否立即尝试激活 (默认: True)
        :return: ExtensionEntry | None 扩展条目；模块未提供扩展或 id 冲突时为 None
        :raises ApiVersionError: 清单声明的 API 主版本不受支持时抛出
        :raises ManifestError: 远程来源返回的清单不合法时抛出
        """
        manifest = await self._resolve(source)
        if manifest is None:
            return None
        manifest.check_api_support()
        existing = self._entries.get(manifest.id)
        if existing is not None and self._source_key(existing) != source.key:
            self._log("warning", f"extension id conflict: {manifest.id} from {source.key} skipped")
            return None
        self._sources[source.key] = source
        if existing is None:
            self._seq += 1
            existing = ExtensionEntry(
                manifest=manifest,
                state=ExtensionState.REGISTERED,
                kind=source.kind,
                module=source.key if source.kind == KIND_MODULE else "",
                order=self._seq,
            )
            self._entries[manifest.id] = existing
        else:
            existing.manifest = manifest
        if activate and existing.state not in (ExtensionState.DISABLED, ExtensionState.ACTIVE):
            return await self.activate(manifest.id)
        return existing

    async def remove(self, extension_id: str) -> None:
        """停用并移除一个扩展

        :param extension_id: [str] 扩展 id
        :raises ExtensionNotFoundError: 扩展未登记时抛出
        """
        entry = self.get(extension_id)
        await self.deactivate(extension_id)
        self._entries.pop(extension_id, None)
        self._sources.pop(self._source_key(entry), None)
        self._log("info", f"extension removed: {extension_id}")

    async def activate(self, extension_id: str) -> ExtensionEntry:
        """激活一个扩展

        :param extension_id: [str] 扩展 id
        :return: ExtensionEntry 激活后的扩展条目
        :raises ExtensionNotFoundError: 扩展未登记时抛出
        :raises ExtensionStateError: 扩展已被运营方停用时抛出
        """
        entry = self.get(extension_id)
        if entry.state is ExtensionState.ACTIVE:
            return entry
        if entry.state is ExtensionState.DISABLED:
            raise ExtensionStateError(f"extension is disabled: {extension_id}", extension_id=extension_id)
        source = self._sources[self._source_key(entry)]
        manifest = entry.manifest
        missing = self._missing_modules(manifest, entry.module)
        if missing:
            entry.state = ExtensionState.WAITING_DEPENDENCIES
            entry.detail = ",".join(missing)
            self._log("debug", f"extension {extension_id} waits for modules: {entry.detail}")
            return entry
        entry.grant = self.policy.decide(extension_id, manifest.permissions)
        if self.policy.needs_approval(extension_id, entry.grant.declared, first_party=manifest.first_party):
            entry.state = ExtensionState.PENDING_APPROVAL
            entry.detail = ",".join(sorted(item.value for item in entry.grant.declared & SENSITIVE_PERMISSIONS))
            self._log("info", f"extension {extension_id} pending approval: {entry.detail}")
            return entry
        api = ExtensionAPI(
            manifest=manifest,
            grant=entry.grant,
            backend=self._backend,
            hooks=self.hooks,
            catalog=self.catalog,
            logger=self._logger,
            module_call=self._module_call,
            on_publish=self._record_publish,
        )
        try:
            instance = await asyncio.wait_for(source.factory(api), self._activate_timeout)
            entry.instance = instance
            entry.contributions = instance.contributions()
            self._publish(entry)
            await asyncio.wait_for(instance.on_activate(), self._activate_timeout)
        except asyncio.CancelledError:
            self._recycle(entry)
            raise
        except TimeoutError:
            self._recycle(entry)
            entry.failures += 1
            entry.state = ExtensionState.FAILED
            entry.error = f"activation timed out after {self._activate_timeout:g}s"
            entry.detail = ""
            self._log("warning", f"extension {extension_id} activation failed: {entry.error}")
            return entry
        except Exception as e:
            self._recycle(entry)
            entry.failures += 1
            entry.state = ExtensionState.FAILED
            entry.error = f"{type(e).__name__}: {e}"
            entry.detail = ""
            self._log("warning", f"extension {extension_id} activation failed: {entry.error}")
            return entry
        entry.state = ExtensionState.ACTIVE
        entry.error = ""
        entry.detail = ""
        entry.activated_at = self._clock()
        counted = ", ".join(f"{kind}={count}" for kind, count in entry.contributions.counts().items())
        self._log("info", f"extension {extension_id} activated ({counted or 'no contributions'})")
        return entry

    async def deactivate(self, extension_id: str) -> ExtensionEntry:
        """停用一个扩展：先调用停用回调，再回收其全部贡献。对未激活的扩展不做任何事。

        :param extension_id: [str] 扩展 id
        :return: ExtensionEntry 停用后的扩展条目，状态为 REGISTERED
        :raises ExtensionNotFoundError: 扩展未登记时抛出
        """
        entry = self.get(extension_id)
        if entry.state is ExtensionState.DISABLED:
            return entry
        instance = entry.instance
        if instance is not None:
            try:
                await asyncio.wait_for(instance.on_deactivate(), self._deactivate_timeout)
            except asyncio.CancelledError:
                self._recycle(entry)
                raise
            except Exception as e:
                self._log("warning", f"extension {extension_id} on_deactivate failed: {type(e).__name__}: {e}")
        self._recycle(entry)
        if entry.state is ExtensionState.ACTIVE:
            self._log("info", f"extension deactivated: {extension_id}")
        entry.state = ExtensionState.REGISTERED
        entry.detail = ""
        return entry

    async def activate_pending(self) -> dict[str, ExtensionState]:
        """依次尝试激活全部未激活的扩展，第一方扩展在前

        :return: dict[str, ExtensionState] 各扩展的最终状态，键为扩展 id
        """
        result: dict[str, ExtensionState] = {}
        for entry in self._ordered_not_active():
            result[entry.manifest.id] = (await self.activate(entry.manifest.id)).state
        return result

    async def sync_modules(self, module_names: Iterable[str], *, changed: Iterable[str] = ()) -> dict[str, str]:
        """模块目录变化后同步扩展

        :param module_names: [Iterable[str]] 当前存在的模块名
        :param changed: [Iterable[str]] 本次加载、重载或更新了贡献的模块名 (默认: ())
        :return: dict[str, str] 状态发生变化的扩展 id 到新状态名的映射
        """
        present = set(module_names)
        changed_set = set(changed)
        changes: dict[str, str] = {}
        for entry in list(self.entries):
            if entry.kind != KIND_MODULE or not entry.module:
                continue
            extension_id = entry.manifest.id
            if entry.module not in present:
                await self.remove(extension_id)
                changes[extension_id] = SYNC_REMOVED
            elif entry.module in changed_set:
                was_disabled = entry.state is ExtensionState.DISABLED
                source = self._sources[entry.module]
                await self.remove(extension_id)
                try:
                    fresh = await self.add(source, activate=not was_disabled)
                except (ApiVersionError, ManifestError) as e:
                    changes[extension_id] = SYNC_INVALID
                    self._log("warning", f"extension from {entry.module} rejected: {e}")
                    continue
                if fresh is None:
                    changes[extension_id] = SYNC_REMOVED
                    continue
                if was_disabled:
                    fresh = await self.disable(fresh.manifest.id)
                changes[fresh.manifest.id] = fresh.state.value
        for entry in self._ordered_not_active():
            if entry.state is ExtensionState.WAITING_DEPENDENCIES:
                changes[entry.manifest.id] = (await self.activate(entry.manifest.id)).state.value
        return changes

    def approve(self, extension_id: str) -> ExtensionEntry:
        """批准一个等待审批的扩展

        :param extension_id: [str] 扩展 id
        :return: ExtensionEntry 扩展条目
        :raises ExtensionStateError: 扩展不在等待审批状态时抛出
        """
        entry = self.get(extension_id)
        if entry.state is not ExtensionState.PENDING_APPROVAL:
            raise ExtensionStateError(f"extension is not pending approval: {extension_id}", extension_id=extension_id)
        self.policy.approve(extension_id)
        entry.state = ExtensionState.REGISTERED
        entry.detail = ""
        return entry

    async def disable(self, extension_id: str) -> ExtensionEntry:
        """停用一个扩展：回收其全部贡献，此后不再被激活，直到调用 enable

        :param extension_id: [str] 扩展 id
        :return: ExtensionEntry 扩展条目，状态为 DISABLED
        :raises ExtensionNotFoundError: 扩展未登记时抛出
        """
        entry = self.get(extension_id)
        if entry.state is not ExtensionState.DISABLED:
            await self.deactivate(extension_id)
        entry.state = ExtensionState.DISABLED
        entry.detail = ""
        return entry

    def enable(self, extension_id: str) -> ExtensionEntry:
        """解除停用，扩展回到可激活状态

        :param extension_id: [str] 扩展 id
        :return: ExtensionEntry 扩展条目，状态为 REGISTERED
        """
        entry = self.get(extension_id)
        if entry.state is ExtensionState.DISABLED:
            entry.state = ExtensionState.REGISTERED
        return entry

    async def apply_policy(self, policy: PermissionPolicy) -> dict[str, str]:
        """替换权限策略并按新策略重新评估扩展

        :param policy: [PermissionPolicy] 新的权限策略
        :return: dict[str, str] 状态发生变化的扩展 id 到新状态名
        """
        self.policy = policy
        changes: dict[str, str] = {}
        for entry in list(self.entries):
            state = entry.state
            if state not in (ExtensionState.ACTIVE, ExtensionState.PENDING_APPROVAL):
                continue
            extension_id = entry.manifest.id
            if state is ExtensionState.ACTIVE:
                await self.deactivate(extension_id)
            fresh = await self.activate(extension_id)
            if fresh.state is not state:
                changes[extension_id] = fresh.state.value
        return changes

    async def shutdown(self) -> None:
        """停用全部扩展并回收贡献，清空登记"""
        for entry in list(self.entries):
            if entry.state is not ExtensionState.DISABLED:
                await self.deactivate(entry.manifest.id)
        self._entries.clear()
        self._sources.clear()
        self._seq = 0

    async def _resolve(self, source: ExtensionSource) -> ExtensionManifest | None:
        if source.resolver is None:
            return source.manifest
        try:
            manifest = await asyncio.wait_for(source.resolver(), self._activate_timeout)
        except TimeoutError:
            self._log(
                "warning",
                f"extension source {source.key} did not answer within {self._activate_timeout:g}s",
            )
            return None
        if manifest is not None and not isinstance(manifest, ExtensionManifest):
            raise ManifestError(f"extension source {source.key} returned an invalid manifest")
        return manifest

    def _missing_modules(self, manifest: ExtensionManifest, carrier: str) -> list[str]:
        if self._available_modules is None:
            return []
        present = set(self._available_modules())
        missing = [name for name in manifest.requires_modules if name not in present]
        if carrier and carrier not in present:
            missing.insert(0, carrier)
        return missing

    def _ordered_not_active(self) -> list[ExtensionEntry]:
        return sorted(
            (
                entry
                for entry in self._entries.values()
                if entry.state not in (ExtensionState.ACTIVE, ExtensionState.DISABLED)
            ),
            key=lambda entry: (entry.kind != KIND_BUILTIN, entry.order),
        )

    @staticmethod
    def _source_key(entry: ExtensionEntry) -> str:
        return entry.module or entry.manifest.id

    def _publish(self, entry: ExtensionEntry) -> None:
        owner = entry.manifest.id
        contributions = entry.contributions
        grant = entry.grant
        dropped: dict[str, int] = {}
        if contributions.tools:
            if grant.is_granted(Permission.TOOLS_REGISTER):
                result = self.catalog.publish(owner, contributions.tools, granted=grant.granted)
                entry.withheld_tools = dict(result.withheld)
            else:
                entry.withheld_tools = {
                    tool.name: f"{WITHHELD_PERMISSION}:tools.register" for tool in contributions.tools
                }
        gated: tuple[tuple[str, Permission, tuple[Any, ...]], ...] = (
            (COLLECT_HOOKS, Permission.HOOKS_REGISTER, contributions.hooks),
            (COLLECT_PROVIDERS, Permission.PROVIDERS_REGISTER, contributions.providers),
            (COLLECT_PROMPTS, Permission.CONTEXT_INJECT, contributions.prompts),
            (COLLECT_SKILLS, Permission.CONTEXT_INJECT, contributions.skills),
            (COLLECT_KNOWLEDGE, Permission.CONTEXT_INJECT, contributions.knowledge),
            (COLLECT_MEMORIES, Permission.CONTEXT_INJECT, contributions.memories),
            (COLLECT_PERSONAS, Permission.CONTEXT_INJECT, contributions.personas),
            (COLLECT_MEDIA, Permission.MESSAGE_SEND, contributions.media),
        )
        for kind, permission, items in gated:
            if not items:
                continue
            if not grant.is_granted(permission):
                dropped[kind] = len(items)
            elif kind != COLLECT_HOOKS:
                self._store.put(kind, owner, items)
        if grant.is_granted(Permission.HOOKS_REGISTER):
            for hook_spec in contributions.hooks:
                self.hooks.register(hook_spec, owner=owner)
        if contributions.panel is not None:
            if grant.is_granted(Permission.UI):
                self._store.put(COLLECT_PANEL, owner, (contributions.panel,))
            else:
                dropped[COLLECT_PANEL] = 1
        entry.dropped = dropped
        if contributions.rejected:
            self._log("warning", f"extension {owner} has {len(contributions.rejected)} rejected contributions")
        if entry.withheld_tools:
            self._log("debug", f"extension {owner} withheld tools: {entry.withheld_tools}")
        if dropped:
            self._log("debug", f"extension {owner} contributions dropped for missing permissions: {dropped}")

    def _record_publish(self, owner: str, result: PublishResult) -> None:
        entry = self._entries.get(owner)
        if entry is not None:
            entry.withheld_tools.update(result.withheld)

    def _recycle(self, entry: ExtensionEntry) -> None:
        owner = entry.manifest.id
        self.hooks.unregister_by_owner(owner)
        self.catalog.unpublish(owner)
        self._store.remove(owner)
        entry.withheld_tools = {}
        entry.dropped = {}
        entry.contributions = Contributions()
        entry.instance = None

    def _log(self, level: str, message: str) -> None:
        if self._logger is not None:
            getattr(self._logger, level)(message)
