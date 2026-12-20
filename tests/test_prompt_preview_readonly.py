"""提示词预览只使用本地数据，不修改状态或发起模型调用。"""

from copy import deepcopy
from unittest.mock import AsyncMock

from fakes import FakeMain, FakeRequest
from QvQChat.conversation.repository import CONV_PREFIX
from QvQChat.dashboard.manager import DashboardManager


async def test_preview_does_not_compact_embed_or_modify_storage(monkeypatch):
    main = FakeMain(context_budget_mode="tokens", default_context_length=1000, max_tokens=256, embedding_enabled=True)
    key = "p:private:1"
    await main.sdk.storage.aset(CONV_PREFIX + key, {"contexts": [{"role": "user", "content": "long history " * 300}], "facts": []})
    await main.sdk.storage.aset("QvQChat:kb", {"doc": {"id": "doc", "title": "local", "content": "调试 预览 local data", "triggers": ["预览"], "cooldown_min": 0}})
    await main.sdk.storage.aset("QvQChat:todo:" + key, [{"id": "old", "content": "completed", "status": "completed", "updated": 1}])
    compact = AsyncMock(side_effect=AssertionError("compaction is forbidden"))
    monkeypatch.setattr(main.sessions, "compact_if_needed", compact)
    model = AsyncMock(side_effect=AssertionError("model calls are forbidden"))
    monkeypatch.setattr(main.pool, "dispatch", model)
    before = deepcopy(main.sdk.storage._data)
    data = await DashboardManager(main).prompt_preview(FakeRequest(query={"chat_key": key}))
    assert "system" in data
    assert main.sdk.storage._data == before
    compact.assert_not_called()
    model.assert_not_called()
