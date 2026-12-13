"""Report uncovered executable additions using the same JSON as the HTML report."""

import ast
import json
import re
import subprocess
import sys
from pathlib import Path


def additions(diff: str) -> set[int]:
    changed = set()
    for match in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff, re.M):
        start = int(match[1])
        changed.update(range(start, start + int(match[2] or 1)))
    return changed


def gaps(report: dict, changes: dict[str, set[int]]) -> list[str]:
    if not report["meta"]["branch_coverage"]:
        raise ValueError("Expected a branch coverage report")
    errors = []
    for path, lines in changes.items():
        data = report["files"].get(path)
        if data is None:
            errors.append(f"{path} missing from coverage report")
            continue
        missing = set(data["missing_lines"])
        partial = {start for start, _ in data["missing_branches"]}
        for number in sorted(lines & (missing | partial)):
            errors.append(f"{path}:{number} missing statement or branch")
    return errors


def changes_since(base: str) -> dict[str, set[int]]:
    def diff(*args: str) -> str:
        return subprocess.check_output(
            ["git", "diff", "--no-ext-diff", "--no-textconv", "--no-renames", *args],
            text=True,
            errors="replace",
        )

    paths = diff("--name-only", "--diff-filter=AM", "-z", base, "HEAD", "--", "bot/")
    return {
        path: additions(diff("-U0", base, "HEAD", "--", path))
        for path in paths.split("\0")
        if path.endswith(".py")
    }


def audit(report: dict, root: Path) -> list[str]:
    """Account for every module. Only static import guards may be excluded."""
    errors = []
    modules = sorted((root / "bot").rglob("*.py"))
    if not modules:
        raise ValueError("No bot modules found")
    for module in modules:
        path = module.relative_to(root).as_posix()
        data = report["files"].get(path)
        if data is None:
            errors.append(f"{path} missing from coverage report")
            continue
        if data["missing_lines"] or data["missing_branches"]:
            errors.append(f"{path} has incomplete coverage")
        if not data["excluded_lines"]:
            continue
        allowed = set()
        for node in ast.parse(module.read_text()).body:
            if (
                isinstance(node, ast.If)
                and isinstance(node.test, ast.Name)
                and node.test.id == "TYPE_CHECKING"
                and not node.orelse
                and all(isinstance(item, (ast.Import, ast.ImportFrom)) for item in node.body)
            ):
                allowed.add(node.lineno)
                allowed.update(item.lineno for item in node.body)
        for line in sorted(set(data["excluded_lines"]) - allowed):
            errors.append(f"{path}:{line} unexpected coverage exclusion")
    return errors


if __name__ == "__main__":
    changes = changes_since(sys.argv[1])
    report = json.loads(Path(sys.argv[2]).read_text())
    errors = gaps(report, changes) + audit(report, Path("."))
    for error in errors:
        print(error)
    print(f"Checked {len(changes)} changed bot modules, {len(errors)} coverage gaps")
    sys.exit(bool(errors))
