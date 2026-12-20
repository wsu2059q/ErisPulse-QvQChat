import json

from QvQChat.chat.inbox_parts.media import MediaMixin
from QvQChat.tools_builtin import computer, erispulse
from QvQChat.tools_builtin import files as file_tools

from fakes import FakeMain, FakeSendChain, make_ctx


class FileImageEvent:
    def __init__(self, segments, records=None):
        self._segments = segments
        self._records = records or []
        self.calls = 0

    def get_message(self):
        return self._segments

    async def get_files(self, type="data"):
        self.calls += 1
        assert type == "path"
        return self._records


async def test_resolve_event_images_uses_framework_file_paths():
    main = FakeMain()
    file_id = "ep:" + "a" * 64
    event = FileImageEvent(
        [
            {"type": "image", "data": {"file_id": file_id}},
            {"type": "image", "data": {"url": "https://example.com/x.png"}},
        ],
        [
            {"segment_type": "image", "file_id": file_id, "name": "a.png", "path": "/tmp/a.png"},
            {"segment_type": "image", "path": "/tmp/x.png", "name": "x.png"},
        ],
    )
    urls = await MediaMixin._resolve_event_images(main, event)
    assert urls == ["/tmp/a.png", "https://example.com/x.png"]
    assert event.calls == 1


async def test_resolve_event_images_skips_files_for_direct_urls():
    main = FakeMain()
    event = FileImageEvent([{"type": "image", "data": {"url": "https://example.com/a.png"}}])
    assert await MediaMixin._resolve_event_images(main, event) == ["https://example.com/a.png"]
    assert event.calls == 0


async def test_ingest_event_files_preserves_file_id(tmp_path):
    main = FakeMain(file_workdir=str(tmp_path / "work"))
    source = tmp_path / "pic.png"
    source.write_bytes(b"png")
    file_id = "ep:" + "b" * 64

    class Event:
        files = [{"type": "image", "data": {"file_id": file_id}}]

        async def get_files(self, type="data"):
            return [{"segment_type": "image", "name": "pic.png", "file_id": file_id, "path": str(source)}]

    note = await MediaMixin._ingest_event_files(main, Event(), "test:group:9")
    assert "uploads/pic.png" in note
    assert f"file_id={file_id}" in note
    ctx = make_ctx(main, chat_key="test:group:9")
    assert (file_tools.sandbox_root(ctx) / "uploads" / "pic.png").read_bytes() == b"png"


async def test_view_image_accepts_sandbox_relative_path(tmp_path):
    main = FakeMain(file_workdir=str(tmp_path / "work"))
    ctx = make_ctx(main, chat_key="test:group:9")
    root = file_tools.sandbox_root(ctx)
    target = root / "uploads" / "sandbox_only_pic.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"png")
    out = json.loads(await computer.view_image(ctx, "uploads/sandbox_only_pic.png"))
    assert out["image_path"] == str(target.resolve())


async def test_send_message_stores_local_file_and_sends_ep(tmp_path):
    main = FakeMain(file_workdir=str(tmp_path / "work"))
    ctx = make_ctx(main, chat_key="test:group:9")
    await file_tools.write_file(ctx, "doc.txt", "hello")
    chain = FakeSendChain(sends=("Text", "File"))
    main.sdk.adapter.add("onebot11", chain, sends=("Text", "File"))
    stored = []
    ep = "ep:" + "c" * 64

    class FileManager:
        enabled = True

        async def store(self, **kwargs):
            stored.append(kwargs)
            return ep

    main.sdk.file = FileManager()
    await erispulse.send_message(
        ctx, platform="onebot11", target_type="user", target_id="1", file_path="doc.txt"
    )
    assert stored and stored[0]["type"] == "path" and stored[0]["name"] == "doc.txt"
    file_calls = [args for name, args, _ in chain.calls if name == "File"]
    assert file_calls and file_calls[0][0] == ep


async def test_send_message_file_falls_back_when_framework_disabled(tmp_path):
    main = FakeMain(file_workdir=str(tmp_path / "work"))
    ctx = make_ctx(main, chat_key="test:group:9")
    await file_tools.write_file(ctx, "doc.txt", "hello")
    chain = FakeSendChain(sends=("Text", "File"))
    main.sdk.adapter.add("onebot11", chain, sends=("Text", "File"))

    class FileManager:
        enabled = False

        async def store(self, **kwargs):
            raise AssertionError("disabled framework backend must not store")

    main.sdk.file = FileManager()
    await erispulse.send_message(
        ctx, platform="onebot11", target_type="user", target_id="1", file_path="doc.txt"
    )
    file_calls = [args for name, args, _ in chain.calls if name == "File"]
    assert file_calls and file_calls[0][0] == str(file_tools.sandbox_resolve(ctx, "doc.txt"))


async def test_send_message_file_id_passthrough():
    main = FakeMain()
    ctx = make_ctx(main, chat_key="test:group:9")
    chain = FakeSendChain(sends=("Text", "File"))
    main.sdk.adapter.add("onebot11", chain, sends=("Text", "File"))
    ep = "ep:" + "d" * 64
    await erispulse.send_message(
        ctx, platform="onebot11", target_type="user", target_id="1", file_id=ep
    )
    file_calls = [args for name, args, _ in chain.calls if name == "File"]
    assert file_calls == [(ep,)]
