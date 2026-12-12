"""Offline comparison of disposable NAS datasets."""

import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

from bot.migration import inspect_dataset, main
from bot.services.database import init_db


async def test_compare_stopped_copies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    old = tmp_path / "old"
    new = tmp_path / "new"
    path = old / "bot.db"
    await init_db(str(path))
    with closing(sqlite3.connect(path)) as db:
        db.execute("INSERT INTO user_config VALUES (123456789, 42, 'it', 'sample')")
        db.execute(
            "INSERT INTO queue VALUES (1,123456789,42,'odometer','private','pending',1,'x','y')"
        )
        db.commit()
        # Emulate a stopped snapshot with an uncheckpointed WAL.
        shutil.copytree(old, new)
    before = {p.name: p.read_bytes() for p in new.iterdir()}
    monkeypatch.setattr(sys, "argv", ["migration", str(old), str(new)])
    assert await main() == 0
    output = capsys.readouterr().out
    assert '"pending": 1' in output and '"preferences": 1' in output
    assert "private" not in output and "123456789" not in output
    assert before == {p.name: p.read_bytes() for p in new.iterdir()}
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE queue SET retry_count=2")
        db.commit()
        assert await main() == 1
        db.execute("UPDATE queue SET retry_count=1")
        db.execute("UPDATE user_config SET language='en'")
        db.commit()
    assert await main() == 1


@pytest.mark.parametrize("kind", ["missing", "empty", "wrong", "corrupt", "link", "future"])
async def test_reject_invalid_source(
    tmp_path: Path, kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "bot.db"
    if kind == "empty":
        path.touch()
    elif kind == "wrong":
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE unrelated (id integer)")
    elif kind == "corrupt":
        path.write_bytes(b"invalid")
    elif kind == "link":
        path.symlink_to(tmp_path / "other")
    elif kind == "future":
        await init_db(str(path))
        with closing(sqlite3.connect(path)) as db:
            db.execute("PRAGMA user_version=999")
    monkeypatch.setattr(sys, "argv", ["migration", str(tmp_path)])
    assert await main() == 2


async def test_legacy_snapshot_is_unchanged(tmp_path: Path) -> None:
    path = tmp_path / "bot.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript((Path(__file__).parent / "fixtures/schema_1_1_14.sql").read_text())
    original = path.read_bytes()
    await inspect_dataset(tmp_path)
    assert path.read_bytes() == original
