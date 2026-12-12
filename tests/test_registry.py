"""Registry lookups must fail closed on ambiguous or inconsistent responses."""

import io
import json
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from scripts.registry import Image, Registry, candidate, checksum


def registry_fixture(arches: tuple[str, ...] = ("amd64", "arm64")) -> Registry:
    registry = Registry.__new__(Registry)
    data = {}

    def add(kind: str, payload: dict) -> str:
        raw = json.dumps(payload).encode()
        digest = checksum(raw)
        data[kind, digest] = raw
        return digest

    manifests = []
    for arch in arches:
        platform = {"architecture": arch, "os": "linux"}
        labels = {"org.opencontainers.image.revision": "test"}
        config = add("blobs", {**platform, "config": {"Labels": labels}})
        digest = add("manifests", {"config": {"digest": config}})
        manifests.append({"platform": platform, "digest": digest})
    data["manifests", "v1.2.9"] = json.dumps({"manifests": manifests}).encode()
    registry.fetch = lambda kind, ref: data[kind, ref]
    return registry


def test_reuse_verified_platforms() -> None:
    registry = registry_fixture()
    image = candidate(registry, "v1.2.9", "test")
    assert isinstance(image, Image)
    assert set(image.platforms) == {"amd64", "arm64"}
    with pytest.raises(ValueError, match="another revision"):
        candidate(registry, "v1.2.9", "different")


@pytest.mark.parametrize("arches", [("amd64",), ("arm64", "arm64"), ("amd64", "386")])
def test_bad_index(arches: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        candidate(registry_fixture(arches), "v1.2.9", "test")


def test_tampered_config() -> None:
    registry = registry_fixture()
    fetch = registry.fetch
    registry.fetch = lambda kind, ref: b"{}" if kind == "blobs" else fetch(kind, ref)
    with pytest.raises(ValueError, match="digest mismatch"):
        registry.resolve("v1.2.9")


@pytest.mark.parametrize(
    ("status", "code"),
    [(404, "MANIFEST_UNKNOWN"), (404, "NAME_UNKNOWN"), (403, "DENIED"), (503, "UNAVAILABLE")],
)
def test_build_only_on_confirmed_absence(status: int, code: str) -> None:
    registry = registry_fixture()
    body = io.BytesIO(json.dumps({"errors": [{"code": code}]}).encode())
    registry.fetch = Mock(side_effect=HTTPError("test", status, "", {}, body))
    if code == "MANIFEST_UNKNOWN":
        assert registry.resolve("v1.2.9") is None
    else:
        with pytest.raises(HTTPError):
            registry.resolve("v1.2.9")
