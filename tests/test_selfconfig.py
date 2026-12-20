import json
import os

from QvQChat import texts
from QvQChat.Main import Main
from QvQChat.agent.tools import ToolRegistry
from QvQChat.tools_builtin import selfconfig

from fakes import FakeMain, FakeSendChain, make_ctx


def _names(registry: ToolRegistry):
    return {t.name for t in registry.list()}


def test_tools_registered_and_flag_gated():
    registry = ToolRegistry()
    selfconfig.register(registry, FakeMain())
    assert {"manage_models", "manage_mcp", "manage_config"} <= _names(registry)
    off = ToolRegistry()
    selfconfig.register(off, FakeMain(self_config=False))
    assert not _names(off) & {"manage_models", "manage_mcp", "manage_config"}


def test_capability_prompt_requires_api_grounding():
    from QvQChat.agent.prompts import CAPABILITY_PROMPT

    assert "list_platforms" in CAPABILITY_PROMPT
    assert "不编名字" in CAPABILITY_PROMPT
    assert "作为一个 AI" in CAPABILITY_PROMPT and "长篇检讨" in CAPABILITY_PROMPT


async def test_builtin_skill_present_and_gated():
    main = FakeMain()
    names = [s["name"] for s in await main.skills.list_skills()]
    assert "self-config" in names
    assert {"qvq-setup", "qvq-tune", "qvq-health"} <= set(names)
    tune = next(s for s in await main.skills.list_skills() if s["name"] == "qvq-tune")
    assert "manage_plugin_config" in tune["body"]
    off = FakeMain(self_config=False)
    off_names = [s["name"] for s in await off.skills.list_skills()]
    assert "self-config" not in off_names
    assert not {"qvq-setup", "qvq-tune", "qvq-health"} & set(off_names)
    disabled = FakeMain(skills_disabled=["self-config"])
    skill = next(s for s in await disabled.skills.list_skills() if s["name"] == "self-config")
    assert skill["enabled"] is False
    assert skill["source"] == "builtin"


async def test_manage_models_roundtrip():
    ctx = make_ctx()
    out = json.loads(
        await selfconfig.manage_models(
            ctx,
            action="save",
            provider={
                "id": "p1",
                "name": "P1",
                "base_url": "https://api.p1/v1",
                "api_key": os.environ.get("QVQCHAT_TEST_KEY_3", "cfg-key-selfconfig"),
                "models": [{"id": "m1", "enabled": True}],
            },
        )
    )
    assert out["ok"] is True
    assert out["provider"]["api_key"].endswith("nfig") and "cfg-key-selfconfig" not in out

    listing = json.loads(await selfconfig.manage_models(ctx, action="list"))
    assert listing["providers"][0]["api_key"].endswith("nfig")
    assert listing["providers"][0]["enabled_models"] == ["m1"]

    assert json.loads(await selfconfig.manage_models(ctx, action="set_default", model_id="p1:m1"))["ok"] is True
    assert ctx.sdk.config_sets[-1] == ("QvQChat.default_model", "p1:m1")
    assert "unknown model" in await selfconfig.manage_models(ctx, action="set_default", model_id="nope")

    # api_key 留空保留原值
    await selfconfig.manage_models(ctx, action="save", provider={"id": "p1", "base_url": "https://api.p1/v1"})
    stored = ctx.main.pool.get_provider("p1")
    assert stored["api_key"] == os.environ.get("QVQCHAT_TEST_KEY_3", "cfg-key-selfconfig")
    assert stored["models"][0]["id"] == "m1"

    assert json.loads(await selfconfig.manage_models(ctx, action="delete", provider_id="p1"))["ok"] is True


async def test_manage_mcp_save_remove():
    ctx = make_ctx()
    out = json.loads(
        await selfconfig.manage_mcp(
            ctx,
            action="save",
            name="srv",
            transport="http",
            url="http://127.0.0.1:9",
        )
    )
    assert out["ok"] is True and out["server"]["url"] == "http://127.0.0.1:9"
    assert any(s["name"] == "srv" for s in await ctx.main.mcp.list_servers())
    assert json.loads(await selfconfig.manage_mcp(ctx, action="remove", name="srv"))["ok"] is True
    assert await ctx.main.mcp.list_servers() == []


