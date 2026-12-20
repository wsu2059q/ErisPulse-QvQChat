"""声明式贡献共用的取值与校验。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .errors import ContributionError
from .permissions import Permission

__all__ = ["Parser"]


class Parser:
    """{!--< internal-use >!--}"""

    @staticmethod
    def reject_unknown(data: Mapping[str, Any], label: str, allowed: str) -> None:
        known = set(allowed.split())
        unknown = sorted(str(key) for key in data if key not in known)
        if unknown:
            raise ContributionError(f"{label} has unknown fields: {', '.join(unknown)}")

    @staticmethod
    def text(value: Any, label: str, *, allow_empty: bool = False) -> str:
        if value is None:
            if allow_empty:
                return ""
            raise ContributionError(f"{label} must be a non-empty string")
        if not isinstance(value, str):
            raise ContributionError(f"{label} must be a string, got {type(value).__name__}")
        stripped = value.strip()
        if not stripped and not allow_empty:
            raise ContributionError(f"{label} must be a non-empty string")
        return stripped

    @staticmethod
    def permissions(value: Any, label: str) -> frozenset[Permission]:
        if value is None:
            return frozenset()
        try:
            return Permission.parse_all(value)
        except Exception as e:
            raise ContributionError(f"{label}: {e}") from None

    @staticmethod
    def integer(value: Any, label: str, default: int) -> int:
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, int):
            raise ContributionError(f"{label} must be an integer")
        return value

    @staticmethod
    def number(value: Any, label: str, default: float) -> float:
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ContributionError(f"{label} must be a number")
        return float(value)

    @staticmethod
    def positive_number(value: Any, label: str) -> float | None:
        """解析正数字段

        :param value: [Any] 字段原始值，None 表示未提供
        :param label: [str] 报错信息中的字段标签
        :return: float | None 解析结果；未提供时为 None
        :raises ContributionError: value 不是数值或不大于 0 时抛出
        """
        if value is None:
            return None
        try:
            number = Parser.number(value, label, 0.0)
        except ContributionError:
            raise ContributionError(f"{label} must be a positive number") from None
        if number <= 0:
            raise ContributionError(f"{label} must be a positive number")
        return number

    @staticmethod
    def strings(value: Any, label: str) -> tuple[str, ...]:
        if value is None:
            return ()
        if isinstance(value, (str, bytes)) or not isinstance(value, (list, tuple)):
            raise ContributionError(f"{label} must be a list of strings")
        return tuple(str(item).strip() for item in value if str(item).strip())
