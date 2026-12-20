"""报告类回合（定时任务/主动发言）不打包成转发卡；会话对话仍按工具轮次打包。"""
import asyncio
from types import SimpleNamespace

from QvQChat.Main import Main
from fakes import FakeChatEvent
from test_aggregate import make_main

KEY = "onebot11:group:1"


def _bind_run_prompt(main):
    for name in ("run_prompt", "record_usage", "_inbox_notice"):
        setattr(main, name, getattr(Main, name).__get__(main))
    return main


async def _capture_send(main, origin):
    sent = {}

    async def fake_send(platform, detail_type, target_id, segments, from_tools=False, chat_key=""):
        sent["from_tools"] = from_tools

    main.delivery.send_segments = fake_send

    class Runner:
        async def run(self, **kwargs):
            return SimpleNamespace(text="探针报告：全部在线", usage={}, tool_trace=[{"tool": "run_command", "output": "ok"}], rounds=[])

    main.runner = Runner()
    ev = FakeChatEvent(text="", group=True, group_id="1")
    main.sdk.adapter.add("onebot11", type("A", (), {"Send": None})(), sends=())
    # run_prompt 需要 platform 解析；用真实 chat 键直接调用
    await main.run_prompt(KEY, "健康检查", origin=origin, send=True, persist=False)
    return sent.get("from_tools")


async def test_task_report_not_packaged_as_forward():
    main = _bind_run_prompt(make_main(aggregate_window=0.01))
    assert await _capture_send(main, "task") is False


async def test_proactive_report_not_packaged_as_forward():
    main = _bind_run_prompt(make_main(aggregate_window=0.01))
    assert await _capture_send(main, "proactive") is False


async def test_chat_origin_with_tools_still_packaged():
    main = _bind_run_prompt(make_main(aggregate_window=0.01))
    assert await _capture_send(main, "chat") is True