async def test_manage_config_roundtrip():
    ctx = make_ctx()
    everything = json.loads(await selfconfig.manage_config(ctx, action="get"))
    assert "aggregate_window" in everything
    assert json.loads(await selfconfig.manage_config(ctx, action="get", key="tool_notice_mode")) == {
        "tool_notice_mode": "brief"
    }
    out = json.loads(await selfconfig.manage_config(ctx, action="set", updates={"aggregate_window": 0, "bogus": 1}))
    assert out["applied"] == ["aggregate_window"]
    assert set(out["rejected"]) == {"bogus"} and out["rejected"]["bogus"]
    assert ctx.sdk.config_sets[-1] == ("QvQChat.aggregate_window", 0)


async def test_manage_config_rejects_bad_values_with_reason():
    """set 走统一 coerce：坏值拒收并带原因，好值照常抝合落盘。"""
    ctx = make_ctx()
    out = json.loads(
        await selfconfig.manage_config(
            ctx,
            action="set",
            updates={"context_limit": "", "wake_prefixes": "a\nb", "reply_private": "true", "security_level": "wild"},
        )
    )
    assert out["applied"] == ["wake_prefixes"]
    assert ctx.sdk.config_sets[-1] == ("QvQChat.wake_prefixes", ["a", "b"])
    assert set(out["rejected"]) == {"context_limit", "reply_private", "security_level"}
    for reason in out["rejected"].values():
        assert reason
    assert out["ok"] is False


async def test_send_message_forward_fallback_reports_honestly():
    """转发尝试失败必须如实回报回落，且记录已发送目标。"""
    from QvQChat.tools_builtin import erispulse

    ctx = make_ctx(forward_threshold=10)
    ctx.main.sdk.adapter.add(
        "test",
        FakeSendChain(sends=("MergeForward", "Text"), fail_on=("MergeForward",)),
        sends=("MergeForward", "Text"),
    )
    out = await erispulse.send_message(ctx, "test", "group", "g1", text="内容" * 40)
    assert texts.t("forward_fallback") in out
    assert ctx.sent_log == [("test", "group", "g1")]


async def test_send_message_failed_status_retries_next_method():
    """OneBot11 式 status=failed 不抛异常，需换下一个发送方式而不是当成功。"""
    from fakes import _Pending
    from QvQChat.tools_builtin import erispulse

    calls = []

    class FailedChain:
        def To(self, *args):
            return self

        def __getattr__(self, name):
            def record(*args, **kwargs):
                calls.append(name)
                return _Pending({"status": "failed", "retcode": 1400})

            return record

    ctx = make_ctx(forward_threshold=0)
    ctx.main.sdk.adapter.add("test", FailedChain(), sends=("Markdown", "Text"))
    out = await erispulse.send_message(ctx, "test", "group", "g1", text="hello")
    assert "send_message" in out and "failed" in out.lower()
    assert calls.count("Markdown") == 1 and calls.count("Text") == 1
    assert ctx.sent_log == []


async def test_run_prompt_skips_final_send_when_ai_delivered():
    """主动任务里 AI 已用 send_message 投递过目标 → 不再补发总结段。"""
    from test_aggregate import make_main

    main = make_main()

    class Runner:
        async def run(self, **kwargs):
            kwargs["ctx"].sent_log.append(("onebot11", "private", "u1"))
            assert any(
                m.get("role") == "system" and "send_message" in str(m.get("content")) for m in kwargs["messages"]
            )
            return type(
                "R", (), {"text": "日报已发", "usage": {}, "tool_trace": [{"tool": "send_message"}], "rounds": []}
            )()

    main.runner = Runner()
    sends = []

    async def fake_send(platform, detail_type, target_id, segments, from_tools=False, chat_key=""):
        sends.append((platform, detail_type, target_id))

    main.delivery = type("D", (), {"send_segments": staticmethod(fake_send)})()
    await Main.run_prompt(main, "onebot11:private:u1", "发日报", origin="task")
    assert sends == []


