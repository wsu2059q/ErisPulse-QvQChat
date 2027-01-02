"""版本防呆：pyproject 构建版本与运行时 __version__ 必须一致。"""
import re
from pathlib import Path

from QvQChat.version import __version__


def test_pyproject_version_matches_runtime():
    pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert match, "pyproject.toml 缺少 version 字段"
    assert match.group(1) == __version__, (
        f"pyproject.toml version={match.group(1)} 与 QvQChat/version.py __version__={__version__} 不一致——"
        "发版要同步改两处（或改为 hatch dynamic 从 version.py 读）"
    )


def test_sdk_floor_matches_between_pyproject_and_module():
    from QvQChat.Main import Main

    pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
    match = re.search(r'"ErisPulse>=([^"]+)"', pyproject.read_text(encoding="utf-8"))
    assert match, "pyproject.toml 缺少 ErisPulse 依赖下限"
    assert Main.min_sdk_version == match.group(1), (
        f"Main.min_sdk_version={Main.min_sdk_version} 与 pyproject.toml ErisPulse>={match.group(1)} 不一致"
    )
