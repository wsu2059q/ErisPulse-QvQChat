from __future__ import annotations

from QvQChat.core.contributions import ToolSpec
from QvQChat.core.permissions import Permission
from QvQChat.core.tools import ToolCatalog


def tool(name: str, permissions: frozenset[Permission] | None = None) -> ToolSpec:
    return ToolSpec(name=name, description="", parameters={}, permissions=permissions or frozenset())


def test_publish_occupies_names_and_unpublish_releases_them() -> None:
    catalog = ToolCatalog()

    result = catalog.publish("first", [tool("a"), tool("b")])

    assert result.published == ("a", "b") and result.withheld == {}
    assert catalog.holder("a") == "first" and catalog.holder("zzz") == ""
    assert catalog.owners() == ("first",)
    assert catalog.record("a") is not None and catalog.record("a").available  # type: ignore[union-attr]
    assert catalog.record("zzz") is None

    assert catalog.unpublish("first") == 2
    assert catalog.unpublish("first") == 0
    assert catalog.record("a") is None
    assert catalog.records() == []


def test_later_publisher_with_same_name_is_withheld_and_recorded() -> None:
    catalog = ToolCatalog()
    catalog.publish("first", [tool("send")])

    result = catalog.publish("second", [tool("send"), tool("other")])

    assert result.published == ("other",)
    assert result.withheld == {"send": "name_conflict:first"}
    assert catalog.holder("send") == "first"
    assert catalog.withheld() == {"second": {"send": "name_conflict:first"}}
    withheld = [item for item in catalog.records() if not item.available]
    assert [(item.owner, item.spec.name) for item in withheld] == [("second", "send")]


def test_withheld_tools_are_excluded_from_available_records() -> None:
    catalog = ToolCatalog()
    catalog.publish("a", [tool("x")])
    catalog.publish("b", [tool("x"), tool("y")])

    available = catalog.records(available_only=True)

    assert [(item.owner, item.spec.name) for item in available] == [("a", "x"), ("b", "y")]


def test_duplicate_names_within_one_publish_keep_the_first() -> None:
    catalog = ToolCatalog()

    result = catalog.publish("a", [tool("x"), tool("x"), tool("y")])

    assert result.published == ("x", "y")
    assert result.withheld == {"x": "duplicate"}


def test_tools_needing_ungranted_permissions_are_withheld() -> None:
    catalog = ToolCatalog()
    needs = frozenset({Permission.SHELL_EXEC, Permission.NETWORK})

    result = catalog.publish(
        "a",
        [tool("run", needs), tool("fetch", frozenset({Permission.NETWORK})), tool("safe")],
        granted={Permission.NETWORK},
    )

    assert result.published == ("fetch", "safe")
    assert result.withheld == {"run": "permission:shell.exec"}


def test_republish_replaces_the_whole_set_without_stale_entries() -> None:
    catalog = ToolCatalog()
    catalog.publish("a", [tool("old1"), tool("old2"), tool("keep")])

    result = catalog.publish("a", [tool("keep"), tool("new")])

    assert result.published == ("keep", "new")
    assert [(item.owner, item.spec.name) for item in catalog.records()] == [("a", "keep"), ("a", "new")]
    assert catalog.holder("old1") == ""


def test_released_name_becomes_available_to_its_former_withholder_only_after_republish() -> None:
    catalog = ToolCatalog()
    catalog.publish("a", [tool("x")])
    catalog.publish("b", [tool("x")])

    catalog.unpublish("a")

    assert catalog.holder("x") == ""
    catalog.publish("b", [tool("x")])
    assert catalog.holder("x") == "b"
    assert catalog.withheld() == {}


def test_records_keep_publish_order_of_owners_and_submission_order_within_owner() -> None:
    catalog = ToolCatalog()
    catalog.publish("zeta", [tool("z1"), tool("z2")])
    catalog.publish("alpha", [tool("a1")])

    names = [item.spec.name for item in catalog.records()]

    assert names == ["z1", "z2", "a1"]
    assert catalog.owners() == ("zeta", "alpha")


def test_clear_resets_catalog() -> None:
    catalog = ToolCatalog()
    catalog.publish("a", [tool("x")])
    catalog.publish("b", [tool("x")])

    catalog.clear()

    assert catalog.records() == [] and catalog.owners() == () and catalog.withheld() == {} and catalog.holder("x") == ""
