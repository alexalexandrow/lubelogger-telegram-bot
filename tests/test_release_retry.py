"""Rehearse release retries offline with disposable command doubles."""

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG = "v1.2.11"


def executable(path: Path, script: str) -> None:
    path.write_text("#!/bin/bash\nset -eu\n" + script)
    path.chmod(0o700)


def run_script(tmp: Path, name: str, **outputs: str) -> int:
    result = subprocess.run(
        ["bash", ROOT / ".github/scripts" / name],
        cwd=tmp,
        env={
            "PATH": f"{tmp}:{os.environ['PATH']}",
            "GITHUB_REF_NAME": TAG,
            "GITHUB_SHA": "revision",
            "GITHUB_REPOSITORY": "owner/repo",
            "GITHUB_OUTPUT": str(tmp / "output"),
            "IMAGE": "ghcr.io/owner/repo",
            "RUNNER_TEMP": str(tmp),
            "PYTHONPATH": str(ROOT),
            **outputs,
        },
        timeout=15,
    )
    return result.returncode


def test_reuse_manifests_after_registry_publication(tmp_path: Path) -> None:
    scripts = tmp_path / ".github/scripts"
    scripts.mkdir(parents=True)
    (scripts / "scan.sh").write_text('echo "$1 ${!#}" >> scans\n')
    (scripts / "test-runtime.sh").write_text('echo "$1 $2" >> runtime\n')
    (scripts / "test-truenas.sh").write_text('echo "$1" > probe\n')
    original = {"amd64": "sha256:" + "a" * 64, "arm64": "sha256:" + "b" * 64}
    (tmp_path / "existing").write_text(json.dumps(original))
    executable(tmp_path / "docker", "touch unexpected-build; exit 99")
    executable(
        tmp_path / "python3",
        """
case "$2" in
  scripts.registry) cat existing ;;
  scripts.promote) echo "$4 $5" > promoted ;;
  *) exit 98 ;;
esac
""",
    )
    assert run_script(tmp_path, "stage-images.sh") == 0
    assert not (tmp_path / "promoted").exists()
    outputs = dict(line.split("=") for line in (tmp_path / "output").read_text().splitlines())
    assert outputs.pop("new") == "false"
    assert outputs == original
    assert (
        run_script(
            tmp_path,
            "publish-images.sh",
            NEW_INDEX="false",
            AMD64_DIGEST=outputs["amd64"],
            ARM64_DIGEST=outputs["arm64"],
        )
        == 0
    )
    assert not (tmp_path / "unexpected-build").exists()
    assert (tmp_path / "runtime").read_text() == (tmp_path / "scans").read_text()
    assert (tmp_path / "scans").read_text().splitlines() == [
        f"{arch} ghcr.io/owner/repo@{digest}" for arch, digest in original.items()
    ]
    assert (tmp_path / "promoted").read_text().split() == list(original.values())


def test_resume_draft_after_upload_failure(tmp_path: Path) -> None:
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/release_notes.py").symlink_to(ROOT / "scripts/release_notes.py")
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.2.11"\n')
    (tmp_path / "CHANGELOG.md").write_text("## [1.2.11] - 2026-12-12\n\nTest release.\n")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "image").write_bytes(b"")
    (assets / "SHA256SUMS").write_text(
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  image\n"
    )
    executable(
        tmp_path / "gh",
        """
case "$1 $2" in
  "api --paginate") cat state ;;
  "api repos/owner/repo/releases/latest") echo v1.2.12 ;;
  "release create") echo create >> calls; cp bot state ;;
  "release upload") test -f failed || { touch failed; exit 42; } ;;
  "release download") cp -r assets "$5" ;;
  "release edit") echo "$*" >> calls ;;
  *) exit 98 ;;
esac
""",
    )
    state = tmp_path / "state"
    state.write_text("[]")
    draft = {"tag_name": TAG, "draft": True, "author": {"login": "github-actions[bot]"}}
    (tmp_path / "bot").write_text(json.dumps([draft]))
    assert run_script(tmp_path, "publish-release.sh") == 42
    assert run_script(tmp_path, "publish-release.sh") == 0
    calls = (tmp_path / "calls").read_text().splitlines()
    assert len(calls) == 2 and calls[0] == "create"
    assert "--latest=false" in calls[1]
    state.write_text(json.dumps([{**draft, "author": {"login": "maintainer"}}]))
    assert run_script(tmp_path, "publish-release.sh") != 0
    assert (tmp_path / "calls").read_text().splitlines() == calls


def test_new_release_build_has_one_context(tmp_path: Path) -> None:
    scripts = tmp_path / ".github/scripts"
    scripts.mkdir(parents=True)
    (scripts / "build-platform.sh").symlink_to(ROOT / ".github/scripts/build-platform.sh")
    (tmp_path / "Dockerfile").symlink_to(ROOT / "Dockerfile")
    for name in ("scan.sh", "test-runtime.sh", "test-truenas.sh"):
        (scripts / name).write_text("exit 0")
    executable(tmp_path / "python3", "echo '{}'")
    executable(
        tmp_path / "docker",
        """
if [[ $2 == imagetools ]]; then
  printf '{"manifests":['
  printf '{"platform":{"os":"linux","architecture":"amd64"},"digest":"sha256:%064d"},' 1
  printf '{"platform":{"os":"linux","architecture":"arm64"},"digest":"sha256:%064d"}]}' 2
  exit
fi
[[ $1 == buildx && $2 == build && ${!#} == . ]]
[[ $(printf '%s\\n' "$@" | grep -cxF .) == 1 ]]
grep -E '^FROM .*@sha256:[0-9a-f]{64} AS builder$' >> builds
while [[ $1 != --metadata-file ]]; do shift; done
printf '{"containerimage.digest":"sha256:%064d"}' 3 > "$2"
""",
    )
    assert run_script(tmp_path, "stage-images.sh") == 0
    assert [
        line.split("@")[1].split()[0] for line in (tmp_path / "builds").read_text().splitlines()
    ] == [f"sha256:{index:064d}" for index in (1, 2)]