async def test_run_prompt_tool_run_delivers_as_forward():
    from test_aggregate import make_main

    main = make_main()
    sends = []

    async def fake_send(platform, detail_type, target_id, segments, from_tools=False, chat_key=""):
        sends.append((platform, detail_type, target_id, from_tools))

    main.delivery = type("D", (), {"send_segments": staticmethod(fake_send)})()
    await Main.run_prompt(main, "onebot11:private:u1", "纯回答", origin="task")
    assert sends == [("onebot11", "private", "u1", False)]


async def test_manage_personas_bind_and_global():
    ctx = make_ctx()
    out = json.loads(
        await selfconfig.manage_personas(
            ctx,
            action="save",
            persona_id="terse",
            name="Terse",
            system="Keep it to one sentence.",
        )
    )
    assert out["ok"] is True
    listing = json.loads(await selfconfig.manage_personas(ctx, action="list"))
    assert any(p["id"] == "terse" for p in listing["personas"])

    out = json.loads(await selfconfig.manage_personas(ctx, action="bind", persona="terse"))
    assert out["chat_key"] == ctx.chat_key
    resolved = ctx.main.personas.resolve(ctx.chat_key)
    assert resolved["id"] == "terse"

    out = json.loads(await selfconfig.manage_personas(ctx, action="set_global", persona_id="concise"))
    assert await ctx.main.personas.global_default() == "concise"
    fallback = ctx.main.personas.resolve("other:private:9")
    assert fallback["id"] == "concise"

    out = json.loads(await selfconfig.manage_personas(ctx, action="unbind"))
    assert out["ok"] is True
    out = json.loads(await selfconfig.manage_personas(ctx, action="delete", persona_id="terse"))
    assert out["ok"] is True


async def test_manage_config_get_full_is_parseable_and_masks_secrets():
    """全量读取不再被 4000 字符截断（JSON 可解析），secret 字段脱敏。"""
    ctx = make_ctx()
    ctx.config.view_token = "super-secret-token"
    everything = json.loads(await selfconfig.manage_config(ctx, action="get"))
    assert len(everything) > 100
    assert everything["view_token"] == "***"
    assert "forward_external_reply" in everything and "eco_admin" in everything


async def test_manage_personas_account_tier_binding():
    """AI 可给「某个 bot 账户」绑人格：list 暴露 current_account，bind 支持 @账户 / platform:* 层级。"""
    ctx = make_ctx()
    ctx.chat_key = "onebot11:group:123@643319481"
    json.loads(
        await selfconfig.manage_personas(
            ctx,
            action="save",
            persona_id="amer",
            name="Amer",
            system="你是 Amer，猫娘。",
        )
    )
    listing = json.loads(await selfconfig.manage_personas(ctx, action="list"))
    assert listing["current_account"] == "643319481"
    assert listing["account_binding_key"] == "@643319481"

    # 账户级绑定：该账户的全部会话都生效
    json.loads(
        await selfconfig.manage_personas(
            ctx,
            action="bind",
            persona="amer",
            chat_key="@643319481",
        )
    )
    assert ctx.main.personas.resolve("onebot11:group:999@643319481")["id"] == "amer"
    assert ctx.main.personas.resolve("onebot11:private:7@643319481")["id"] == "amer"
    # 其它账户不受影响
    assert ctx.main.personas.resolve("onebot11:group:999@111111")["id"] != "amer"

    # 会话级覆盖账户级
    json.loads(
        await selfconfig.manage_personas(
            ctx,
            action="bind",
            persona="concise",
            chat_key="onebot11:group:123@643319481",
        )
    )
    assert ctx.main.personas.resolve(ctx.chat_key)["id"] == "concise"

    # 平台级：别的平台不受影响
    json.loads(
        await selfconfig.manage_personas(
            ctx,
            action="unbind",
            chat_key="@643319481",
        )
    )
    json.loads(
        await selfconfig.manage_personas(
            ctx,
            action="bind",
            persona="amer",
            chat_key="onebot11:*",
        )
    )
    assert ctx.main.personas.resolve("onebot11:group:1@222")["id"] == "amer"
    assert ctx.main.personas.resolve("yunhu:group:1")["id"] != "amer"


