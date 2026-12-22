"""Paths and names that come from a request or a stored row (audit 1031 AR8).

`contained` was written four times (`routes_files._within_exports`, `_within_dir`,
`backup.backup_path` and a copy in `docreader`), one of them without the
separator that stops `uploads2` passing for `uploads`; `slug` was three.
"""

from __future__ import annotations

import errno
import os
import re
import sys
from pathlib import Path

from tessellate.core import first_line


def bundle_root() -> Path:
    """The folder `frontend/` lives in: the checkout's root, or a packaged
    build's extraction root. Here so `core/overlay` can find the frontend
    without importing the app (L-world-class-791); the rule's reasons are
    in `api/app.py`."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[3]


class OutsideFolder(ValueError):
    """The name reaches outside the folder it was joined to, or is one no file can have."""


def contained(base_dir: Path | str, name: str) -> Path:
    """`base_dir / name`, resolved with links followed, or `OutsideFolder`.

    The separator is part of `base` and the guard is a bare `startswith` on a
    plain variable: the shape CodeQL's `Path::SafeAccessCheck` recognises (a
    stored name reaches here through a database round trip, which that
    analysis tracks as tainted), and the one a sibling folder cannot pass.
    """
    if "\x00" in name:  # names no file; would reach lstat as a ValueError (audit 2026-12-21, B4)
        raise OutsideFolder(name)
    base = os.path.join(os.path.realpath(str(base_dir)), "")
    candidate = os.path.realpath(os.path.join(base, name))
    if not candidate.startswith(base):
        raise OutsideFolder(name)
    try:
        os.lstat(candidate)
    except OSError as exc:
        if exc.errno == errno.ENAMETOOLONG:  # no file can have it, and `is_file()` on it raises (audit 1222, b2)
            raise OutsideFolder(name) from exc
    return Path(candidate)


def slug(text: str, length: int = 40, *, ascii_only: bool = False, fallback: str = "note") -> str:
    """A file or id slice of some words: the first line, `#` stripped.

    `ascii_only` is the id form (lower case, a-z and 0-9, dashes: a space's id);
    the default keeps letters of any script, for a file name a person reads.
    """
    first = first_line.unmarked(text)
    if ascii_only:
        return re.sub(r"[^a-z0-9]+", "-", first.lower()).strip("-")[:length] or fallback
    cleaned = re.sub(r"[^\w\s-]", "", first)[:length].strip()
    return re.sub(r"\s+", "-", cleaned) or fallback
