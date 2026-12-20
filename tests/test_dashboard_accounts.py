"""Dashboard 的渠道与账户接口。"""
from __future__ import annotations

from QvQChat.dashboard.manager import DashboardManager

from fakes import FakeMain


class _Request:
    query_params: dict[str, str] = {}

    async def json(self):
        return {}


async def test_accounts_get_returns_overview_without_session_rows():
    resp = await DashboardManager(FakeMain()).accounts_get(_Request())

    assert set(resp) == {"accounts", "identity_map", "identity_suggestions"}
    assert set(resp["accounts"]) >= {"adapters", "accounts", "display_names"}
    assert resp["identity_map"] == {} or isinstance(resp["identity_map"], dict)
    assert isinstance(resp["identity_suggestions"], list)
