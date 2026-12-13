import subprocess
from pathlib import Path

import pytest

from scripts.check_changed_coverage import additions, changes_since, gaps


def test_changed_statements_and_branches() -> None:
    lines = additions("@@ -1 +2 @@\n@@ -3,0 +4,3 @@ f\n@@ -9 +9,0 @@")
    assert lines == {2, 4, 5, 6}
    data = {"missing_lines": [1, 2], "missing_branches": [[4, 5], [8, 9]]}
    report = {"meta": {"branch_coverage": True}, "files": {"bot/x.py": data}}
    assert gaps(report, {"bot/x.py": lines, "bot/y.py": {1}}) == [
        "bot/x.py:2 missing statement or branch",
        "bot/x.py:4 missing statement or branch",
        "bot/y.py missing from coverage report",
    ]
    assert gaps(report, {"bot/x.py": {5, 6}}) == []
    report["meta"]["branch_coverage"] = False
    with pytest.raises(ValueError):
        gaps(report, {})


def test_git_diff_scope(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def git(*args: str) -> None:
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            check=True,
        )

    git("init", "-q")
    git("commit", "--allow-empty", "-qm", "base")
    Path("bot").mkdir()
    Path("bot/new file.py").write_text("x=1\ny=2\n")
    Path("outside.py").write_text("x=1\n")
    git("add", ".")
    git("commit", "-qm", "change")
    assert changes_since("HEAD^") == {"bot/new file.py": {1, 2}}
