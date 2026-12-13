"""Small deterministic mutation suite for release-critical behavior."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
QUEUE = "services/queue_service.py"
ACCESS = "test_dispatch.py::test_revoked_entries_stay_pending_without_retries"
CASES = (
    (
        "handlers/access.py",
        "vehicle in access.get",
        "vehicle not in access.get",
        "test_record_edges.py::test_staging_rechecks_permission",
    ),
    (QUEUE, "item.user_id not in self._users", "item.user_id in self._users", ACCESS),
    (QUEUE, "item.vehicle_id not in self._access", "item.vehicle_id in self._access", ACCESS),
    (
        QUEUE,
        "if not await record_exists(",
        "if await record_exists(",
        "test_queue_service.py::test_flush_marks_existing_gas_as_sent_without_duplicate_post",
    ),
    (
        "services/analytics.py",
        "100 * q / d",
        "10 * q / d",
        "test_analytics.py::test_full_intervals_and_gaps",
    ),
    (
        "services/analytics.py",
        "amount + segment.cost",
        "amount - segment.cost",
        "test_analytics.py::test_cost_per_distance",
    ),
    (
        "services/notifications.py",
        "seen.get(key) == target",
        "seen.get(key) != target",
        "test_dispatch.py::test_notifications",
    ),
    (
        "models/draft.py",
        "self.chat == chat",
        "self.chat != chat",
        "test_dispatch.py::test_review_scope_and_replay",
    ),
)


def run(root: Path, targets: list[str], mutated: bool) -> None:
    report = root / "result.xml"
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "pytest",
            "--disable-warnings",
            "-x",
            "--junitxml=result.xml",
            *targets,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != (1 if mutated else 0):
        print(result.stdout[-1500:], result.stderr[-500:])
        raise RuntimeError("Surviving mutation or unexpected test runner status")
    suite = ElementTree.parse(report)
    if suite.findall(".//error") or suite.findall(".//skipped") or not suite.findall(".//testcase"):
        raise RuntimeError("Expected tests to run without setup errors or skips")
    if mutated:
        failures = suite.findall(".//failure")
        if len(failures) != 1 or "assert" not in failures[0].get("message", "").lower():
            raise RuntimeError("Mutation must trigger a test assertion")


def main() -> None:
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        for directory in ("bot", "tests"):
            shutil.copytree(
                ROOT / directory,
                root / directory,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
        shutil.copyfile(ROOT / "pyproject.toml", root / "pyproject.toml")
        run(root, sorted({"tests/" + case[3] for case in CASES}), False)
        for module, old, new, test in CASES:
            path = root / "bot" / module
            source = path.read_text()
            if source.count(old) != 1:
                raise RuntimeError(f"Refresh mutation for {module} at {old}")
            path.write_text(source.replace(old, new))
            run(root, ["tests/" + test], True)
            path.write_text(source)
            print(f"Detected {module} mutation in {test}")
        print(f"All {len(CASES)} mutations detected")


if __name__ == "__main__":
    main()
