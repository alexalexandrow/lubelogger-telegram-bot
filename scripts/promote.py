"""Advance release pointers independently, using numeric version order."""

import os
import subprocess
import sys

from scripts.registry import Image, Registry, candidate
from scripts.release_notes import stable_version


def alias_updates(registry: Registry, target: Image) -> list[str]:
    if not target.version:
        raise ValueError("Missing version label")
    version = stable_version(target.version)
    updates = []
    for alias in (f"v{version[0]}", "latest"):
        current = registry.resolve(alias)
        if current:
            if current.index == target.index:
                continue
            if not current.version:
                raise ValueError(f"Unknown version for {alias}")
            previous = stable_version(current.version)
            if alias != "latest" and previous[0] != version[0]:
                raise ValueError(f"Unexpected major version for {alias}")
            if previous == version:
                raise ValueError(f"Conflicting index for {alias}")
            if previous > version:
                continue
        updates.append(alias)
    return updates


def sign_index(repository: str, tag: str, digest: str) -> None:
    ref = f"ghcr.io/{repository}@{digest}"
    identity = f"https://github.com/{repository}/.github/workflows/release.yml@refs/tags/{tag}"
    subprocess.run(["cosign", "sign", "--yes", ref], check=True)
    subprocess.run(
        [
            "cosign",
            "verify",
            "--certificate-identity",
            identity,
            "--certificate-oidc-issuer",
            "https://token.actions.githubusercontent.com",
            ref,
        ],
        check=True,
    )


def promote(repository: str, tag: str, sha: str, digests: dict[str, str]) -> None:
    registry = Registry(repository)
    target = candidate(registry, tag, sha)
    if not target or target.platforms != digests or target.version != tag:
        raise ValueError("Published tag does not match scanned candidate")
    image = f"ghcr.io/{repository}"
    sign_index(repository, tag, target.index)
    for alias in alias_updates(registry, target):
        subprocess.run(
            [
                "docker",
                "buildx",
                "imagetools",
                "create",
                "-t",
                f"{image}:{alias}",
                f"{image}@{target.index}",
            ],
            check=True,
        )
        if registry.resolve(alias) != target:
            raise ValueError(f"Failed to verify {alias}")


if __name__ == "__main__":
    tag = os.environ["GITHUB_REF_NAME"]
    if sys.argv[1] == "latest":
        print(str(stable_version(tag) > stable_version(sys.argv[2])).lower())
    else:
        _, command, amd, arm = sys.argv
        if command != "images":
            raise ValueError(command)
        promote(
            os.environ["GITHUB_REPOSITORY"],
            tag,
            os.environ["GITHUB_SHA"],
            {"amd64": amd, "arm64": arm},
        )
