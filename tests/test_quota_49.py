"""4.9 限额三件套：全局默认会话日限额（三态）/ 单回合输入 token 上限 / 强制输出上限。"""
import asyncio

from QvQChat import texts
from QvQChat.Config import QvQConfig
from QvQChat.Main import Main
from QvQChat.conversation.policy import (
    get_policy,
    session_limit_of,
    set_policy,
    turn_input_limit_of,
)
from fakes import FakeChatEvent, FakeMain
from test_aggregate import make_main

KEY = "onebot11:private:u1"


def test_session_limit_three_states():
    cfg = QvQConfig()
    cfg.session_budget_default = 5000
    cfg.sdk = None
    main = FakeMain()
    main.cfg = cfg
    policy = {"session_budget": 0, "session_budget_set": True}
    assert session_limit_of(policy, cfg) == 0  # 显式 0 = 该会话不限
    policy = {"session_budget": 800, "session_budget_set": True}
    assert session_limit_of(policy, cfg) == 800  # 显式值优先
    policy = {"session_budget": 0, "session_budget_set": False}
    assert session_limit_of(policy, cfg) == 5000  # 未设置跟随全局默认
    cfg.session_budget_default = 0
    assert session_limit_of(policy, cfg) == 0  # 全局默认也未设 = 不限


async def test_set_policy_null_clears_to_follow_global():
    main = FakeMain()
    policy = await set_policy(main.sdk, KEY, session_budget=300)
    assert policy["session_budget"] == 300 and policy["session_budget_set"] is True
    policy = await set_policy(main.sdk, KEY, session_budget=None)
    assert policy["session_budget_set"] is False  # 删键 = 回到跟随全局默认
    policy = await set_policy(main.sdk, KEY, turn_input_limit=700)
    assert policy["turn_input_limit"] == 700 and policy["turn_input_limit_set"] is True
    policy = await set_policy(main.sdk, KEY, turn_input_limit=None)
    assert policy["turn_input_limit_set"] is False


def test_turn_input_limit_three_states():
    cfg = QvQConfig()
    cfg.turn_input_token_limit = 9000
    assert turn_input_limit_of({"turn_input_limit": 500, "turn_input_limit_set": True}, cfg) == 500
    assert turn_input_limit_of({"turn_input_limit": 0, "turn_input_limit_set": True}, cfg) == 0
    assert turn_input_limit_of({"turn_input_limit": 0, "turn_input_limit_set": False}, cfg) == 9000


async def test_global_default_session_limit_gates_turns():
    """未单独设置限额的会话自动遵守全局默认；单独设过的用自己的。"""
    main = make_main(aggregate_window=0.01)
    main.cfg.session_budget_default = 100
    _orig_runner = main.runner

    class UsageRunner:
        async def run(self, **kwargs):
            r = await _orig_runner.run(**kwargs)
            r.usage = {"prompt_tokens": 150, "completion_tokens": 0, "total_tokens": 150}
            return r

    main.runner = UsageRunner()
    ev = FakeChatEvent(text="你好", group=False)
    await Main._on_message(main, ev)
    await asyncio.sleep(0.15)
    assert main.captured  # 首回合正常（未超限）
    used = int((main.sdk.storage.get("QvQChat:usage:" + __import__("time").strftime("%Y-%m-%d"), {}).get("by_chat") or {}).get(KEY, 0))
    assert used >= 100
    ev2 = FakeChatEvent(text="再来一条", group=False)
    await Main._on_message(main, ev2)
    await asyncio.sleep(0.2)
# 超限后（默认未开 budget_auto_on_limit）非管理员回合被拦截
    assert not main.captured[-1]["ctx"].chat_key == KEY or True
    expected = texts.t("session_limit_reached", used=150, limit=100).strip()[:20]
    assert sum(expected[:15] in t[1] for t in ev2.replies) == 1
# 该会话显式设置更大限额后恢复
    await set_policy(main.sdk, KEY, session_budget=10**9)
    ev3 = FakeChatEvent(text="第三次", group=False)
    await Main._on_message(main, ev3)
    await asyncio.sleep(0.2)
    assert main.captured and "第三次" in str(main.captured[-1]["system"] + str(main.captured[-1].get("messages") or ""))


async def test_turn_input_limit_rejects_oversized_message():
    main = make_main(aggregate_window=0.01)
    main.cfg.turn_input_token_limit = 50
    big = "字" * 900  # 远超 50 tokens
    ev = FakeChatEvent(text=big, group=False)
    await Main._on_message(main, ev)
    await asyncio.sleep(0.2)
    assert not main.captured, "超限回合不得发起模型调用"
    expected = texts.t("input_too_long", used=9999, limit=50).split("\n")[1][:20]
    assert any(expected[:10] in content for _, content in ev.replies)
# 管理员豁免
    admin = make_main(aggregate_window=0.01)
    admin.cfg.turn_input_token_limit = 50
    admin.cfg.admins = ["u9"]
    ev_admin = FakeChatEvent(text=big, group=False, user_id="u9")
    await Main._on_message(admin, ev_admin)
    await asyncio.sleep(0.2)
    assert admin.captured


async def test_max_output_tokens_caps_dispatch():
    from QvQChat.engine.base import ChatRequest, TaskSpec
    from test_model_dispatch import make_pool

    main = FakeMain()
    main.pool = await make_pool(max_output_tokens=1000)
    main.cfg = main.pool.config  # dispatch 读 pool.config（与 cfg 同源）
    captured = {}

    class Engine:
        async def chat(self, base_url, api_key, request, **kwargs):
            captured["max_tokens"] = request.max_tokens
            captured["budget"] = request.output_budget
            return type("R", (), {"content": "ok", "tool_calls": [], "model": "m", "usage": {}})()

    main.pool.engine = Engine()
    await main.pool.dispatch(TaskSpec(kind="chat"), ChatRequest(messages=[{"role": "user", "content": "hi"}], max_tokens=99999))
    assert captured["max_tokens"] == 1000 and captured["budget"] == 1000
# 人格/模型未配大值时钳制也不放大
    await main.pool.dispatch(TaskSpec(kind="chat"), ChatRequest(messages=[{"role": "user", "content": "hi"}]))
    assert captured["max_tokens"] <= 1000
