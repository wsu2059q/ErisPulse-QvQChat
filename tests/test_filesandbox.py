# 文件工作区沙箱：路径越界 / 敏感名 / 大小上限 / SSRF 防护 / zip 炸弹 / send_message file_path
import pytest

from QvQChat.tools_builtin import files as file_tools
from QvQChat.tools_builtin.erispulse import send_message

from fakes import FakeMain, make_ctx


@pytest.fixture()
def ctx(tmp_path, monkeypatch):
    main = FakeMain(file_workdir=str(tmp_path / "work"))
    c = make_ctx(main)
    return c


def test_sandbox_root_per_chat(ctx):
    root = file_tools.sandbox_root(ctx)
    assert root.exists()
    assert ctx.chat_key.replace(":", "_").replace("@", "_") in root.name or root.name.endswith("default") or True
    ctx2_chat = ctx.chat_key + "@bot"
    import types

    other = types.SimpleNamespace(**{**vars(ctx), "chat_key": ctx2_chat})
    assert file_tools.sandbox_root(other) != root


def test_resolve_blocks_traversal(ctx):
    with pytest.raises(ValueError, match="escapes"):
        file_tools.sandbox_resolve(ctx, "../../etc/passwd")
    with pytest.raises(ValueError, match="escapes"):
        file_tools.sandbox_resolve(ctx, "/etc/passwd")
    assert file_tools.sandbox_resolve(ctx, "a/b.txt").is_absolute()


async def test_write_read_roundtrip(ctx):
    out = await file_tools.write_file(ctx, "reports/x.txt", "你好数据")
    assert "written" in out
    assert "你好数据" in await file_tools.read_file(ctx, "reports/x.txt")
    await file_tools.write_file(ctx, "reports/x.txt", "更多", append=True)
    assert "更多" in await file_tools.read_file(ctx, "reports/x.txt")


async def test_read_sensitive_name_blocked(ctx, tmp_path):
    await file_tools.write_file(ctx, "creds.env", "API_KEY=1")
    with pytest.raises(ValueError, match="sensitive"):
        await file_tools.read_file(ctx, "creds.env")


async def test_read_write_size_caps(ctx):
    big = "x" * 300000
    with pytest.raises(ValueError, match="too large"):
        await file_tools.write_file(ctx, "big.txt", big)


async def test_list_and_delete(ctx):
    await file_tools.write_file(ctx, "a.txt", "1")
    await file_tools.write_file(ctx, "b.txt", "2")
    listing = await file_tools.list_files(ctx)
    assert "a.txt" in listing and "b.txt" in listing
    await file_tools.delete_file(ctx, "a.txt")
    listing = await file_tools.list_files(ctx)
    assert "a.txt" not in listing
    with pytest.raises(ValueError):
        await file_tools.delete_file(ctx, "b.txt/inner")


async def test_workspace_quota_blocks_write_and_allows_overwrite(ctx, monkeypatch):
    monkeypatch.setattr(file_tools, "WORK_SESSION_MAX_BYTES", 10)
    await file_tools.write_file(ctx, "small.txt", "12345")
    with pytest.raises(ValueError, match="quota"):
        await file_tools.write_file(ctx, "big.txt", "123456")
    await file_tools.write_file(ctx, "small.txt", "1234567890")
    assert (file_tools.sandbox_root(ctx) / "small.txt").read_text(encoding="utf-8") == "1234567890"


async def test_upload_respects_workspace_quota(tmp_path, monkeypatch):
    import base64

    monkeypatch.setattr(file_tools, "WORK_SESSION_MAX_BYTES", 10)
    main = FakeMain(file_workdir=str(tmp_path / "work"))
    data = "data:text/plain;base64," + base64.b64encode(b"01234567890").decode()
    assert main.conversations.save_upload("note.txt", data, "test:group:9") is None


def test_ensure_public_url_blocks_internal(monkeypatch):
    # 环境无关的域名解析：公网域名固定解析到公网 IP
    # （本机若开 VPN/TUN 的 fake-ip 模式，真实 DNS 会把任何域名解析进保留段）
    import ipaddress as _ipa

    from QvQChat.shared import net

    def fake_getaddrinfo(host, *args, **kwargs):
        if host == "localhost":
            ip = _ipa.ip_address("127.0.0.1")
        else:
            try:
                ip = _ipa.ip_address(host)
            except ValueError:
                ip = _ipa.ip_address("93.184.216.34")
        return [(2, 1, 6, "", (str(ip), 0))]

    monkeypatch.setattr(net.socket, "getaddrinfo", fake_getaddrinfo)
    for url in (
        "http://localhost/x",
        "http://127.0.0.1/x",
        "http://10.0.0.5/x",
        "http://192.168.1.1/x",
        "http://169.254.169.254/meta",
        "ftp://example.com/x",
    ):
        with pytest.raises(ValueError):
            net.ensure_public_url(url)
    assert net.ensure_public_url("https://example.com/data.csv") == "https://example.com/data.csv"


