"""扩展贡献项的类型定义与声明式解析。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field, fields
from enum import Enum
from typing import Any, Final

from ._parsing import Parser
from .constants import TOOL_NAME_PATTERN
from .errors import ContributionError
from .hooks import HookSpec
from .permissions import Permission

__all__ = [
    "ACCESS_ADMIN",
    "ACCESS_SAFE",
    "FS_SCOPE_HOST",
    "FS_SCOPE_NONE",
    "FS_SCOPE_WORKSPACE",
    "RISK_DANGER",
    "RISK_SAFE",
    "Contributions",
    "KnowledgeEntry",
    "MediaProvider",
    "MemoryEntry",
    "PanelContribution",
    "PersonaEntry",
    "PromptPart",
    "ProviderSpec",
    "SandboxRequirement",
    "SkillEntry",
    "ToolHandler",
    "ToolSpec",
]

ToolHandler = Callable[..., Awaitable[Any]]

ACCESS_SAFE: Final[str] = "safe"
ACCESS_ADMIN: Final[str] = "admin"

RISK_SAFE: Final[str] = "safe"
RISK_DANGER: Final[str] = "danger"

FS_SCOPE_NONE: Final[str] = "none"
FS_SCOPE_WORKSPACE: Final[str] = "workspace"
FS_SCOPE_HOST: Final[str] = "host"

MEDIA_MODE_SEND: Final[str] = "send"
MEDIA_MODE_PRODUCE: Final[str] = "produce"

PROMPT_KIND_ECO: Final[str] = "eco_prompt"
MEDIA_PATH_KEYS: Final[tuple[str, ...]] = ("file", "audio_path", "path")
TOOL_ORIGIN_EXT: Final[str] = "ext"


@dataclass(frozen=True)
class SandboxRequirement:
    """工具的沙箱需求

    :attribute exec: [bool] 是否需要可执行进程的环境
    :attribute network: [bool] 是否需要网络访问
    :attribute fs_scope: [str] 文件系统访问范围，取值 FS_SCOPE_*
    """

    exec: bool = False
    network: bool = False
    fs_scope: str = FS_SCOPE_NONE

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 键名与本类属性名一致，可直接序列化为 JSON
        """
        return {"exec": self.exec, "network": self.network, "fs_scope": self.fs_scope}


