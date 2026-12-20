import asyncio
import json
from types import SimpleNamespace

import pytest

from QvQChat.engine.base import ChatRequest, EngineError
from QvQChat.engine.openai import OpenAIEngine, _ThinkDeltaFilter


def _delta(content=None, tool_calls=None, reasoning=None):
    return SimpleNamespace(content=content, tool_calls=tool_calls, reasoning_content=reasoning)


def _chunk(delta=None, usage=None, model="m1", finish=None):
    choice = SimpleNamespace(delta=delta, finish_reason=finish)
    return SimpleNamespace(choices=[choice], usage=usage, model=model)


def _tool_delta(index, id=None, name=None, arguments=None):
    fn = SimpleNamespace(name=name, arguments=arguments)
    return SimpleNamespace(index=index, id=id, function=fn)


class FakeStream:
    def __init__(self, chunks):
        self._chunks = list(chunks)

    def __aiter__(self):
        self._iter = iter(self._chunks)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration

    async def close(self):
        pass


class FakeCompletions:
    def __init__(self, chunks):
        self._chunks = chunks
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        return FakeStream(self._chunks)


class FakeCompletionsFail:
    def __init__(self, status_error):
        self.calls = []
        self._error = status_error

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        raise self._error


class _FakeHttpResponse:
    def __init__(self, status):
        self.status_code = status
        self.headers = {}
        self.request = SimpleNamespace(method="POST", url="https://x/v1/chat/completions", headers={})
        self.history = []
        self.next_request = None
        self.is_closed = True
        self.is_stream_consumed = True


def _status_error(status):
    from openai import APIStatusError

    return APIStatusError("err", response=_FakeHttpResponse(status), body=None)


def _engine_with(chunks):
    engine = OpenAIEngine()
    completions = FakeCompletions(chunks)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    engine._clients[("", "")] = client
    return engine, completions


async def test_retry_exhaustion_keeps_the_rate_limit_status():
    from openai import RateLimitError

    error = RateLimitError("limited", response=_FakeHttpResponse(429), body=None)
    engine = OpenAIEngine()
    engine.retry_delays = ()
    completions = FakeCompletionsFail(error)
    engine._clients[("", "")] = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    with pytest.raises(EngineError) as failure:
        await engine.chat("", "", ChatRequest(messages=[]))
    assert failure.value.__cause__ is error
    assert failure.value.__cause__.status_code == 429


async def test_stream_continuation_stays_inside_the_remaining_budget():
    engine, completions = _engine_with([])
    calls = []
    async def create(**kwargs):
        calls.append(kwargs)
        return FakeStream([_chunk(delta=_delta(content="hello" if len(calls) == 1 else " world"), finish="length" if len(calls) == 1 else "stop")])
    completions.create = create
    response = await engine.chat("", "", ChatRequest(messages=[], max_tokens=16, output_budget=16), on_delta=lambda piece: None)
    assert response.content == "hello world"
    assert len(calls) == 2 and 0 < calls[1]["max_tokens"] < 16


async def test_stream_stops_when_the_output_budget_is_exhausted():
    engine, completions = _engine_with([_chunk(delta=_delta(content="hello"), finish="length")])
    response = await engine.chat("", "", ChatRequest(messages=[], max_tokens=1, output_budget=1), on_delta=lambda piece: None)
    assert response.content == "hello" and len(completions.calls) == 1


def test_think_filter_suppresses_block():
    flt = _ThinkDeltaFilter()
    assert flt.feed("你好<think>") == "你好"
    assert flt.feed("secret stuff") == ""
    assert flt.feed("</think>世界") == "世界"


def test_think_filter_split_tags():
    flt = _ThinkDeltaFilter()
    out = flt.feed("abc<th")
    out += flt.feed("ink>x</thi")
    out += flt.feed("nk>def")
    assert out == "abcdef"


