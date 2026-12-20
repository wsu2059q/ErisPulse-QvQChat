from __future__ import annotations

import pytest

import QvQChat.core as core


def test_every_exported_name_exists() -> None:
    missing = [name for name in core.__all__ if not hasattr(core, name)]
    assert missing == []


def test_exports_are_unique() -> None:
    assert len(core.__all__) == len(set(core.__all__))


def test_public_contract_is_importable_from_the_package() -> None:
    from QvQChat.core import Extension, ExtensionManifest, ExtensionRegistry, HookPoint, Permission, ToolSpec

    assert issubclass(Extension, object)
    assert [item.value for item in HookPoint][:2] == ["message.inbound", "run.gate"]
    assert Permission.TOOLS_REGISTER.value == "tools.register"
    assert callable(ExtensionManifest.from_dict)
    assert callable(ExtensionRegistry)
    assert ToolSpec(name="x", description="", parameters={}).name == "x"


def test_kernel_does_not_import_sdk_singletons() -> None:
    import sys

    offenders = []
    for name, module in sorted(sys.modules.items()):
        if not name.startswith("QvQChat.core"):
            continue
        source = getattr(module, "__file__", "") or ""
        if not source:
            continue
        with open(source, encoding="utf-8") as handle:
            text = handle.read()
        if "from ErisPulse import sdk" in text or "import sdk" in text:
            offenders.append(name)
    assert offenders == []


def test_api_version_matches_supported_manifest() -> None:
    manifest = core.ExtensionManifest.from_dict({"id": "x", "name": "X", "version": "1.0.0"})

    assert manifest.api_version == core.constants.HARNESS_API_MAJOR
    manifest.check_api_support()
    future = core.ExtensionManifest(
        id="x", name="X", version="1.0.0", api_version=core.constants.HARNESS_API_MAJOR + 1
    )
    with pytest.raises(core.ApiVersionError):
        future.check_api_support()
