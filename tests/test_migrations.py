import pytest

from QvQChat.conversation.repository import CONV_PREFIX, SEED_BOT_PREFIXES, SEED_HEADER_PREFIXES
from QvQChat.migrations import MIGRATION_REPORT_KEY, MIGRATION_STATE_KEY, LegacyMigrator

from fakes import FakeMain

KEY = "test:group:1"


async def seed_legacy(main) -> None:
    sdk = main.sdk
    await sdk.storage.aset(
        "QvQChat:models",
        [
            {"model": "m1", "base_url": "https://example.test/v1", "api_key": "k", "temperature": 0.4, "max_tokens": 128},
            {"model": "m2"},
        ],
    )
    await sdk.storage.aset("QvQChat:chatcfg:test:group:1", {"session_budget": 0})
    await sdk.storage.aset("QvQChat:chatcfg:test:group:2", {"session_budget": 100})
    await sdk.storage.aset(f"QvQChat:binding:{KEY}", "assistant")
    await sdk.storage.aset(
        CONV_PREFIX + KEY,
        {
            "contexts": [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": SEED_BOT_PREFIXES[0] + "旧注解"},
                {"role": "assistant", "content": ""},
                {"role": "assistant", "content": "", "rounds": [{"tools": []}]},
            ],
            "persona": "stale",
            "facts": "oops",
        },
    )
    await sdk.storage.aset(
        "QvQChat:mcp_servers",
        [{"name": "files", "command": "npx"}, {"name": "docs", "url": "https://example.test/sse"}],
    )
    await sdk.storage.aset("QvQChat:ui_defaults", {"density": 3, "model": "m", "effort": None})


async def test_migrations_normalize_legacy_shapes_and_report():
    assert SEED_BOT_PREFIXES
    main = FakeMain()
    await seed_legacy(main)

    report = await LegacyMigrator(main).run("startup")

    assert report["trigger"] == "startup"
    assert all(step["status"] == "ok" for step in report["steps"]), report
    by_id = {step["id"]: step for step in report["steps"]}
    assert by_id["models_legacy"]["changed"] == 1
    assert by_id["persona_mirror"]["changed"] == 1
    assert by_id["policy_defaults"]["changed"] == 1
    assert by_id["conv_state"]["changed"] == 1
    assert by_id["mcp_transport"]["changed"] == 2
    assert by_id["ui_defaults"]["changed"] == 2

    providers = main.pool.list_providers()
    assert providers and providers[0]["id"] == "custom"
    assert [model["id"] for model in providers[0]["models"]] == ["m1", "m2"]
    assert await main.sdk.storage.aget("QvQChat:models") is not None

    assert "session_budget" not in await main.sdk.storage.aget("QvQChat:chatcfg:test:group:1")
    assert (await main.sdk.storage.aget("QvQChat:chatcfg:test:group:2"))["session_budget"] == 100

    state = await main.sdk.storage.aget(CONV_PREFIX + KEY)
    assert state["persona"] == "assistant"
    assert state["facts"] == []
    assert state["contexts"][1]["content"] == "旧注解"
    assert len(state["contexts"]) == 3

    servers = await main.sdk.storage.aget("QvQChat:mcp_servers")
    assert servers[0]["transport"] == "stdio"
    assert servers[1]["transport"] == "http"

    defaults = await main.sdk.storage.aget("QvQChat:ui_defaults")
    assert defaults == {"density": "3", "model": "m"}

    assert (await main.sdk.storage.aget(MIGRATION_STATE_KEY))["conv_state"]["changed"] == 1
    assert (await main.sdk.storage.aget(MIGRATION_REPORT_KEY))["trigger"] == "startup"

    second = await LegacyMigrator(main).run("manual")
    assert all(step["changed"] == 0 for step in second["steps"]), second


async def test_migrations_isolate_step_failures(monkeypatch):
    main = FakeMain()

    async def boom(self):
        raise RuntimeError("boom")

    monkeypatch.setattr(LegacyMigrator, "_step_ui_defaults", boom)
    report = await LegacyMigrator(main).run("manual")

    by_id = {step["id"]: step for step in report["steps"]}
    assert by_id["ui_defaults"]["status"] == "error"
    assert "boom" in by_id["ui_defaults"]["detail"]["error"]
    assert by_id["conv_index"]["status"] == "ok"


async def test_legacy_uploads_migrated_to_session_sandbox(tmp_path, monkeypatch):
    from QvQChat.tools_builtin import files as file_tools

    from fakes import make_ctx

    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "old.txt").write_text("old-data", encoding="utf-8")
    monkeypatch.setattr(LegacyMigrator, "_legacy_upload_root", staticmethod(lambda: legacy))
    main = FakeMain(file_workdir=str(tmp_path / "work"))
    await main.sdk.storage.aset(
        CONV_PREFIX + KEY,
        {
            "contexts": [
                {"role": "user", "content": "附件保存在 data/QvQChat/uploads/old.txt (8 bytes)"},
            ],
        },
    )
    report = await LegacyMigrator(main).run("manual")
    step = next(item for item in report["steps"] if item["id"] == "legacy_uploads")
    assert step["status"] == "ok" and step["changed"] == 1

    ctx = make_ctx(main=main, chat_key=KEY)
    copied = file_tools.sandbox_root(ctx) / "uploads" / "old.txt"
    assert copied.read_text(encoding="utf-8") == "old-data"
    assert await file_tools.read_file(ctx, "data/QvQChat/uploads/old.txt") == "old-data"
