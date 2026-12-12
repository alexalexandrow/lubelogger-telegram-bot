"""Reject dependency downgrades between two uv lock files."""

import sys
import tomllib
from pathlib import Path

from packaging.version import Version


def versions(path: Path) -> dict[str, set[Version]]:
    result: dict[str, set[Version]] = {}
    for package in tomllib.loads(path.read_text())["package"]:
        if "registry" in package["source"]:
            result.setdefault(package["name"], set()).add(Version(package["version"]))
    return result


def downgrades(base: Path, current: Path) -> list[str]:
    old, new = versions(base), versions(current)
    problems = []
    for name in sorted(old.keys() & new.keys()):
        before, after = old[name], new[name]
        # A lock can contain multiple resolutions for different Python versions.
        if min(after) < min(before) or max(after) < max(before):
            previous = ", ".join(map(str, sorted(before)))
            updated = ", ".join(map(str, sorted(after)))
            problems.append(f"{name}: {previous} -> {updated}")
    return problems


if __name__ == "__main__":
    failures = downgrades(Path(sys.argv[1]), Path("uv.lock"))
    if failures:
        sys.exit("Dependency downgrades detected:\n" + "\n".join(failures))
