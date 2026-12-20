"""模块配置
全部配置字段按领域拆在同包各模块中，此处聚合为 QvQConfig，并提供设置分组表、字段查找、取值归并与注解归类。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from dataclasses import fields as dc_fields
from typing import Any, ClassVar, Final

from ...shared import texts
from .humanize import HumanizeConfig

__all__ = ["GROUP_META", "QvQConfig", "annotation_kind"]

_GROUP_ORDER_UNLISTED: Final[int] = 99

GROUP_META: dict[str, dict[str, Any]] = {
    "model": {"order": 1},
    "trigger": {"order": 2},
    "chat": {"order": 3},
    "tools": {"order": 4},
    "mcp": {"order": 5},
    "eco": {"order": 6},
    "memory": {"order": 7},
    "kb": {"order": 8},
    "skills": {"order": 9},
    "task": {"order": 10},
    "usage": {"order": 11},
    "security": {"order": 12},
    "participation": {"order": 13},
    "access": {"order": 14},
    "humanize": {"order": 15},
}

UNLISTED_GROUP_ORDER: int = 99


def annotation_kind(annotation: Any) -> str:
    """把配置字段的类型注解归为 bool、int、float、str、list、dict、other 七类

    :param annotation: [Any] 字段的类型注解
    :return: str 注解类别
    """
    text = str(annotation).strip().lower()
    if text.startswith("list") or text.startswith("tuple"):
        return "list"
    if "bool" in text:
        return "bool"
    if "float" in text:
        return "float"
    if "int" in text:
        return "int"
    if "str" in text:
        return "str"
    if "dict" in text:
        return "dict"
    return "other"


@dataclass
class QvQConfig(HumanizeConfig):
    """ErisPulse-QvQChat 的全部配置字段

    字段沿继承链来自 runtime/config 包的各领域模块；配置键路径为 QvQChat.<字段名>，
    界面说明的翻译键同名，声明见各领域模块的 *I18n 类。

    :ivar _FIELD_MAP: [ClassVar[dict[str, Any]]] 字段名到 dataclass 字段的查找表，首次访问时建立
    """

    _FIELD_MAP: ClassVar[dict[str, Any]]

    @classmethod
    def field_map(cls) -> dict[str, Any]:
        """返回字段名到 dataclass 字段的查找表

        :return: dict[str, Any] 字段名到字段的映射，按类缓存
        """
        cached = cls.__dict__.get("_FIELD_MAP")
        if cached is None:
            cached = {f.name: f for f in dc_fields(cls)}
            cls._FIELD_MAP = cached
        return cached

    @classmethod
    def type_of(cls, key: str) -> str:
        """返回配置键对应的注解类别

        :param key: [str] 配置键名
        :return: str 注解类别，见 annotation_kind；键不存在时为 "other"
        """
        f = cls.field_map().get(key)
        return annotation_kind(f.type) if f is not None else "other"

    @classmethod
    def groups(cls) -> list[dict[str, Any]]:
        """返回设置页的分组表；字段声明了 GROUP_META 之外的分组时按 _GROUP_ORDER_UNLISTED 追加

        :return: list[dict[str, Any]] 每项含 id 与 order，按 order、id 升序
        """
        known: dict[str, Any] = {g: meta.get("order", _GROUP_ORDER_UNLISTED) for g, meta in GROUP_META.items()}
        for f in dc_fields(cls):
            g = str(((f.metadata or {}).get("ui") or {}).get("group") or "other")
            known.setdefault(g, _GROUP_ORDER_UNLISTED)
        return [{"id": g, "order": o} for g, o in sorted(known.items(), key=lambda kv: (kv[1], kv[0]))]

    @classmethod
    def coerce(cls, key: str, value: Any) -> tuple[bool, Any, str | None]:
        """按字段注解归并并校验一个配置值

        :param key: [str] 配置键名
        :param value: [Any] 待归并的值
        :return: tuple[bool, Any, str | None] 是否接受、归并后的值、不接受时的错误文本（接受时为 None）
        """
        f = cls.field_map().get(key)
        if f is None:
            return False, None, texts.t("config_err_unknown_key", name=key)
        ui = (f.metadata or {}).get("ui") or {}
        kind = annotation_kind(f.type)

        if kind == "bool":
            if isinstance(value, bool):
                return True, value, None
            return False, None, texts.t("config_err_bool", name=key)

        if kind in ("int", "float"):
            if isinstance(value, bool) or value is None:
                return False, None, texts.t("config_err_number", name=key)
            if isinstance(value, str):
                text = value.strip()
                if not text:
                    return False, None, texts.t("config_err_number", name=key)
                try:
                    value = float(text)
                except ValueError:
                    return False, None, texts.t("config_err_number", name=key)
            if not isinstance(value, (int, float)):
                return False, None, texts.t("config_err_number", name=key)
            if kind == "int":
                if isinstance(value, float) and not value.is_integer():
                    return False, None, texts.t("config_err_int", name=key)
                coerced = int(value)
            else:
                coerced = float(value)
            lo, hi = ui.get("min"), ui.get("max")
            if (lo is not None and coerced < lo) or (hi is not None and coerced > hi):
                return False, None, texts.t("config_err_range", name=key, min=lo, max=hi)
            return True, coerced, None

        if kind == "list":
            if value is None:
                return True, [], None
            if isinstance(value, str):
                raw_items = value.split("\n")
            elif isinstance(value, (list, tuple)):
                raw_items = list(value)
            else:
                return False, None, texts.t("config_err_list", name=key)
            coerced_list = []
            for item in raw_items:
                text = str(item).strip()
                if text:
                    coerced_list.append(text)
            return True, coerced_list, None

        if kind == "dict":
            if isinstance(value, dict):
                return True, value, None
            if value is None or (isinstance(value, str) and not value.strip()):
                return True, {}, None
            if isinstance(value, str):
                try:
                    parsed = json.loads(value)
                except ValueError:
                    return False, None, texts.t("config_err_dict", name=key)
                if isinstance(parsed, dict):
                    return True, parsed, None
            return False, None, texts.t("config_err_dict", name=key)

        if value is None:
            value = ""
        if not isinstance(value, str):
            value = str(value)
        value = value.strip()
        options = ui.get("options")
        if options and value not in options:
            return False, None, texts.t("config_err_option", name=key, options=", ".join(str(o) for o in options))
        return True, value, None
