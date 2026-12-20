"""扩展存储的命名空间隔离。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

from .constants import EXTENSION_STORAGE_KEY_PREFIX
from .permissions import Permission

__all__ = ["ExtensionStorage", "MemoryStorage", "StorageBackend"]


class MemoryStorage:
    """内存键值存储，实现 StorageBackend

    :attribute data: [dict[str, Any] 存储内容
    """

    def __init__(self) -> None:
        """初始化空存储"""
        self.data: dict[str, Any] = {}

    async def get(self, key: str, default: Any = None) -> Any:
        """读取键值

        :param key: [str] 键名
        :param default: [Any] 键不存在时返回的值 (默认: None)
        :return: Any 键对应的值
        """
        return self.data.get(key, default)

    async def set(self, key: str, value: Any) -> None:
        """写入键值

        :param key: [str] 键名
        :param value: [Any] 待写入的值
        """
        self.data[key] = value

    async def delete(self, key: str) -> None:
        """删除键

        :param key: [str] 键名
        """
        self.data.pop(key, None)

    async def keys(self, prefix: str = "") -> list[str]:
        """列出键名

        :param prefix: [str] 只返回以该前缀开头的键 (默认: "")
        :return: list[str] 键名列表
        """
        return sorted(key for key in self.data if key.startswith(prefix))


@runtime_checkable
class StorageBackend(Protocol):
    """内核所需的键值存储接口"""

    async def get(self, key: str, default: Any = None) -> Any:
        """读取键值

        :param key: [str] 完整键名
        :param default: [Any] 键不存在时返回的值 (默认: None)
        :return: Any 键对应的值
        """
        ...

    async def set(self, key: str, value: Any) -> None:
        """写入键值

        :param key: [str] 完整键名
        :param value: [Any] 待写入的值
        """
        ...

    async def delete(self, key: str) -> None:
        """删除键

        :param key: [str] 完整键名
        """
        ...

    async def keys(self, prefix: str = "") -> list[str]:
        """列出键名

        :param prefix: [str] 只返回以该前缀开头的键 (默认: "")
        :return: list[str] 键名列表
        """
        ...


class ExtensionStorage:
    """扩展专属命名空间存储

    :attribute extension_id: [str] 扩展 id
    :attribute namespace: [str] 命名空间前缀，即本扩展全部落盘键的公共前缀
    """

    extension_id: str
    namespace: str

    def __init__(
        self,
        backend: StorageBackend,
        extension_id: str,
        *,
        checker: Callable[[Permission], None] | None = None,
    ) -> None:
        """初始化存储

        :param backend: [StorageBackend] 键值存储后端
        :param extension_id: [str] 扩展 id
        :param checker: [Callable[[Permission], None] | None] 权限校验回调，权限未授予时抛出
            PermissionDeniedError；get 与 keys 校验 storage.read，set、delete 与 clear 校验
            storage.write。None 表示不校验权限 (默认: None)
        """
        self._backend = backend
        self.extension_id = extension_id
        self.namespace = EXTENSION_STORAGE_KEY_PREFIX.format(extension_id)
        self._checker = checker

    def key(self, name: str) -> str:
        """把相对键名解析为落盘键名

        :param name: [str] 扩展自定义的相对键名
        :return: str 带命名空间前缀的落盘键名
        :raises ValueError: name 不是非空字符串时抛出
        """
        if not isinstance(name, str) or not name:
            raise ValueError("storage key must be a non-empty string")
        return self.namespace + name

    async def get(self, name: str, default: Any = None) -> Any:
        """读取键值

        :param name: [str] 相对键名
        :param default: [Any] 键不存在时返回的值 (默认: None)
        :return: Any 键对应的值
        :raises PermissionDeniedError: 未持有 storage.read 权限时抛出
        """
        self._require(Permission.STORAGE_READ)
        return await self._backend.get(self.key(name), default)

    async def set(self, name: str, value: Any) -> None:
        """写入键值

        :param name: [str] 相对键名
        :param value: [Any] 待写入的值
        :raises PermissionDeniedError: 未持有 storage.write 权限时抛出
        """
        self._require(Permission.STORAGE_WRITE)
        await self._backend.set(self.key(name), value)

    async def delete(self, name: str) -> None:
        """删除键

        :param name: [str] 相对键名
        :raises PermissionDeniedError: 未持有 storage.write 权限时抛出
        """
        self._require(Permission.STORAGE_WRITE)
        await self._backend.delete(self.key(name))

    async def keys(self, prefix: str = "") -> list[str]:
        """列出本命名空间下的相对键名

        :param prefix: [str] 只返回以该前缀开头的相对键名 (默认: "")
        :return: list[str] 相对键名列表
        :raises PermissionDeniedError: 未持有 storage.read 权限时抛出
        """
        self._require(Permission.STORAGE_READ)
        raw = await self._backend.keys(self.namespace + prefix)
        return sorted(item[len(self.namespace) :] for item in raw if item.startswith(self.namespace))

    async def clear(self) -> int:
        """删除本命名空间下的全部键

        :return: int 被删除的键数量
        :raises PermissionDeniedError: 未持有 storage.write 权限时抛出
        """
        self._require(Permission.STORAGE_WRITE)
        names = await self._backend.keys(self.namespace)
        for name in names:
            await self._backend.delete(name)
        return len(names)

    def _require(self, permission: Permission) -> None:
        if self._checker is not None:
            self._checker(permission)