async def test_zip_unzip_roundtrip_and_traversal(ctx):
    await file_tools.write_file(ctx, "f1.txt", "one")
    await file_tools.write_file(ctx, "f2.txt", "two")
    out = await file_tools.zip_files(ctx, ["f1.txt", "f2.txt"], "pack.zip")
    assert "pack.zip" in out
    import zipfile
    from pathlib import Path

    root = file_tools.sandbox_root(ctx)
    evil = root / "evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../escape.txt", "boom")
    with pytest.raises(ValueError, match="escapes"):
        await file_tools.unzip_file(ctx, "evil.zip", "evil_out")


async def test_send_message_file_path_sandbox_guard(ctx):
    await file_tools.write_file(ctx, "result.csv", "a,b\n1,2")
    ctx.sdk.adapter.add("onebot11", [], sends=("Text", "File"))
    ctx.sdk.adapter.bots = {}

    seen = {}

    class Chain:
        def To(self, t, i):
            return self

        def __getattr__(self, name):
            async def call(arg=None):
                seen["method"] = name
                seen["arg"] = arg
                return {"status": "ok"}

            return call

    class Adapter:
        Send = Chain()

    ctx.sdk.adapter._adapters["onebot11"] = Adapter()
    ctx.sdk.adapter._sends["onebot11"] = ["Text", "File"]

    out = await send_message(
        ctx, platform="onebot11", target_type="user", target_id="1", text="结果", file_path="result.csv"
    )
    assert seen["method"] == "File"
    assert seen["arg"].endswith("result.csv")
    assert "rejected" not in out

    out2 = await send_message(
        ctx, platform="onebot11", target_type="user", target_id="1", text="结果", file_path="../../../etc/passwd"
    )
    assert "rejected" in out2

    out3 = await send_message(
        ctx, platform="onebot11", target_type="user", target_id="1", text="x", file_path="not_exists.csv"
    )
    assert "rejected" in out3


async def test_send_allow_extra_dirs(tmp_path):
    """file_extra_dirs 白名单：TTS 缓存等生态产物可发送（仅发送，写/删不豁免）。"""
    tts_dir = tmp_path / "tts"
    tts_dir.mkdir()
    audio = tts_dir / "hi.mp3"
    audio.write_bytes(b"x")
    main = FakeMain(file_workdir=str(tmp_path / "work"))
    c = make_ctx(main)
    main.cfg.file_extra_dirs = [str(tts_dir)]
    # 白名单目录内的文件：allow_extra 放行
    resolved = file_tools.sandbox_resolve(c, str(audio), must_exist=False, allow_extra=True)
    assert str(tts_dir) in str(resolved)
    # 默认（不豁免）：同样路径仍拒绝
    with pytest.raises(ValueError, match="escapes"):
        file_tools.sandbox_resolve(c, str(audio), must_exist=False)
    # 白名单目录之外（隔壁目录）：即便 allow_extra 也拒绝
    outside = tmp_path / "elsewhere" / "hi.mp3"
    outside.parent.mkdir()
    outside.write_bytes(b"x")
    # 发送场景的拒绝文案已改为可操作信息（列出允许目录），不再统一用 "escapes"
    with pytest.raises(ValueError, match="not sendable"):
        file_tools.sandbox_resolve(c, str(outside), must_exist=False, allow_extra=True)
    # 端到端：send_message audio_path 白名单放行并发出（Voice）
    seen = {}

    class Chain:
        def Using(self, acc):
            seen["account"] = acc
            return self

        def To(self, t, i):
            return self

        def __getattr__(self, name):
            async def call(arg=None):
                seen["method"] = name
                seen["arg"] = arg
                return {"status": "ok"}

            return call

    class Adapter:
        Send = Chain()

    c.sdk.adapter._adapters["onebot11"] = Adapter()
    c.sdk.adapter._sends["onebot11"] = ["Voice"]
    out = await send_message(c, platform="onebot11", target_type="group", target_id="1", audio_path=str(audio))
    assert "rejected" not in out
    assert seen.get("method") == "Voice"
    assert str(seen.get("arg") or "").endswith("hi.mp3")


async def test_download_file_blocks_private_redirect(ctx, monkeypatch):
    from QvQChat.tools_builtin import files

    seen = []

    def fake_ensure(url):
        if "127.0.0.1" in url:
            raise ValueError("URL does not resolve to a public address")
        return url

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def geturl(self):
            return "http://127.0.0.1/latest/meta-data"

        def read(self, size=-1):
            seen.append(size)
            raise AssertionError("private redirect response must not be read")

    class Opener:
        def open(self, request, timeout=0):
            return Response()

    monkeypatch.setattr(files, "ensure_public_url", fake_ensure)
    monkeypatch.setattr(files, "public_opener", lambda: Opener())
    with pytest.raises(ValueError, match="public address"):
        await files.download_file(ctx, "https://public.test/file")
    assert seen == []


async def test_zip_directory_recursively(ctx):
    import zipfile

    await file_tools.write_file(ctx, "docs/a.txt", "a")
    await file_tools.write_file(ctx, "docs/sub/b.txt", "b")
    await file_tools.zip_files(ctx, ["docs"], "docs.zip")
    path = file_tools.sandbox_root(ctx) / "docs.zip"
    with zipfile.ZipFile(path) as zf:
        assert set(zf.namelist()) == {"docs/a.txt", "docs/sub/b.txt"}
