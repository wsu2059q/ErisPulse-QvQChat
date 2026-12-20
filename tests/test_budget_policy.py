"""低 token 策略合成与配置边界。"""

import pytest

from fakes import FakeMain
from QvQChat.conversation.policy import BudgetPolicy, set_policy


async def test_budget_source_and_continuity_preset_are_explicit():
    main = FakeMain(budget_mode=True, budget_profile="continuous")
    policy = await BudgetPolicy.resolve(main.sdk, main.cfg, "p:private:1")
    assert policy.enabled and policy.source == "global"
    assert policy.has("cheap_models")
    assert not policy.has("skip_profile") and not policy.has("trim_history")
    assert policy.to_dict()["preset"] == "continuous"


async def test_session_custom_behaviors_override_the_global_preset():
    main = FakeMain(budget_mode=True)
    key = "p:private:1"
    await set_policy(main.sdk, key, low_token=True, budget_profile="custom", budget_behaviors=["queue_conflicts"], budget_output_tokens=123)
    policy = await BudgetPolicy.resolve(main.sdk, main.cfg, key)
    assert policy.source == "session" and policy.behaviors == {"queue_conflicts"}
    assert not policy.has("cheap_models") and policy.output_tokens == 123


async def test_inactive_policy_does_not_enable_any_behavior():
    main = FakeMain()
    policy = await BudgetPolicy.resolve(main.sdk, main.cfg, "p:private:1")
    assert policy.source == "off" and not policy.has("cheap_models")
    assert policy.to_dict()["behaviors"] == []


async def test_explicit_off_disables_global_and_automatic_budget():
    main = FakeMain(budget_mode=True, budget_auto_on_limit=True, daily_token_limit=1)
    key = "p:private:1"
    await set_policy(main.sdk, key, budget_override="off")
    policy = await BudgetPolicy.resolve(main.sdk, main.cfg, key)
    assert not policy.enabled and policy.source == "session_off"
    await set_policy(main.sdk, key, low_token=True)
    assert (await BudgetPolicy.resolve(main.sdk, main.cfg, key)).enabled


async def test_invalid_policy_updates_do_not_write_storage():
    main = FakeMain()
    key = "p:private:1"
    for body in ({"budget_profile": "invalid"}, {"budget_behaviors": ["unsafe"]}, {"budget_history_tokens": -1}):
        with pytest.raises(ValueError):
            await set_policy(main.sdk, key, **body)
    assert await main.sdk.storage.aget("QvQChat:chatcfg:" + key, None) is None
