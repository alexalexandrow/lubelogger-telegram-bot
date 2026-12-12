"""Resolve a public GHCR release without trusting tag names or mutable aliases."""

import hashlib
import json
import re
import sys
from dataclasses import dataclass
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from scripts.release_notes import stable_version

ARCHES = ("amd64", "arm64")
ACCEPT = ", ".join(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    ]
)


@dataclass(frozen=True)
class Image:
    index: str
    platforms: dict[str, str]
    revision: str
    version: str | None


def checksum(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


class Registry:
    def __init__(self, repository: str) -> None:
        self.base = f"https://ghcr.io/v2/{repository}"
        url = f"https://ghcr.io/token?service=ghcr.io&scope=repository:{repository}:pull"
        with urlopen(url, timeout=30) as response:
            self.token = json.load(response)["token"]

    def fetch(self, kind: str, ref: str) -> bytes:
        request = Request(f"{self.base}/{kind}/{ref}", headers={"Accept": ACCEPT})
        request.add_unredirected_header("Authorization", f"Bearer {self.token}")
        with urlopen(request, timeout=30) as response:
            return response.read()

    def document(self, kind: str, digest: str) -> dict:
        if not re.fullmatch("sha256:[0-9a-f]{64}", digest):
            raise ValueError("Invalid registry digest")
        raw = self.fetch(kind, digest)
        if checksum(raw) != digest:
            raise ValueError("Registry digest mismatch")
        return json.loads(raw)

    def resolve(self, tag: str) -> Image | None:
        try:
            raw = self.fetch("manifests", tag)
        except HTTPError as exc:
            if exc.code == 404:
                errors = json.load(exc)["errors"]
                if [item["code"] for item in errors] == ["MANIFEST_UNKNOWN"]:
                    return None
            raise

        platforms = {}
        labels = set()
        for item in json.loads(raw)["manifests"]:
            platform = item["platform"]
            arch = platform["architecture"]
            if platform["os"] != "linux" or arch not in ARCHES or arch in platforms:
                raise ValueError(f"Unexpected platform in {tag}")
            platforms[arch] = item["digest"]
            manifest = self.document("manifests", item["digest"])
            config = self.document("blobs", manifest["config"]["digest"])
            if config["architecture"] != arch or config["os"] != "linux":
                raise ValueError("Platform mismatch")
            metadata = config["config"]["Labels"]
            labels.add(
                (
                    metadata["org.opencontainers.image.revision"],
                    metadata.get("org.opencontainers.image.version"),
                )
            )
        if set(platforms) != set(ARCHES) or len(labels) != 1:
            raise ValueError(f"Incomplete or inconsistent image {tag}")
        revision, version = labels.pop()
        return Image(checksum(raw), platforms, revision, version)


def candidate(registry: Registry, tag: str, sha: str) -> Image | None:
    stable_version(tag)
    image = registry.resolve(tag)
    if image and (image.revision != sha or image.version not in (None, tag)):
        raise ValueError(f"Existing {tag} belongs to another revision or version")
    return image


if __name__ == "__main__":
    repository, tag, sha = sys.argv[1:]
    image = candidate(Registry(repository), tag, sha)
    print(json.dumps(image.platforms if image else {}))
