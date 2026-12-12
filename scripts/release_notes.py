"""Validate the release tag and extract exactly one dated changelog section."""

import re
import sys
import tomllib
from pathlib import Path


def release_notes(tag: str, version: str, changelog: str) -> str:
    if tag != f"v{version}" or not re.fullmatch(r"v\d+\.\d+\.\d+(?:\.\d+)?", tag):
        raise ValueError(f"Expected a numeric release tag matching v{version}, got {tag}")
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
    project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    print(release_notes(sys.argv[1], project["version"], Path("CHANGELOG.md").read_text()))
