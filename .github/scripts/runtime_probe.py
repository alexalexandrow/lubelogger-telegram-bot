"""Check the final filesystem and runtime without a network or NAS dataset."""

import importlib.util
import os
import shutil
import sqlite3
import ssl
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def main() -> None:
    assert os.getuid() == os.getgid() == 10001
    assert importlib.util.find_spec("pip") is None
    for tool in ("busybox", "sh", "apk", "uv", "gcc", "sqlite3"):
        assert not shutil.which(tool), tool
    packages = Path("/lib/apk/db/installed").read_text().splitlines()
    assert "P:sqlite-libs" in packages
    for package in ("busybox", "busybox-binsh", "ssl_client", "apk-tools"):
        assert f"P:{package}" not in packages, package
    assert ssl.create_default_context().get_ca_certs()
    riga = ZoneInfo("Europe/Riga")
    assert (
        datetime(2026, 1, 1, tzinfo=riga).utcoffset()
        != datetime(2026, 7, 1, tzinfo=riga).utcoffset()
    )
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "probe.db"
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
            db.execute("CREATE TABLE probe (value TEXT)")
            db.execute("INSERT INTO probe VALUES ('OdoBot')")
            db.commit()
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("SELECT value FROM probe").fetchone() == ("OdoBot",)
    print(f"Minimal runtime, CA store, Europe/Riga and SQLite {sqlite3.sqlite_version} passed")


if __name__ == "__main__":
    main()
