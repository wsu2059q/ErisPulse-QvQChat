"""相对导入完整性：包内每一处相对导入（含函数内的延迟导入）都解析到真实的模块与真实的名字。"""

import ast
import importlib
from pathlib import Path

import QvQChat

PACKAGE_DIR = Path(QvQChat.__file__).resolve().parent


def _module_parts(path: Path) -> list[str]:
    return list(path.relative_to(PACKAGE_DIR.parent).with_suffix("").parts)


def _resolve(path: Path, node: ast.ImportFrom) -> str:
    """求相对导入的目标模块名：一级相对导入指向所在包，`__init__.py` 所在目录本身即该包。"""
    package = _module_parts(path)[:-1]
    base = package[: len(package) - (node.level - 1)]
    return ".".join([*base, *([node.module] if node.module else [])])


def _relative_imports():
    for path in sorted(PACKAGE_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level:
                yield path.relative_to(PACKAGE_DIR.parent).as_posix(), node


def test_every_relative_import_resolves():
    problems = []
    for location, node in _relative_imports():
        module_name = _resolve(PACKAGE_DIR.parent / location, node)
        try:
            module = importlib.import_module(module_name)
        except Exception as e:
            problems.append(f"{location}:{node.lineno} cannot import {module_name}: {e}")
            continue
        for alias in node.names:
            if alias.name == "*":
                continue
            if not hasattr(module, alias.name):
                try:
                    importlib.import_module(f"{module_name}.{alias.name}")
                except Exception:
                    problems.append(f"{location}:{node.lineno} {module_name} has no name {alias.name}")
    assert not problems, "\n".join(problems)
