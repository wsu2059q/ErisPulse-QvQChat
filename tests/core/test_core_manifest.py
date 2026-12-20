from __future__ import annotations

import pytest

from QvQChat.core import constants
from QvQChat.core.errors import ApiVersionError, ManifestError
from QvQChat.core.manifest import ExtensionManifest
from QvQChat.core.permissions import Permission

VALID = {"id": "weather", "name": "Weather", "version": "1.0.0"}


def test_minimal_manifest_defaults() -> None:
    manifest = ExtensionManifest.from_dict(VALID)

    assert manifest.id == "weather"
    assert manifest.name == "Weather"
    assert manifest.version == "1.0.0"
    assert manifest.api_version == constants.HARNESS_API_MAJOR
    assert manifest.permissions == frozenset()
    assert manifest.requires_modules == ()
    assert manifest.first_party is False
    manifest.check_api_support()


def test_full_manifest_round_trip() -> None:
    data = {
        **VALID,
        "api_version": "1.2",
        "description": " 查天气 ",
        "author": "someone",
        "homepage": "https://example.com",
        "permissions": ["message.send", "MESSAGE.SEND", "tools.register"],
        "requires_modules": ["Takumi", " "],
    }

    manifest = ExtensionManifest.from_dict(data)

    assert manifest.api_version == 1
    assert manifest.description == "查天气"
    assert manifest.permissions == frozenset({Permission.MESSAGE_SEND, Permission.TOOLS_REGISTER})
    assert manifest.requires_modules == ("Takumi",)
    exported = manifest.to_dict()
    assert ExtensionManifest.from_dict(exported) == manifest
    assert exported["permissions"] == sorted(item.value for item in manifest.permissions)


@pytest.mark.parametrize(
    "patch, message",
    [
        ({"id": "Weather"}, "invalid manifest id"),
        ({"id": "a_"}, "invalid manifest id"),
        ({"id": "a..b"}, "invalid manifest id"),
        ({"id": "aB"}, "invalid manifest id"),
        ({"id": "-lead"}, "invalid manifest id"),
        ({"id": ""}, "manifest id length"),
        ({"id": "x" * (constants.EXTENSION_ID_MAX_LENGTH + 1)}, "manifest id length"),
        ({"id": 7}, "manifest id must be a string"),
        ({"name": ""}, "manifest name must be a non-empty string"),
        ({"name": "n" * (constants.EXTENSION_NAME_MAX_LENGTH + 1)}, "manifest name exceeds"),
        ({"version": ""}, "invalid manifest version"),
        ({"version": "one"}, "invalid manifest version"),
        ({"version": "1.0.0.1.2"}, "invalid manifest version"),
        ({"description": 3}, "manifest description must be a string"),
        ({"permissons": ["ui"]}, "unknown manifest fields: permissons"),
        ({"permissions": "ui"}, "permissions must be a list"),
        ({"permissions": ["shell.excec"]}, "unknown permission"),
        ({"requires_modules": "Takumi"}, "requires_modules must be a list"),
        ({"api_version": "one"}, "invalid api_version"),
        ({"api_version": True}, "invalid api_version"),
        ({"api_version": None}, "invalid api_version"),
    ],
)
def test_invalid_manifest_fields(patch: dict, message: str) -> None:
    with pytest.raises(ManifestError, match=message):
        ExtensionManifest.from_dict({**VALID, **patch})


def test_non_mapping_manifest_is_rejected() -> None:
    with pytest.raises(ManifestError, match="manifest must be a mapping"):
        ExtensionManifest.from_dict(["weather"])  # type: ignore[arg-type]


def test_third_party_cannot_claim_first_party_prefix() -> None:
    with pytest.raises(ManifestError, match="is reserved"):
        ExtensionManifest.from_dict({**VALID, "id": "qvq.tools.todo"})

    manifest = ExtensionManifest.from_dict({**VALID, "id": "qvq.tools.todo"}, first_party=True)

    assert manifest.first_party is True


@pytest.mark.parametrize("version", ["1", 1, "1.0.0", 2, "2.0"])
def test_api_version_mismatch_is_rejected(version: object) -> None:
    manifest = ExtensionManifest.from_dict({**VALID, "api_version": version})
    assert manifest.api_version == int(str(version).split(".", 1)[0])

    if manifest.api_version == constants.HARNESS_API_MAJOR:
        manifest.check_api_support()
        return
    with pytest.raises(ApiVersionError) as caught:
        manifest.check_api_support()
    assert caught.value.extension_id == manifest.id
