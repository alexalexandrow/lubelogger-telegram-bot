from pathlib import Path

import pytest

from scripts.check_lock import downgrades


@pytest.mark.parametrize(
    ("before", "after", "blocked"),
    [
        ("22.8", "22.1", True),
        ("22.8", "22.10", False),
        ("22.8", "22.8", False),
        ("22.8", "22.8rc1", True),
    ],
)
def test_locked_versions(tmp_path: Path, before: str, after: str, blocked: bool) -> None:
    base, current = tmp_path / "base.lock", tmp_path / "uv.lock"
    for path, version in ((base, before), (current, after)):
        path.write_text(
            '[[package]]\nname = "python-telegram-bot"\n'
            f'version = "{version}"\nsource = {{ registry = "https://pypi.org/simple" }}\n'
        )
    assert bool(downgrades(base, current)) is blocked
