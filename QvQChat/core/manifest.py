"""扩展清单的数据结构与校验。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields
from typing import Any

from .constants import (
    EXTENSION_ID_MAX_LENGTH,
    EXTENSION_ID_PATTERN,
    EXTENSION_NAME_MAX_LENGTH,
    EXTENSION_VERSION_PATTERN,
    FIRST_PARTY_PREFIX,
    HARNESS_API_MAJOR,
)
from .errors import ApiVersionError, ManifestError
from .permissions import Permission

__all__ = ["ExtensionManifest"]


@dataclass(frozen=True)
class ExtensionManifest:
    """扩展清单

    :attribute id: [str] 扩展 id，全局唯一；第一方扩展以 "qvq." 开头
    :attribute name: [str] 展示名
    :attribute version: [str] 扩展版本号
    :attribute api_version: [int] 扩展目标的 API 主版本
    :attribute description: [str] 功能描述
    :attribute author: [str] 作者
    :attribute homepage: [str] 主页地址
    :attribute permissions: [frozenset[Permission]] 声明的权限
    :attribute requires_modules: [tuple[str, ...]] 依赖的 ErisPulse 模块名
    :attribute first_party: [bool] 是否为第一方扩展
    """

    id: str
    name: str
    version: str
    api_version: int = HARNESS_API_MAJOR
    description: str = ""
    author: str = ""
    homepage: str = ""
    permissions: frozenset[Permission] = frozenset()
    requires_modules: tuple[str, ...] = ()
    first_party: bool = False

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, first_party: bool = False) -> ExtensionManifest:
        """从字典构造清单并校验

        :param data: [Mapping[str, Any]] 清单字段，键名与本类属性名一致
        :param first_party: [bool] 是否按第一方来源构造；非第一方来源不得声明第一方 id 前缀 (默认: False)
        :return: ExtensionManifest 校验通过的清单
        :raises ManifestError: data 不是映射、含未知字段、必填字段缺失或取值不合法时抛出
        """
        if not isinstance(data, Mapping):
            raise ManifestError(f"manifest must be a mapping, got {type(data).__name__}")
        known = {item.name for item in fields(cls)}
        unknown = sorted(str(key) for key in data if key not in known)
        if unknown:
            raise ManifestError(f"unknown manifest fields: {', '.join(unknown)}")
        extension_id = cls._identifier(data.get("id"))
        if not first_party and extension_id.startswith(FIRST_PARTY_PREFIX):
            raise ManifestError(f"extension id prefix {FIRST_PARTY_PREFIX!r} is reserved: {extension_id}")
        name = cls._text(data.get("name"), "name")
        if len(name) > EXTENSION_NAME_MAX_LENGTH:
            raise ManifestError(f"manifest name exceeds {EXTENSION_NAME_MAX_LENGTH} characters")
        version = data.get("version")
        if not isinstance(version, str) or not EXTENSION_VERSION_PATTERN.match(version.strip()):
            raise ManifestError(f"invalid manifest version: {version!r}")
        texts = {}
        for key in ("description", "author", "homepage"):
            value = data.get(key, "")
            if not isinstance(value, str):
                raise ManifestError(f"manifest {key} must be a string, got {type(value).__name__}")
            texts[key] = value.strip()
        requires = data.get("requires_modules") or ()
        if isinstance(requires, (str, bytes)) or not isinstance(requires, (list, tuple)):
            raise ManifestError("manifest requires_modules must be a list")
        return cls(
            id=extension_id,
            name=name,
            version=version.strip(),
            api_version=cls._api_version(data.get("api_version", HARNESS_API_MAJOR)),
            permissions=Permission.parse_all(data.get("permissions")),
            requires_modules=tuple(str(item).strip() for item in requires if str(item).strip()),
            first_party=bool(first_party),
            **texts,
        )

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 键名与本类属性名一致，可直接序列化为 JSON
        """
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "api_version": self.api_version,
            "description": self.description,
            "author": self.author,
            "homepage": self.homepage,
            "permissions": sorted(item.value for item in self.permissions),
            "requires_modules": list(self.requires_modules),
            "first_party": self.first_party,
        }

    def check_api_support(self) -> None:
        """校验清单声明的 API 主版本是否受内核支持

        :raises ApiVersionError: 声明的主版本与内核实现的主版本不一致时抛出
        """
        if self.api_version != HARNESS_API_MAJOR:
            raise ApiVersionError(
                f"extension {self.id} targets harness API {self.api_version}, "
                f"this build implements {HARNESS_API_MAJOR}",
                extension_id=self.id,
            )

    @staticmethod
    def _identifier(value: Any) -> str:
        if not isinstance(value, str):
            raise ManifestError(f"manifest id must be a string, got {type(value).__name__}")
        text = value.strip()
        if not text or len(text) > EXTENSION_ID_MAX_LENGTH:
            raise ManifestError(f"manifest id length must be 1 to {EXTENSION_ID_MAX_LENGTH}")
        if not EXTENSION_ID_PATTERN.match(text):
            raise ManifestError(f"invalid manifest id: {text!r}")
        return text

    @staticmethod
    def _text(value: Any, field_name: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ManifestError(f"manifest {field_name} must be a non-empty string")
        return value.strip()

    @staticmethod
    def _api_version(value: Any) -> int:
        if isinstance(value, bool):
            raise ManifestError(f"invalid api_version: {value!r}")
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            head = value.strip().split(".", 1)[0]
            if head.isdigit():
                return int(head)
        raise ManifestError(f"invalid api_version: {value!r}")
