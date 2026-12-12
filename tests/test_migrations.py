import sqlite3
from contextlib import closing
from pathlib import Path

import aiosqlite
import pytest

from bot.services import database

LEGACY = (Path(__file__).parent / "fixtures/schema_1_1_14.sql").read_text()


async def test_fresh_database(tmp_path: Path) -> None:
    path = tmp_path / "subdir/bot.db"
    await database.init_db(str(path))
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        assert db.execute("SELECT COUNT(*) FROM queue").fetchone() == (0,)


async def test_upgrade_twice_preserves_legacy_data(tmp_path: Path) -> None:
    path = tmp_path / "bot.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(LEGACY)
        db.execute("INSERT INTO user_config VALUES (7, 42, 'it', 'timestamp')")
        for status in ("pending", "failed", "sent"):
            db.execute(
                "INSERT INTO queue VALUES(NULL, 7, 42, 'gas', '{}', ?, 2, 'start', 'end')",
                (status,),
            )
        db.commit()
        before = db.execute("SELECT * FROM queue ORDER BY id").fetchall()
    for _ in range(2):
        await database.init_db(str(path))
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("PRAGMA user_version").fetchone() == (1,)
            assert db.execute("SELECT * FROM queue ORDER BY id").fetchall() == before
            assert db.execute("SELECT * FROM user_config").fetchone() == (7, 42, "it", "timestamp")


@pytest.mark.parametrize("version", [0, 1, 999, -1])
async def test_reject_incompatible_database(tmp_path: Path, version: int) -> None:
    path = tmp_path / "other.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(f"CREATE TABLE other(id INTEGER); PRAGMA user_version={version};")
    original = path.read_bytes()
    with pytest.raises(database.SchemaError):
        await database.init_db(str(path))
    assert path.read_bytes() == original


async def test_failed_upgrade_rolls_back_all_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(db: aiosqlite.Connection) -> None:
        await db.execute("DELETE FROM user_config")
        await db.execute("CREATE TABLE partial(id INTEGER)")
        raise RuntimeError("interrupted")

    path = tmp_path / "bot.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(LEGACY + "INSERT INTO user_config VALUES (7, 42, 'it', 'ts');")
    monkeypatch.setattr(database, "_MIGRATIONS", (*database._MIGRATIONS, broken))
    with pytest.raises(RuntimeError, match="interrupted"):
        await database.init_db(str(path))
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (0,)
        assert db.execute("SELECT language FROM user_config").fetchone() == ("it",)
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='partial'").fetchone()
