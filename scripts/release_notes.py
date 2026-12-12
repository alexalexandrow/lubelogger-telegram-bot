"""Validate the release tag and extract exactly one dated changelog section."""

import re
import sys
import tomllib
from pathlib import Path

HISTORICAL = {"v1.1.6.1", "v1.1.6.2", "v1.1.9.1"}


def stable_version(tag: str) -> tuple[int, int, int]:
    """Accept only canonical vMAJOR.MINOR.PATCH tags for publication."""
    if not re.fullmatch(r"v(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", tag):
        raise ValueError(f"Expected vMAJOR.MINOR.PATCH, got {tag!r}")
    major, minor, patch = tag[1:].split(".")
    return int(major), int(minor), int(patch)


def release_notes(tag: str, version: str, changelog: str) -> str:
    if tag not in HISTORICAL:
        stable_version(tag)
    if tag != f"v{version}":
        raise ValueError(f"Expected v{version}, got {tag}")
    sections = re.split(r"^## ", changelog, flags=re.MULTILINE)[1:]
    matches = [
        section.partition("\n")[2].strip()
        for section in sections
        if re.match(rf"\[{re.escape(version)}\] - \d{{4}}-\d{{2}}-\d{{2}}$", section, re.MULTILINE)
    ]
    if len(matches) != 1 or not matches[0]:
        raise ValueError(f"Expected one non-empty changelog entry for {tag}")
    return matches[0]


if __name__ == "__main__":
    stable_version(sys.argv[1])
    project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    print(release_notes(sys.argv[1], project["version"], Path("CHANGELOG.md").read_text()))
