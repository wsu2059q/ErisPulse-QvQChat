"""控制台 API 公共脚手架
控制台接口共用的请求体读取、字段取值与携带 HTTP 状态的业务异常。
"""

from __future__ import annotations

import functools
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, ParamSpec, TypeVar

from ..core.errors import QvQChatError

__all__ = ["ApiError", "api_handler", "bget", "nget", "read_json", "sget"]

_P = ParamSpec("_P")
_R = TypeVar("_R")


class ApiError(QvQChatError):
    """携带 HTTP 状态的控制台业务错误；经 api_handler 包装的接口把它转为 ({"error": 信息}, 状态码)

    :attribute status: [int] 返回给客户端的 HTTP 状态码
    """

    def __init__(self, message: str, status: int = 400) -> None:
        """初始化业务错误

        :param message: [str] 返回给客户端的错误信息
        :param status: [int] HTTP 状态码 (默认: 400)
        """
        super().__init__(message)
        self.status = int(status)


async def read_json(request: Any) -> dict[str, Any]:
    """读取请求的 JSON 体；读取失败或不是对象时返回空字典

    :param request: [Any] 控制台请求对象，需提供 json() 协程方法
    :return: dict[str, Any] 请求体
    """
    try:
        body = await request.json()
    except Exception:
        return {}
    return body if isinstance(body, dict) else {}


def sget(body: Mapping[str, Any] | None, key: str, default: str = "") -> str:
    """读取字符串字段；缺失或为 None 时返回默认值，其余值转为字符串

    :param body: [Mapping[str, Any] | None] 请求体
    :param key: [str] 字段名
    :param default: [str] 默认值 (默认: "")
    :return: str 字段值
    """
    value = (body or {}).get(key, default)
    return default if value is None else str(value)


def bget(body: Mapping[str, Any] | None, key: str, default: bool = False) -> bool:
    """读取布尔字段；缺失时返回默认值，其余值按真值转换

    :param body: [Mapping[str, Any] | None] 请求体
    :param key: [str] 字段名
    :param default: [bool] 默认值 (默认: False)
    :return: bool 字段值
    """
    return bool((body or {}).get(key, default))


def nget(body: Mapping[str, Any] | None, key: str, default: float = 0) -> float:
    """读取数值字段；缺失或无法转为数值时返回默认值

    :param body: [Mapping[str, Any] | None] 请求体
    :param key: [str] 字段名
    :param default: [float] 默认值 (默认: 0)
    :return: float 字段值
    """
    try:
        value = (body or {}).get(key, default)
        return default if value is None else float(value)
    except (TypeError, ValueError):
        return default


def api_handler(fn: Callable[_P, Awaitable[_R]]) -> Callable[_P, Awaitable[_R | tuple[dict[str, str], int]]]:
    """把接口函数包成统一的错误出口：ApiError 转为 ({"error": 信息}, 状态码)，其余异常照常向上抛

    :param fn: [Callable] 控制台接口函数，协程
    :return: [Callable] 包装后的接口函数
    """

    @functools.wraps(fn)
    async def inner(*args: _P.args, **kwargs: _P.kwargs) -> _R | tuple[dict[str, str], int]:
        try:
            return await fn(*args, **kwargs)
        except ApiError as e:
            return ({"error": str(e)}, e.status)

    return inner
