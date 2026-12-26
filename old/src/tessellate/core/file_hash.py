"""A file's SHA-1 without reading it twice: a sync asks for the same files every time, and one unchanged in name, size and
time has the hash it had."""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from pathlib import Path

#: By (path, size, mtime_ns). Bounded; the oldest entry goes first.
_KNOWN: OrderedDict[tuple[str, int, int], str] = OrderedDict()
#: Lists are built on the request threadpool and on the sync thread at once.
_LOCK = threading.Lock()
_MOST = 8192


def sha1(path: Path) -> str:
    """The hash, or "" for a file that is not there."""
    try:
        stat = path.stat()
    except OSError:
        return ""
    if not path.is_file():
        return ""
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    with _LOCK:
        found = _KNOWN.get(key)
    if found is None:
        with path.open("rb") as fh:  # in steps: a recording can be hundreds of megabytes
            found = hashlib.file_digest(fh, lambda: hashlib.sha1(usedforsecurity=False)).hexdigest()
        with _LOCK:
            _KNOWN[key] = found
            while len(_KNOWN) > _MOST:
                _KNOWN.popitem(last=False)
    return found
