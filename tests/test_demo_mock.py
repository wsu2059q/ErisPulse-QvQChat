"""演示 mock 的配置数据与运行时配置声明保持一致。"""

from __future__ import annotations

import json
from dataclasses import fields as dc_fields
from pathlib import Path

from QvQChat.runtime.config import QvQConfig
from QvQChat.runtime.i18n import QvQI18n

ROOT = Path(__file__).resolve().parents[1]
MOCK_CONFIG = ROOT / "frontend" / "public" / "mock-config.js"
MOCK_JS = ROOT / "frontend" / "public" / "mock.js"


def _mock_config_payload() -> dict:
    text = MOCK_CONFIG.read_text(encoding="utf-8")
    marker = "window.GENERATED_CONFIG_BY_LANG = "
    start = text.index(marker) + len(marker)
    payload, _ = json.JSONDecoder().raw_decode(text[start:])
    return payload


def test_demo_mock_config_covers_runtime_config_fields_and_groups():
    payload = _mock_config_payload()
    runtime_keys = {f.name for f in dc_fields(QvQConfig)}
    runtime_groups = [group["id"] for group in QvQConfig.groups()]
    assert set(payload) == {"zh-CN", "zh-TW", "en", "ja", "ru"}
    for lang, config in payload.items():
        assert {item["key"] for item in config["fields"]} == runtime_keys, lang
        assert [group["id"] for group in config["groups"]] == runtime_groups, lang
        assert all(item["description"] for item in config["fields"]), lang


def test_demo_mock_config_descriptions_match_registered_translations():
    payload = _mock_config_payload()
    for lang in ("zh-CN", "en"):
        fields = {item["key"]: item for item in payload[lang]["fields"]}
        sample = QvQI18n.default_model.translations
        assert fields["default_model"]["description"] == sample[lang]


def test_demo_mock_serves_full_config_and_settings_pages():
    source = MOCK_JS.read_text(encoding="utf-8")
    for path in (
        "/api/qvq/config",
        "/api/qvq/accounts",
        "/api/qvq/registry",
        "/api/qvq/registry/detail",
        "/api/qvq/triggers",
        "/api/qvq/triggers/save",
        "/api/qvq/mcp/save",
        "/api/qvq/migrations",
        "/api/qvq/trash/list",
    ):
        assert f'"{path}"' in source, path
