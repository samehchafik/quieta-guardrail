from __future__ import annotations

import pytest

from quieta_guardrail._platform import Platform
from quieta_guardrail.manifest import ManifestError, resolve_artifact

MANIFEST = {
    "name": "Quieta-Server",
    "builds": [
        {
            "platform": "macos",
            "architecture": "arm",
            "version": "2.1.10",
            "url": "https://download.quieta.ai/mcp/quieta-server-2.1.10-macos-arm64.pkg",
            "kind": "pkg",
            "size": 127000000,
        },
        {
            "platform": "macos",
            "architecture": "arm",
            "version": "2.1.11",
            "url": "https://download.quieta.ai/mcp/quieta-server-2.1.11-macos-arm64.pkg",
            "kind": "pkg",
            "size": 127505964,
        },
        {
            "platform": "linux",
            "architecture": "x64",
            "version": "2.1.11",
            "url": "https://download.quieta.ai/mcp/quieta-server-2.1.11-linux-x64.tar.gz",
            "kind": "tar.gz",
            "size": 1082059444,
        },
    ],
}


def test_latest_picks_highest_version():
    # deux builds macos/arm : latest doit choisir 2.1.11, pas 2.1.10
    art = resolve_artifact(MANIFEST, platform=Platform("macos", "arm"), version="latest")
    assert art.name == "Quieta-Server"
    assert art.version == "2.1.11"
    assert art.kind == "pkg"
    assert art.filename == "quieta-server-2.1.11-macos-arm64.pkg"
    assert art.size == 127505964


def test_resolve_pinned_older_version():
    art = resolve_artifact(MANIFEST, platform=Platform("macos", "arm"), version="2.1.10")
    assert art.version == "2.1.10"


def test_resolve_linux_x64():
    art = resolve_artifact(MANIFEST, platform=Platform("linux", "x64"), version="2.1.11")
    assert art.kind == "tar.gz"
    assert art.filename.endswith("linux-x64.tar.gz")


def test_missing_platform_raises():
    # windows pas encore publié
    with pytest.raises(ManifestError):
        resolve_artifact(MANIFEST, platform=Platform("windows", "x64"))


def test_missing_version_raises():
    with pytest.raises(ManifestError):
        resolve_artifact(MANIFEST, platform=Platform("macos", "arm"), version="9.9.9")
