"""控制台宿主契约
DashboardManager 提供给 dashboard 包各 mixin 的属性与跨 mixin 方法的类型声明。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from ..runtime.live import LiveRegistry
    from .trash import TrashStore

__all__ = ["DashboardHost"]


class DashboardHost:
    """控制台 mixin 的宿主契约

    {!--< internal-use >!--}
    只含类型声明，运行期不产生任何属性或方法。

    :attribute main: [Any] 宿主模块实例
    :attribute sdk: [Any] 框架 SDK 对象
    :attribute _live: [LiveRegistry] 实况运行注册表
    :attribute _trash: [TrashStore] 回收站存储
    :attribute _restore_fns: [dict[str, Callable]] 回收站各类型的恢复函数
    :attribute _trash_put: [Callable] 写入回收站，参数为 kind、payload，返回令牌
    :attribute _trash_pop: [Callable] 取出并移除一条回收站记录
    :attribute _query: [Callable] 读取请求的查询参数，参数为 request、name
    :attribute _ui_defaults: [Callable] 读取控制台默认值
    :attribute _config_snapshot: [Callable] 返回全部配置字段的当前值
    """

    main: Any
    sdk: Any
    _live: LiveRegistry
    _trash: TrashStore
    _restore_fns: dict[str, Callable[[Any], Any]]
    _trash_put: Callable[[str, Any], Awaitable[str]]
    _trash_pop: Callable[[str], Awaitable[Any]]
    _query: Callable[[Any, str], str | None]
    _ui_defaults: Callable[[], Awaitable[dict[str, Any]]]
    _config_snapshot: Callable[[], dict[str, Any]]
