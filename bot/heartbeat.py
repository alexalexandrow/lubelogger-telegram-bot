"""Freshness checks for independent container-local markers."""

import os
import stat
import time
from pathlib import Path

MAX_AGE = 90


def _valid(info: os.stat_result) -> bool:
    return stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and info.st_nlink == 1


def refresh(path: Path) -> None:
    fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        if not _valid(os.fstat(fd)):
            raise OSError("Invalid heartbeat file")
        os.utime(fd)
    finally:
        os.close(fd)


def fresh(path: Path) -> bool:
    try:
        info = path.lstat()
        return _valid(info) and 0 <= time.time() - info.st_mtime < MAX_AGE
    except OSError:
        return False
