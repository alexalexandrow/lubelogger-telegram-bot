"""Compare stopped Custom App datasets without opening the originals in SQLite."""

import argparse
import asyncio
import hashlib
import json
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from bot.services.database import SchemaError, init_db


async def inspect_dataset(directory: Path) -> dict:
    """Check a private copy, including uncheckpointed WAL transactions."""
    with TemporaryDirectory(prefix="bot-migration-") as tmp:
        target = Path(tmp) / "bot.db"
        for suffix in ("", "-wal", "-journal"):
            source = directory / ("bot.db" + suffix)
            if source.is_symlink():
                raise ValueError("Unexpected symlink")
            if suffix and not source.exists():
                continue
            if not source.is_file() or (not suffix and not source.stat().st_size):
                raise ValueError("Missing or empty database")
            shutil.copyfile(source, Path(str(target) + suffix))

        with closing(sqlite3.connect(target)) as db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Integrity check failed")
            tables = {
                row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if not {"user_config", "queue"} <= tables:
                raise ValueError("Missing bot tables")
        await init_db(str(target))

        digest = hashlib.sha256()
        with closing(sqlite3.connect(target)) as db:
            for table, key in (
                ("user_config", "user_id"),
                ("queue", "id"),
                ("preferences_v1", "user_id"),
                ("entry_drafts_v1", "user_id"),
                ("notifications_v1", "user_id, vehicle_id"),
            ):
                digest.update(table.encode())
                for row in db.execute(f"SELECT * FROM {table} ORDER BY {key}"):
                    digest.update(json.dumps(row, ensure_ascii=True).encode())
            users = db.execute("SELECT count(*) FROM user_config").fetchone()[0]
            counts = dict(db.execute("SELECT status, count(*) FROM queue GROUP BY status"))
        return {"preferences": users, "queue": counts, "sha256": digest.hexdigest()}


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        original = await inspect_dataset(args.source)
        print(json.dumps(original, sort_keys=True))
        if args.destination is not None:
            if args.source.samefile(args.destination):
                raise ValueError("Choose distinct directories")
            if original != await inspect_dataset(args.destination):
                print("Preferences or queue differ. Keep both apps stopped.", file=sys.stderr)
                return 1
            print("Preferences and queue match.")
    except (OSError, sqlite3.Error, SchemaError, ValueError, TypeError):
        print("Check both dataset paths, database integrity and scratch space.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