@pytest.mark.asyncio
async def test_stream_chat_emits_deltas_and_tools():
    chunks = [
        _chunk(delta=_delta(content="你好")),
        _chunk(delta=_delta(content="<think>内部</think>！")),
        _chunk(
            delta=_delta(
                tool_calls=[
                    _tool_delta(0, id="call_1", name="list_dir"),
                    _tool_delta(1, id="call_2", name="run_command"),
                ]
            )
        ),
        _chunk(delta=_delta(tool_calls=[_tool_delta(0, arguments='{"path"'), _tool_delta(1, arguments='{"cmd"')]))
,
        _chunk(delta=_delta(tool_calls=[_tool_delta(0, arguments=': "/app"}'), _tool_delta(1, arguments=': "ls"}')])),
        _chunk(delta=_delta(), usage=SimpleNamespace(prompt_tokens=3, completion_tokens=5, total_tokens=8), finish="tool_calls"),
    ]
    engine, completions = _engine_with(chunks)
    deltas = []
    resp = await engine.chat(
        "", "", ChatRequest(messages=[{"role": "user", "content": "hi"}], model="m"),
        on_delta=deltas.append,
    )
    assert deltas == ["你好", "！"]
    assert resp.content == "你好！"
    assert [tc.name for tc in resp.tool_calls] == ["list_dir", "run_command"]
    assert resp.tool_calls[0].arguments == {"path": "/app"}
    assert resp.tool_calls[1].arguments == {"cmd": "ls"}
    assert resp.usage["total_tokens"] == 8
    assert completions.calls[0]["stream"] is True
    assert completions.calls[0]["stream_options"] == {"include_usage": True}


@pytest.mark.asyncio
async def test_stream_drops_stream_options_on_400():
    error = _status_error(400)

    engine = OpenAIEngine()
    completions = FakeCompletionsFail(error)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    engine._clients[("", "")] = client

    async def ok_create(**kwargs):
        if "stream_options" in kwargs:
            raise error
        return FakeStream([_chunk(delta=_delta(content="ok"), finish="stop")])

    completions.create = ok_create
    deltas = []
    resp = await engine.chat(
        "", "", ChatRequest(messages=[{"role": "user", "content": "hi"}], model="m"),
        on_delta=deltas.append,
    )
    assert resp.content == "ok"
    assert deltas == ["ok"]


