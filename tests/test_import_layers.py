"""目录分层：core/shared 不反向依赖业务，业务不直接依赖 dashboard。"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "QvQChat"


def _module_parts(path: Path) -> list[str]:
    return list(path.relative_to(ROOT.parent).with_suffix("").parts)


def _resolve(path: Path, module: str | None, level: int) -> str:
    parts = _module_parts(path)
    if level <= 0:
        return module or ""
    package = parts[:-1]
    drop = level - 1
    base = package[: len(package) - drop] if drop else package
    return ".".join(base + ([module] if module else []))


def _targets(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    result: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            result.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            result.add(_resolve(path, node.module, node.level or 0))
    return {item for item in result if item.startswith("QvQChat")}


def _files(package: str) -> list[Path]:
    return sorted((ROOT / package).rglob("*.py"))


def test_core_does_not_depend_on_business_packages():
    for path in _files("core"):
        for target in _targets(path):
            assert target == "QvQChat.core" or target.startswith("QvQChat.core."), f"{path} imports {target}"


def test_shared_does_not_depend_on_business_packages():
    for path in _files("shared"):
        for target in _targets(path):
            assert target == "QvQChat.shared" or target.startswith("QvQChat.shared."), f"{path} imports {target}"


def test_business_packages_do_not_import_dashboard():
    packages = ("chat", "conversation", "agent", "engine", "runtime", "tools_builtin", "bridge", "participation")
    for package in packages:
        for path in _files(package):
            for target in _targets(path):
                assert not target.startswith("QvQChat.dashboard"), f"{path} imports {target}"


def test_root_live_shim_matches_runtime():
    from QvQChat.live import LiveRegistry
    from QvQChat.runtime.live import LiveRegistry as RuntimeLiveRegistry

    assert LiveRegistry is RuntimeLiveRegistry