def test_coerce_dict_field_tolerates_empty_and_json_string():
    """回归：secret+dict 字段（embedding_provider）此前以字符串上送必被拒，且空值/None 全部失败。"""
    from QvQChat.Config import QvQConfig

    ok, coerced, err = QvQConfig.coerce("embedding_provider", {"base_url": "https://x/v1"})
    assert ok and coerced == {"base_url": "https://x/v1"}
    for empty in (None, "", "{}", "  "):
        ok, coerced, err = QvQConfig.coerce("embedding_provider", empty)
        assert ok and coerced == {}, (empty, err)
    ok, coerced, err = QvQConfig.coerce("embedding_provider", '{"base_url":"https://y/v1","api_key":"sk-1"}')
    assert ok and coerced["api_key"] == "sk-1"
    ok, coerced, err = QvQConfig.coerce("embedding_provider", "not json")
    assert not ok


async def test_manage_personas_full_field_coverage():
    """AI 自管理工具覆盖全部人格字段：口头禅/禁语/头像/预填充/模型参数经工具落库。"""
    ctx = make_ctx()
    out = json.loads(
        await selfconfig.manage_personas(
            ctx,
            action="save",
            persona_id="full",
            name="Full",
            system="sys",
            catchphrases=["喵呜~", "诶——"],
            banned_words=["脏话"],
            avatar="https://example.com/a.png",
            prefill="喵呜~",
            temperature=0.8,
            max_tokens=2048,
        )
    )
    assert out["ok"] is True
    saved = ctx.main.personas.get("full")
    assert saved["catchphrases"] == ["喵呜~", "诶——"]
    assert saved["banned_words"] == ["脏话"]
    assert saved["avatar"] == "https://example.com/a.png"
    assert saved["prefill"] == "喵呜~"
    assert saved["temperature"] == 0.8 and saved["max_tokens"] == 2048


async def test_run_task_binds_account_identity():
    """定时任务账户身份：account 字段/存量 chat_key 后缀都能给会话键加上 @账户。"""
    from test_aggregate import make_main

    main = make_main()
    captured = []

    async def fake_run_prompt(chat_key, prompt, **kw):
        captured.append(chat_key)

    main.run_prompt = fake_run_prompt
    # 新任务：account 字段
    await Main.run_task(
        main, {"platform": "onebot11", "target_type": "group", "target_id": "42", "prompt": "p", "account": "Amer"}
    )
    assert captured[0] == "onebot11:group:42@Amer"
    # 存量任务：无 account 字段，回退创建时 chat_key 的 @后缀
    await Main.run_task(
        main,
        {
            "platform": "onebot11",
            "target_type": "group",
            "target_id": "42",
            "prompt": "p",
            "chat_key": "onebot11:group:42@Eris",
        },
    )
    assert captured[1] == "onebot11:group:42@Eris"
    # 无账户信息：不加后缀（单账户部署不受影响）
    await Main.run_task(main, {"platform": "onebot11", "target_type": "group", "target_id": "42", "prompt": "p"})
    assert captured[2] == "onebot11:group:42"


async def test_schedule_tool_defaults_account_from_ctx():
    """创建任务工具：缺省 account 取当前会话的 self_id（多账户不再错身份）。"""
    from QvQChat.tools_builtin import schedule as sched
    from test_aggregate import make_main
    from tests.fakes import make_ctx

    main = make_main()
    ctx = make_ctx(main)
    ctx.self_id = "Amer"
    await sched.create_scheduled_task(
        ctx,
        name="日报",
        schedule="cron:0 9 * * *",
        platform="onebot11",
        target_type="group",
        target_id="42",
        prompt="写日报",
    )
    task = next(t for t in await main.scheduler.list() if t.get("name") == "日报")
    assert task.get("account") == "Amer"


def test_manage_config_groups_discovers_all_fields():
    """groups 动作：按组返回全部配置字段（新字段自动出现，无需同步工具描述）。"""
    import asyncio
    import json as _json
    from fakes import make_ctx
    from QvQChat.Config import QvQConfig
    from dataclasses import fields as _dcf

    ctx = make_ctx()
    out = asyncio.run(selfconfig.manage_config(ctx, action="groups"))
    data = _json.loads(out)
    groups = data["groups"]
    all_names = {k for g in groups.values() for k in g}
    expected = {f.name for f in _dcf(QvQConfig)}
    assert expected <= all_names, f"groups 漏字段: {expected - all_names}"
    assert data.get("hint")