@pytest.mark.asyncio
async def test_stream_reset_callback_invoked_on_image_fallback():
    error = _status_error(415)

    async def create(**kwargs):
        if any(isinstance(p, list) for m in kwargs["messages"] if isinstance(m.get("content"), list) for p in [m["content"]]) and kwargs.get("messages", [{}])[0].get("content") and isinstance(kwargs["messages"][0]["content"], list):
            raise error
        return FakeStream([_chunk(delta=_delta(content="ok"), finish="stop")])

    engine = OpenAIEngine()
    completions = SimpleNamespace(create=create)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    engine._clients[("", "")] = client

    resets = []
    deltas = []
    resp = await engine.chat(
        "", "",
        ChatRequest(
            messages=[{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,x"}}, {"type": "text", "text": "hi"}]}],
            model="m",
        ),
        on_delta=deltas.append,
        on_reset=lambda: resets.append(1),
    )
    assert resp.content == "ok"
    assert resets == [1]
    assert deltas == ["ok"]


@pytest.mark.asyncio
async def test_pool_passes_stream_callbacks():
    from QvQChat.engine.pool import ModelPool

    from fakes import FakeSDK, make_config

    pool = ModelPool(FakeSDK(), make_config(default_model="", model_failover=False))
    # 目录半区已拆到 catalog（M6-5）：实例级桩打在 catalog 上（dispatch 走 catalog 查模型）
    pool.catalog.providers = [
        {
            "id": "p1",
            "name": "P1",
            "base_url": "",
            "api_key": "",
            "models": [{"id": "m", "enabled": True}],
        }
    ]
    pool.catalog.list_providers = lambda: pool.catalog.providers
    pool.catalog.list_models = lambda: [
        {"id": "p1:m", "provider": "p1", "provider_name": "P1", "base_url": "", "api_key": "",
         "model": "m", "temperature": None, "max_tokens": None}
    ]

    completions = FakeCompletions([_chunk(delta=_delta(content="hi"), finish="stop")])
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    pool.engine._clients[("", "")] = client

    deltas = []
    resp = await pool.chat(
        ChatRequest(messages=[{"role": "user", "content": "x"}], model="p1:m"),
        on_delta=deltas.append,
        on_reset=lambda: None,
    )
    assert resp.content == "hi"
    assert deltas == ["hi"]


def test_think_filter_keeps_reasoning_and_flushes_unclosed():
    flt = _ThinkDeltaFilter()
    assert flt.feed("<think>很长") == ""
    assert flt.take_reasoning() == ""
    assert flt.feed("的思考内容，尚未闭合") == ""
    assert flt.take_reasoning() != ""
    leftover = flt.flush()
    assert leftover == ""
    reasoning = flt.take_reasoning()
    assert reasoning# 未闭合的思考不再被丢弃
    assert "的思考内容" in reasoning or "尚未闭合" in reasoning


def test_think_filter_reasoning_complete_when_closed():
    flt = _ThinkDeltaFilter()
    out = flt.feed("<think>秘密</think>正文")
    assert out == "正文"
    assert flt.take_reasoning() == "秘密"
    assert flt.take_reasoning() == ""


@pytest.mark.asyncio
async def test_stream_chat_forwards_reasoning_content_deltas():
    chunks = [
        _chunk(delta=_delta(content="答案", reasoning="推理过程")),
        _chunk(delta=_delta(reasoning="继续推理")),
    ]
    engine, _ = _engine_with(chunks)
    deltas, reasonings = [], []

    resp = await engine.chat(
        "",
        "",
        ChatRequest(messages=[{"role": "user", "content": "q"}], model="m1"),
        on_delta=deltas.append,
        on_reasoning=reasonings.append,
    )
    assert resp.content == "答案"
    assert deltas == ["答案"]
    assert "".join(reasonings) == "推理过程继续推理"


@pytest.mark.asyncio
async def test_stream_chat_flushes_unclosed_think_to_reasoning():
    chunks = [
        _chunk(delta=_delta(content="<think>思考中")),
        _chunk(delta=_delta(content="，继续思考"), finish="stop"),
    ]
    engine, _ = _engine_with(chunks)
    deltas, reasonings = [], []

    resp = await engine.chat(
        "",
        "",
        ChatRequest(messages=[{"role": "user", "content": "q"}], model="m1"),
        on_delta=deltas.append,
        on_reasoning=reasonings.append,
    )
    assert resp.content is None# 正文为空但思考完整可见
    assert deltas == []
    assert "".join(reasonings) == "思考中，继续思考"


# ---------- 字段容错 / 流式空正文自愈 / 空响应 failover ----------

def test_sanitize_messages_drops_bad_fields():
    from QvQChat.engine.openai import OpenAIEngine

    messages = [
        {"role": "user", "content": [{"type": "text", "text": "  "}, {"type": "text", "text": "在吗"}]},
        {"role": "assistant", "content": [{"type": "image_url", "image_url": {"url": ""}}]},
        {"role": "user", "content": "   "},
        {"role": "weird", "content": "x"},
        {"role": "user", "content": "正常"},
    ]
    out = OpenAIEngine.sanitize_messages(messages)
    assert len(out) == 3
    assert out[0]["content"] == [{"type": "text", "text": "在吗"}]
    assert out[1]["content"] == "（空）"
    assert out[2]["content"] == "正常"
# 空文本 user 被占位保留、坏 assistant 整条剔除、非法 role 剔除
    assert [m["role"] for m in out] == ["user", "user", "user"]
# 全部剔光的极端输入回退原样（宁可让 provider 报错也不发空请求）
    assert OpenAIEngine.sanitize_messages([{"role": "weird", "content": "x"}]) == [{"role": "weird", "content": "x"}]


@pytest.mark.asyncio
async def test_stream_empty_content_retries_with_bigger_budget():
    """思考模型把 max_tokens 全花在 reasoning、正文零产出（finish=length）：
    流式层自动放大 token 预算重跑一次，而不是把空串交回上层。"""
    first = [
        _chunk(delta=_delta(reasoning="思考很多很多")),
        _chunk(delta=_delta(), finish="length"),
    ]
    second = [
        _chunk(delta=_delta(content="这是正文")),
        _chunk(delta=_delta(), finish="stop"),
    ]
    engine, completions = _engine_with([])
    calls = []

    class SeqCompletions:
        async def create(self, **kwargs):
            calls.append(kwargs)
            return FakeStream(first if len(calls) == 1 else second)

    engine._clients[("", "")] = SimpleNamespace(chat=SimpleNamespace(completions=SeqCompletions()))
    deltas = []
    resp = await engine.chat(
        "", "", ChatRequest(messages=[{"role": "user", "content": "hi"}], model="m", max_tokens=2048),
        on_delta=deltas.append,
    )
    assert resp.content == "这是正文"
    assert len(calls) == 2
    assert calls[1]["max_tokens"] == 2048 * 4


def test_skip_reply_tag():
    from QvQChat import utils

    assert utils.is_skip_reply("[[不回复]]")
    assert utils.is_skip_reply("[[SKIP]]")
    assert utils.is_skip_reply(" [[不回复]] ")
    assert not utils.is_skip_reply("[[转发]] 正文")
    assert not utils.is_skip_reply("普通回复")
