"""Dashboard 侧边栏视窗注册。"""

from types import SimpleNamespace

from QvQChat.dashboard.manager import DashboardManager

from fakes import FakeMain, FakeRouter


def test_view_registers_into_qvq_group_with_five_language_titles():
    main = FakeMain()
    main.sdk.router = FakeRouter()
    captured: dict = {}
    main.sdk.Dashboard = SimpleNamespace(
        register_view=lambda **kwargs: captured.update(kwargs),
        unregister_view=lambda *args, **kwargs: None,
    )
    DashboardManager(main).register()
    langs = {"zh", "zh-TW", "en", "ja", "ru"}
    assert captured["id"] == "QvQChat" and captured["iframe_url"] == "/QvQChat/view"
    assert captured["group"] == "qvq"
    assert captured["title"] == "QvQChat" and captured["title_en"] == "QvQChat"
    assert captured["group_title"] == "QvQ" and captured["group_title_en"] == "QvQ"
    assert set(captured["titles"]) == langs and set(captured["group_titles"]) == langs
    assert set(captured["titles"].values()) == {"QvQChat"}
    assert set(captured["group_titles"].values()) == {"QvQ"}
