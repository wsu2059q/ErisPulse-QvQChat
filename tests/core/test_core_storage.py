from __future__ import annotations

import pytest

from QvQChat.core import constants
from QvQChat.core.contributions import ToolSpec
from QvQChat.core.errors import PermissionDeniedError
from QvQChat.core.permissions import Permission
from QvQChat.core.storage import ExtensionStorage, StorageBackend


class MemoryBackend:
    def __init__(self) -> None:
        self.data: dict[str, object] = {}

    async def get(self, key: str, default: object = None) -> object:
        return self.data.get(key, default)

    async def set(self, key: str, value: object) -> None:
        self.data[key] = value

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)

    async def keys(self, prefix: str = "") -> list[str]:
        return sorted(key for key in self.data if key.startswith(prefix))


def tool(name: str, permissions: frozenset[Permission] | None = None) -> ToolSpec:
    return ToolSpec(name=name, description="", parameters={}, permissions=permissions or frozenset())


async def test_key_is_namespaced_per_extension() -> None:
    backend = MemoryBackend()
    first = ExtensionStorage(backend, "weather")
    second = ExtensionStorage(backend, "notes")

    await first.set("city", "北京")
    await second.set("city", "上海")

    prefix = constants.EXTENSION_STORAGE_KEY_PREFIX
    assert backend.data == {prefix.format("weather") + "city": "北京", prefix.format("notes") + "city": "上海"}
    assert await first.get("city") == "北京"
    assert await second.get("city") == "上海"
    assert await first.keys() == ["city"]


async def test_backend_satisfies_protocol() -> None:
    assert isinstance(MemoryBackend(), StorageBackend)


async def test_missing_key_returns_default_and_delete_is_idempotent() -> None:
    storage = ExtensionStorage(MemoryBackend(), "weather")

    assert await storage.get("missing", "fallback") == "fallback"
    await storage.delete("missing")
    await storage.set("a", 1)
    await storage.delete("a")
    await storage.delete("a")

    assert await storage.keys() == []


async def test_keys_filters_by_relative_prefix_and_clear_removes_only_own_namespace() -> None:
    backend = MemoryBackend()
    storage = ExtensionStorage(backend, "weather")
    other = ExtensionStorage(backend, "notes")
    await storage.set("cfg:a", 1)
    await storage.set("cfg:b", 2)
    await storage.set("state", 3)
    await other.set("cfg:c", 4)

    assert await storage.keys("cfg:") == ["cfg:a", "cfg:b"]

    assert await storage.clear() == 3
    assert await storage.keys() == []
    assert await other.keys() == ["cfg:c"]


def test_key_rejects_non_string_or_empty_names() -> None:
    storage = ExtensionStorage(MemoryBackend(), "weather")

    with pytest.raises(ValueError, match="non-empty string"):
        storage.key("")
    with pytest.raises(ValueError, match="non-empty string"):
        storage.key(1)  # type: ignore[arg-type]
    assert storage.namespace == "QvQChat:ext:weather:"


def _checker(*granted: str):
    allowed = frozenset(Permission.parse(name) for name in granted)

    def check(permission: Permission) -> None:
        if permission not in allowed:
            raise PermissionDeniedError(
                f"extension weather is not granted {permission.value}",
                extension_id="weather",
                permission=permission.value,
            )

    return check


async def test_storage_operations_are_gated_by_storage_permissions() -> None:
    backend = MemoryBackend()
    readonly = ExtensionStorage(backend, "weather", checker=_checker("storage.read"))
    assert await readonly.get("missing", "fallback") == "fallback"
    with pytest.raises(PermissionDeniedError, match=r"storage\.write"):
        await readonly.set("k", 1)
    with pytest.raises(PermissionDeniedError, match=r"storage\.write"):
        await readonly.delete("k")
    with pytest.raises(PermissionDeniedError, match=r"storage\.write"):
        await readonly.clear()

    full = ExtensionStorage(backend, "weather", checker=_checker("storage.read", "storage.write"))
    await full.set("a", 1)
    assert await full.get("a") == 1
    assert await full.keys() == ["a"]
    await full.delete("a")
    assert await full.keys() == []


async def test_storage_without_checker_stays_ungated() -> None:
    storage = ExtensionStorage(MemoryBackend(), "other")
    await storage.set("x", 1)
    assert await storage.get("x") == 1
