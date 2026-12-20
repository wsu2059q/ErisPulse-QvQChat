"""配置说明的翻译质量：五语齐全，日文与俄文必须是本语言写成的文本。"""

from __future__ import annotations

import re

from QvQChat.runtime.i18n import QvQI18n

LANGS = ("zh-CN", "zh-TW", "en", "ja", "ru")
# 不参与判定的记号：代码样式片段、网址、占位符、下划线或点分连接的标识符、斜杠或逗号分隔的选项枚举
NON_PROSE = re.compile(
    r"`[^`]*`"
    r"|https?://\S+"
    r"|\{[^}]*\}"
    r"|\b\w+[_.]\w+[\w.*]*\b"
    r"|\b\w+(?:\s*[/,]\s*\w+)+\b"
)
# 连续的英文单词：整句未翻译的文本由它构成，正常译文里的产品名与配置键不会连成串
ENGLISH_RUN = re.compile(r"\b[A-Za-z]{2,}\b(?:[ ,;:()/+-]+\b[A-Za-z]{2,}\b){3,}")
KANA = re.compile(r"[\u3040-\u30ff]")
HAN = re.compile(r"[\u4e00-\u9fff]")
CYRILLIC = re.compile(r"[\u0400-\u04ff]")


def _prose(text: str) -> str:
    return NON_PROSE.sub("", text)


def test_every_config_description_has_all_five_languages() -> None:
    keys = QvQI18n._collect_keys()
    missing = sorted(name for name, key in keys.items() if not all(key.translations.get(lang) for lang in LANGS))
    assert not missing, f"缺少语言的配置项: {missing}"


def test_japanese_descriptions_are_written_in_japanese() -> None:
    failing: dict[str, str] = {}
    for name, key in QvQI18n._collect_keys().items():
        text = key.translations["ja"]
        if not KANA.search(text) or ENGLISH_RUN.search(_prose(text)):
            failing[name] = text
    assert not failing, "日文说明不是日文: " + "; ".join(f"{k}: {v[:50]}" for k, v in failing.items())


def test_russian_descriptions_are_written_in_russian() -> None:
    failing: dict[str, str] = {}
    for name, key in QvQI18n._collect_keys().items():
        text = key.translations["ru"]
        if not CYRILLIC.search(text) or ENGLISH_RUN.search(_prose(text)):
            failing[name] = text
    assert not failing, "俄文说明不是俄文: " + "; ".join(f"{k}: {v[:50]}" for k, v in failing.items())
