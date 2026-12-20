"""界面文本翻译接口：模型调用、内容摘要缓存、开关与语言白名单。"""

import json

from QvQChat.dashboard.manager import DashboardManager
from QvQChat.engine.base import ChatResponse

from fakes import FakeRequest, make_console_host, wire_dashboard

TOKEN = "translate"


class EchoPool:
    """翻译模型替身：把每个值加上前缀，键保持原样。"""

    def __init__(self):
        self.requests = []

    async def chat(self, request):
        self.requests.append(request)
        payload = json.loads(request.messages[-1]["content"])
        return ChatResponse(
            content=json.dumps({key: f"译:{value}" for key, value in payload.items()}, ensure_ascii=False),
            model="echo",
        )


async def make_routes():
    main = make_console_host(view_token=TOKEN)
    await main.extensions.start()
    pool = EchoPool()
    main.pool = pool
    return wire_dashboard(DashboardManager(main)), main, pool


def call(routes, body):
    return routes[("POST", "/QvQChat/api/qvq/translate")](FakeRequest(bearer=TOKEN, body=body))


async def test_translation_failure_is_not_cached_as_original_text():
    routes, main, pool = await make_routes()
    body = {"lang": "zh-CN", "items": [{"id": "a", "text": "Hello"}]}
    manager = DashboardManager(main)
    calls = []
    async def batch(language, items):
        calls.append(items)
        return {} if len(calls) == 1 else {key: "你好" for key in items}
    manager._translate_batch = batch
    first = await manager.translate_items(FakeRequest(body=body))
    second = await manager.translate_items(FakeRequest(body=body))
    assert first["translations"]["a"] == "Hello"
    assert second["translations"]["a"] == "你好"
    assert len(calls) == 2


async def test_translate_caches_and_respects_toggle():
    routes, main, pool = await make_routes()
    body = {"lang": "zh-CN", "items": [{"id": "a", "text": "Hello"}, {"id": "b", "text": "World"}]}

    first = await call(routes, body)
    assert first["ok"] is True
    assert first["translations"]["a"] == "译:Hello"
    assert first["translations"]["b"] == "译:World"
    assert len(pool.requests) == 1

    second = await call(routes, body)
    assert second["translations"]["a"] == "译:Hello"
    assert len(pool.requests) == 1, "未变化的文本应命中缓存"

    changed = await call(routes, {"lang": "zh-CN", "items": [{"id": "a", "text": "Hello!"}]})
    assert changed["translations"]["a"] == "译:Hello!"
    assert len(pool.requests) == 2, "内容变化后应重新翻译"

    main.cfg.ui_auto_translate = False
    disabled = await call(routes, body)
    assert disabled["enabled"] is False
    assert disabled["translations"]["a"] == "Hello"

    main.cfg.ui_auto_translate = True
    english = await call(routes, {"lang": "en", "items": [{"id": "a", "text": "Hello"}]})
    assert english["translations"]["a"] == "Hello"
