"""版本控制完整性：包内源码必须被 git 追踪，忽略规则不得误伤包目录。"""

from __future__ import annotations

import subprocess
from pathlib import Path

import QvQChat

REPO = Path(QvQChat.__file__).resolve().parent.parent
PACKAGE = Path(QvQChat.__file__).resolve().parent
CACHE_DIRS = ("__pycache__", ".ruff_cache", ".pytest_cache")


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    assert result.returncode == 0, f"git {' '.join(args)} failed: {result.stderr}"
    return result.stdout


def _is_cache(path: Path) -> bool:
    return any(part in CACHE_DIRS for part in path.parts)


def test_package_sources_are_tracked():
    tracked = set(_git("ls-files", "--", "QvQChat").splitlines())
    missing = sorted(
        path.relative_to(REPO).as_posix()
        for path in PACKAGE.rglob("*.py")
        if not _is_cache(path) and path.relative_to(REPO).as_posix() not in tracked
    )
    assert not missing, "包内源码未被 git 追踪（检查 .gitignore 是否误伤）:\n" + "\n".join(missing)


def test_no_package_source_is_ignored():
    status = _git("status", "--short", "--ignored", "--", "QvQChat")
    ignored = [
        line[3:]
        for line in status.splitlines()
        if line.startswith("!!") and not any(token in line for token in CACHE_DIRS)
    ]
    assert not ignored, "包内路径被忽略规则命中:\n" + "\n".join(ignored)