@dataclass(frozen=True)
class ToolSpec:
    """工具贡献

    :attribute name: [str] 工具名，字母、数字、下划线与连字符组成，长度 1 到 64
    :attribute description: [str] 提供给模型的工具说明
    :attribute parameters: [Mapping[str, Any]] 参数的 JSON Schema 对象
    :attribute handler: [ToolHandler | None] 进程内处理器，调用形态为 handler(ctx, **arguments)
    :attribute module: [str] 远程工具所属的模块名，进程内工具为空串
    :attribute service: [str] 远程工具对应的模块服务名，进程内工具为空串
    :attribute access: [str] 访问级别，"safe" 或 "admin"
    :attribute risk: [str] 风险级别，RISK_SAFE 表示无副作用，RISK_DANGER 表示有副作用的危险操作
    :attribute sandbox: [SandboxRequirement | None] 沙箱需求，None 表示不需要沙箱
    :attribute untrusted: [bool] 工具输出是否来自不可信来源（如网页、下载内容）
    :attribute permissions: [frozenset[Permission]] 调用该工具所需的权限，全部授予时工具才可用
    :attribute dedupe_success: [bool] 同一回合内以相同参数成功调用后，后续相同调用是否短路
    :attribute timeout: [float | None] 单次调用超时（秒），None 表示使用调用方的默认超时
    :attribute origin: [str] 来源分类，用于统计与展示
    :attribute meta: [Mapping[str, Any]] 附加信息，原样透传给调用方
    """

    name: str
    description: str
    parameters: Mapping[str, Any]
    handler: ToolHandler | None = None
    module: str = ""
    service: str = ""
    access: str = ACCESS_ADMIN
    risk: str = RISK_SAFE
    sandbox: SandboxRequirement | None = None
    untrusted: bool = False
    permissions: frozenset[Permission] = frozenset()
    dedupe_success: bool = False
    timeout: float | None = None
    origin: str = TOOL_ORIGIN_EXT
    meta: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, module: str = "") -> ToolSpec:
        """从字典构造工具贡献并校验

        :param data: [Mapping[str, Any]] 工具字段，键名与本类属性名一致，不含 handler；
            其中的 module 仅在 module 参数为空时生效
        :param module: [str] 远程工具所属的模块名 (默认: "")
        :return: ToolSpec 校验通过的工具贡献
        :raises ContributionError: 字段缺失、含未知字段或取值不合法时抛出
        """
        if not isinstance(data, Mapping):
            raise ContributionError(f"tool must be a mapping, got {type(data).__name__}")
        Parser.reject_unknown(
            data,
            "tool",
            "name description parameters module service access risk sandbox untrusted permissions "
            "dedupe_success timeout origin meta",
        )
        module = module or Parser.text(data.get("module"), "tool module", allow_empty=True)
        name = Parser.text(data.get("name"), "tool name")
        if not TOOL_NAME_PATTERN.match(name):
            raise ContributionError(f"invalid tool name: {name!r}")
        parameters = data.get("parameters")
        if not isinstance(parameters, Mapping):
            raise ContributionError(f"tool {name}: parameters must be a JSON Schema object")
        service = Parser.text(data.get("service"), "tool service", allow_empty=not module)
        if service and not module:
            raise ContributionError(f"tool {name}: service requires module")
        access = Parser.text(data.get("access", ACCESS_ADMIN), "tool access", allow_empty=False).lower()
        if access not in (ACCESS_SAFE, ACCESS_ADMIN):
            raise ContributionError(f"tool {name}: access must be {ACCESS_SAFE!r} or {ACCESS_ADMIN!r}")
        risk = Parser.text(data.get("risk", RISK_SAFE), "tool risk", allow_empty=False).lower()
        if risk not in (RISK_SAFE, RISK_DANGER):
            raise ContributionError(f"tool {name}: risk must be {RISK_SAFE!r} or {RISK_DANGER!r}")
        sandbox = cls._sandbox(name, data.get("sandbox"))
        meta = data.get("meta") or {}
        if not isinstance(meta, Mapping):
            raise ContributionError(f"tool {name}: meta must be a mapping")
        origin = Parser.text(data.get("origin", TOOL_ORIGIN_EXT), "tool origin")
        return cls(
            name=name,
            description=Parser.text(data.get("description", ""), "tool description", allow_empty=True),
            parameters=dict(parameters),
            module=module,
            service=service,
            access=access,
            risk=risk,
            sandbox=sandbox,
            untrusted=bool(data.get("untrusted", False)),
            permissions=Parser.permissions(data.get("permissions"), f"tool {name}"),
            dedupe_success=bool(data.get("dedupe_success", False)),
            timeout=Parser.positive_number(data.get("timeout"), f"tool {name}: timeout"),
            origin=origin or TOOL_ORIGIN_EXT,
            meta=dict(meta),
        )

    @staticmethod
    def _sandbox(name: str, row: Any) -> SandboxRequirement | None:
        if row is None:
            return None
        if not isinstance(row, Mapping):
            raise ContributionError(f"tool {name}: sandbox must be a mapping")
        Parser.reject_unknown(row, "tool sandbox", "exec network fs_scope")
        fs_scope = Parser.text(row.get("fs_scope", FS_SCOPE_NONE), "tool sandbox fs_scope", allow_empty=False).lower()
        if fs_scope not in (FS_SCOPE_NONE, FS_SCOPE_WORKSPACE, FS_SCOPE_HOST):
            raise ContributionError(
                f"tool {name}: sandbox fs_scope must be {FS_SCOPE_NONE!r}, {FS_SCOPE_WORKSPACE!r} or {FS_SCOPE_HOST!r}"
            )
        return SandboxRequirement(
            exec=bool(row.get("exec", False)), network=bool(row.get("network", False)), fs_scope=fs_scope
        )

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 键名与本类属性名一致，不含 handler，sandbox 为 None 时不含该键，
            可直接序列化为 JSON
        """
        result: dict[str, Any] = {
            "name": self.name,
            "description": self.description,
            "parameters": dict(self.parameters),
            "module": self.module,
            "service": self.service,
            "access": self.access,
            "risk": self.risk,
            "permissions": sorted(item.value for item in self.permissions),
            "dedupe_success": self.dedupe_success,
            "timeout": self.timeout,
            "origin": self.origin,
            "meta": dict(self.meta),
            "untrusted": self.untrusted,
        }
        if self.sandbox is not None:
            result["sandbox"] = self.sandbox.to_dict()
        return result


@dataclass(frozen=True)
class PromptPart:
    """提示部件贡献，注入系统提示

    :attribute kind: [str] 部件类别标识
    :attribute text: [str] 部件正文
    :attribute priority: [int] 排序权重，数值大的靠前
    :attribute required: [bool] 低 token 模式下是否保留
    """

    kind: str
    text: str
    priority: int = 0
    required: bool = False


@dataclass(frozen=True)
class SkillEntry:
    """技能贡献

    :attribute name: [str] 技能名
    :attribute description: [str] 技能说明
    :attribute body: [str] 技能正文
    :attribute enabled: [bool] 是否启用
    """

    name: str
    description: str
    body: str
    enabled: bool = True


@dataclass(frozen=True)
class KnowledgeEntry:
    """知识库条目贡献

    :attribute title: [str] 标题
    :attribute content: [str] 正文
    :attribute source: [str] 来源标识
    :attribute triggers: [tuple[str, ...]] 触发词，命中最近消息时自动注入
    :attribute priority: [int] 排序权重
    :attribute cooldown_min: [float | None] 触发冷却（分钟），None 表示不冷却
    """

    title: str
    content: str
    source: str = ""
    triggers: tuple[str, ...] = ()
    priority: int = 0
    cooldown_min: float | None = None


@dataclass(frozen=True)
class MemoryEntry:
    """外部记忆条目贡献，召回时与内置记忆合并打分

    :attribute content: [str] 记忆内容
    :attribute category: [str] 类别
    :attribute importance: [int] 重要度，1 到 5
    :attribute ts: [float] 记录时间戳（秒），0 表示未提供
    """

    content: str
    category: str = "general"
    importance: int = 3
    ts: float = 0.0


@dataclass(frozen=True)
class PersonaEntry:
    """人格贡献

    :attribute id: [str] 人格在扩展内的标识，注册后的全局 id 为 "ext.<扩展 id>.<id>"
    :attribute data: [Mapping[str, Any]] 人格字段，至少含 name 与 system
    """

    id: str
    data: Mapping[str, Any]


@dataclass(frozen=True)
class PanelContribution:
    """控制台面板贡献，只读展示

    :attribute cards: [tuple[Mapping[str, Any], ...] 概览页卡片，每张含 title 与可选的 text、icon
    :attribute actions: [tuple[Mapping[str, Any], ...] 快捷动作，每个含 label、kind 与 target
    """

    cards: tuple[Mapping[str, Any], ...] = ()
    actions: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True)
class MediaProvider:
    """媒体供方贡献，负责回复内联媒体标记（如表情、语音）的实际投递

    :attribute kind: [str] 媒体种类，如 "sticker"、"voice"
    :attribute service: [str] 远程供方的模块服务名，进程内供方为空串
    :attribute arg: [str] 供方接收媒体内容的位置参数名
    :attribute mode: [str] 投递模式，"send" 或 "produce"
    :attribute path_keys: [tuple[str, ...]] produce 模式下供方返回值中存放文件路径的键，按序取第一个非空
    :attribute handler: [ToolHandler | None] 进程内供方，调用形态为 handler(payload, target)
    """

    kind: str
    service: str = ""
    arg: str = "text"
    mode: str = MEDIA_MODE_SEND
    path_keys: tuple[str, ...] = MEDIA_PATH_KEYS
    handler: ToolHandler | None = None


@dataclass(frozen=True)
class ProviderSpec:
    """能力提供方贡献。内核按能力标识汇集全部提供方，同一能力可有多个提供方并存

    :attribute capability: [str] 能力标识
    :attribute handler: [ToolHandler | None] 进程内提供方，入参由各能力自行约定
    :attribute module: [str] 远程提供方所属的模块名，进程内提供方为空串
    :attribute service: [str] 远程提供方对应的模块服务名，进程内提供方为空串
    :attribute description: [str] 提供方说明
    """

    capability: str
    handler: ToolHandler | None = None
    module: str = ""
    service: str = ""
    description: str = ""


@dataclass(frozen=True)
class Contributions:
    """一个扩展的全部贡献

    :attribute tools: [tuple[ToolSpec, ...]] 工具
    :attribute hooks: [tuple[HookSpec, ...]] 钩子
    :attribute prompts: [tuple[PromptPart, ...]] 提示部件
    :attribute skills: [tuple[SkillEntry, ...]] 技能
    :attribute knowledge: [tuple[KnowledgeEntry, ...]] 知识库条目
    :attribute memories: [tuple[MemoryEntry, ...]] 外部记忆条目
    :attribute personas: [tuple[PersonaEntry, ...]] 人格
    :attribute panel: [PanelContribution | None] 控制台面板
    :attribute media: [tuple[MediaProvider, ...]] 媒体供方
    :attribute providers: [tuple[ProviderSpec, ...]] 能力提供方
    :attribute rejected: [tuple[str, ...]] 解析时被丢弃的条目及其原因
    """

    tools: tuple[ToolSpec, ...] = ()
    hooks: tuple[HookSpec, ...] = ()
    prompts: tuple[PromptPart, ...] = ()
    skills: tuple[SkillEntry, ...] = ()
    knowledge: tuple[KnowledgeEntry, ...] = ()
    memories: tuple[MemoryEntry, ...] = ()
    personas: tuple[PersonaEntry, ...] = ()
    panel: PanelContribution | None = None
    media: tuple[MediaProvider, ...] = ()
    providers: tuple[ProviderSpec, ...] = ()
    rejected: tuple[str, ...] = ()

    @property
    def is_empty(self) -> bool:
        """是否不含任何贡献

        :return: bool 全部贡献集合为空且无面板时为 True
        """
        return (
            not any(
                (
                    self.tools,
                    self.hooks,
                    self.prompts,
                    self.skills,
                    self.knowledge,
                    self.memories,
                    self.personas,
                    self.media,
                    self.providers,
                )
            )
            and self.panel is None
        )

    def counts(self) -> dict[str, int]:
        """各类贡献的数量

        :return: dict[str, int] 形如 {"tools": 3, "hooks": 1, ...}，数量为 0 的类别不出现
        """
        result = {
            "tools": len(self.tools),
            "hooks": len(self.hooks),
            "prompts": len(self.prompts),
            "skills": len(self.skills),
            "knowledge": len(self.knowledge),
            "memories": len(self.memories),
            "personas": len(self.personas),
            "media": len(self.media),
            "providers": len(self.providers),
        }
        if self.panel is not None:
            result["panel"] = 1
        return {key: value for key, value in result.items() if value}

    def to_dict(self) -> dict[str, Any]:
        """导出全部贡献

        :return: dict[str, Any] 键为贡献类别（tools、hooks、prompts、skills、knowledge、memories、
            personas、media、providers、panel、rejected），为空的类别不出现；条目不含处理器字段，
            权限集合与枚举转为名称，可直接序列化为 JSON
        """
        result: dict[str, Any] = {}
        for kind in ("tools", "hooks", "prompts", "skills", "knowledge", "memories", "personas", "media", "providers"):
            items = getattr(self, kind)
            if items:
                result[kind] = [self._export(item) for item in items]
        if self.panel is not None:
            result["panel"] = self._export(self.panel)
        if self.rejected:
            result["rejected"] = list(self.rejected)
        return result

    @staticmethod
    def _export(item: Any) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for spec in fields(item):
            if spec.name == "handler":
                continue
            value = getattr(item, spec.name)
            if isinstance(value, frozenset):
                value = sorted(member.value if isinstance(member, Enum) else str(member) for member in value)
            elif isinstance(value, Mapping):
                value = dict(value)
            elif isinstance(value, SandboxRequirement):
                value = value.to_dict()
            elif isinstance(value, Enum):
                value = value.value
            result[spec.name] = value
        return result

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None, *, module: str = "") -> Contributions:
        """从字典解析全部贡献

        :param data: [Mapping[str, Any] | None] 贡献字典，顶层键为 tools、hooks、prompts、skills、
            knowledge、memory、personas、panel、media、providers
        :param module: [str] 远程扩展的模块名，用于补全工具与钩子的所属模块 (默认: "")
        :return: Contributions 解析结果
        :raises ContributionError: data 含未知顶层键，或某类贡献不是列表时抛出
        """
        if data is None:
            return cls()
        if not isinstance(data, Mapping):
            raise ContributionError(f"contributions must be a mapping, got {type(data).__name__}")
        parsers = cls._parsers(module)
        Parser.reject_unknown(data, "contributions", " ".join([*(key for key, _ in parsers.values()), "panel"]))
        for _attr, (key, _parse) in parsers.items():
            value = data.get(key)
            if value is not None and not isinstance(value, (list, tuple)):
                raise ContributionError(f"contributions.{key} must be a list")
        rejected: list[str] = []
        collected: dict[str, tuple[Any, ...]] = {}
        for attr, (key, parse) in parsers.items():
            items: list[Any] = []
            for index, row in enumerate(data.get(key) or ()):
                try:
                    parsed = parse(row)
                except ContributionError as e:
                    rejected.append(f"{key}[{index}]: {e}")
                    continue
                if parsed is not None:
                    items.append(parsed)
            collected[attr] = tuple(items)
        panel = None
        if data.get("panel") is not None:
            try:
                panel = cls._panel(data["panel"])
            except ContributionError as e:
                rejected.append(f"panel: {e}")
        return cls(panel=panel, rejected=tuple(rejected), **collected)

    @classmethod
    def _parsers(cls, module: str) -> dict[str, tuple[str, Callable[[Any], Any]]]:
        return {
            "tools": ("tools", lambda row: ToolSpec.from_dict(row, module=module)),
            "hooks": ("hooks", lambda row: HookSpec.from_dict(row, module=module)),
            "prompts": ("prompts", cls._prompt),
            "skills": ("skills", cls._skill),
            "knowledge": ("knowledge", lambda row: cls._knowledge(row, module)),
            "memories": ("memory", cls._memory),
            "personas": ("personas", cls._persona),
            "media": ("media", lambda row: cls._media(row, module)),
            "providers": ("providers", lambda row: cls._provider(row, module)),
        }

    @classmethod
    def merge(cls, *parts: Contributions) -> Contributions:
        """合并多份贡献

        :param parts: [Contributions] 待合并的贡献，按传入顺序拼接
        :return: Contributions 合并结果；多份含面板时取第一份
        """
        if not parts:
            return cls()
        panel = next((part.panel for part in parts if part.panel is not None), None)
        return cls(
            tools=tuple(item for part in parts for item in part.tools),
            hooks=tuple(item for part in parts for item in part.hooks),
            prompts=tuple(item for part in parts for item in part.prompts),
            skills=tuple(item for part in parts for item in part.skills),
            knowledge=tuple(item for part in parts for item in part.knowledge),
            memories=tuple(item for part in parts for item in part.memories),
            personas=tuple(item for part in parts for item in part.personas),
            panel=panel,
            media=tuple(item for part in parts for item in part.media),
            providers=tuple(item for part in parts for item in part.providers),
            rejected=tuple(item for part in parts for item in part.rejected),
        )

    @staticmethod
    def _prompt(row: Any) -> PromptPart | None:
        if isinstance(row, str):
            return PromptPart(kind=PROMPT_KIND_ECO, text=row.strip()) if row.strip() else None
        if not isinstance(row, Mapping):
            raise ContributionError("prompt must be a string or a mapping")
        text = Parser.text(row.get("text"), "prompt text")
        return PromptPart(
            kind=Parser.text(row.get("kind", PROMPT_KIND_ECO), "prompt kind"),
            text=text,
            priority=Parser.integer(row.get("priority"), "prompt priority", 0),
            required=bool(row.get("required", False)),
        )

    @staticmethod
    def _skill(row: Any) -> SkillEntry:
        if not isinstance(row, Mapping):
            raise ContributionError("skill must be a mapping")
        return SkillEntry(
            name=Parser.text(row.get("name"), "skill name"),
            description=Parser.text(row.get("description", ""), "skill description", allow_empty=True),
            body=Parser.text(row.get("body"), "skill body"),
            enabled=bool(row.get("enabled", True)),
        )

    @staticmethod
    def _knowledge(row: Any, module: str) -> KnowledgeEntry:
        if not isinstance(row, Mapping):
            raise ContributionError("knowledge entry must be a mapping")
        cooldown = row.get("cooldown_min")
        if cooldown is not None:
            cooldown = Parser.number(cooldown, "knowledge cooldown_min", 0.0)
            if cooldown < 0:
                raise ContributionError("knowledge cooldown_min must not be negative")
        return KnowledgeEntry(
            title=Parser.text(row.get("title"), "knowledge title"),
            content=Parser.text(row.get("content"), "knowledge content"),
            source=Parser.text(row.get("source", ""), "knowledge source", allow_empty=True) or module,
            triggers=Parser.strings(row.get("triggers"), "knowledge triggers"),
            priority=Parser.integer(row.get("priority"), "knowledge priority", 0),
            cooldown_min=cooldown,
        )

    @staticmethod
    def _memory(row: Any) -> MemoryEntry:
        if not isinstance(row, Mapping):
            raise ContributionError("memory entry must be a mapping")
        importance = Parser.integer(row.get("importance"), "memory importance", 3)
        return MemoryEntry(
            content=Parser.text(row.get("content"), "memory content"),
            category=Parser.text(row.get("category", "general"), "memory category"),
            importance=max(1, min(5, importance)),
            ts=Parser.number(row.get("ts"), "memory ts", 0.0),
        )

    @staticmethod
    def _persona(row: Any) -> PersonaEntry:
        if not isinstance(row, Mapping):
            raise ContributionError("persona must be a mapping")
        data = dict(row)
        persona_id = Parser.text(data.get("id"), "persona id")
        Parser.text(data.get("name"), "persona name")
        Parser.text(data.get("system", ""), "persona system", allow_empty=True)
        return PersonaEntry(id=persona_id, data=data)

    @staticmethod
    def _sequence(value: Any) -> tuple[Any, ...]:
        return tuple(value) if isinstance(value, (list, tuple)) else ()

    @staticmethod
    def _panel(row: Any) -> PanelContribution:
        if not isinstance(row, Mapping):
            raise ContributionError("panel must be a mapping")
        cards = tuple(
            item
            for item in Contributions._sequence(row.get("cards"))
            if isinstance(item, Mapping) and item.get("title")
        )
        actions = tuple(
            item
            for item in Contributions._sequence(row.get("actions"))
            if isinstance(item, Mapping) and item.get("label")
        )
        if not cards and not actions:
            raise ContributionError("panel needs at least one card or action")
        return PanelContribution(cards=cards, actions=actions)

    @staticmethod
    def _media(row: Any, module: str) -> MediaProvider:
        if not isinstance(row, Mapping):
            raise ContributionError("media provider must be a mapping")
        mode = Parser.text(row.get("mode", MEDIA_MODE_SEND), "media mode")
        if mode not in (MEDIA_MODE_SEND, MEDIA_MODE_PRODUCE):
            raise ContributionError(f"media mode must be {MEDIA_MODE_SEND!r} or {MEDIA_MODE_PRODUCE!r}")
        return MediaProvider(
            kind=Parser.text(row.get("kind"), "media kind").lower(),
            service=Parser.text(row.get("service"), "media service", allow_empty=not module),
            arg=Parser.text(row.get("arg", "text"), "media arg"),
            mode=mode,
            path_keys=Parser.strings(row.get("path_keys"), "media path_keys") or MEDIA_PATH_KEYS,
        )

    @staticmethod
    def _provider(row: Any, module: str) -> ProviderSpec:
        if not isinstance(row, Mapping):
            raise ContributionError("provider must be a mapping")
        return ProviderSpec(
            capability=Parser.text(row.get("capability"), "provider capability"),
            module=module,
            service=Parser.text(row.get("service"), "provider service", allow_empty=not module),
            description=Parser.text(row.get("description", ""), "provider description", allow_empty=True),
        )
