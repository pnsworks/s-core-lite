"""Durable GN high-water mark beside the file-first memory entries (macOS)."""
from contextlib import contextmanager
import lite_file_lock as fcntl
import os
import re
import tempfile

COUNTER = "gn-high-water.txt"


@contextmanager
def locked(directory):
    # Windows cannot flock a directory: use a stable adjacent lock file.
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ".gn-number.lock"
    if path.is_symlink():
        raise ValueError("Lock file must not be a symlink")
    with open(path, "a+b") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def atomic_write(path, data):
    fd, tmp = tempfile.mkstemp(prefix=".gn-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
        if os.name != "nt":
            parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def high_water(directory):
    path = directory / COUNTER
    if path.is_symlink():
        raise ValueError("Sổ cấp số GN là liên kết tượng trưng.")
    if not path.exists():
        return None
    value = path.read_text(encoding="ascii").strip()
    if not re.fullmatch(r"0|[1-9][0-9]{0,18}", value):
        raise ValueError("Sổ cấp số GN không hợp lệ.")
    return int(value)


def record(directory, number):
    atomic_write(directory / COUNTER, f"{number}\n".encode("ascii"))
