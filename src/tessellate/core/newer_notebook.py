"""Whether a notebook file is a later Tessellate's, and holds words this one would show as nothing.

Asked by a start, by a restore before the swap, and by a look inside a backup.
"""

from __future__ import annotations

import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def migrations_root() -> Path:
    """Where `alembic.ini` and `migrations/` live, source or frozen.

    Mirrors `api/app.py`'s own `FRONTEND_DIR` resolution exactly: same
    directory depth from this file (`src/tessellate/core/`) to
    the repo root, same `sys.frozen`/`_MEIPASS` split for a PyInstaller
    build. Kept here rather than imported from `app.py` because `core/` is
    the bottom layer (`deps.register_cache_reset`'s own docstring
    already explains why that direction matters in this codebase).
    """
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[3]


def from_newer_version(db_path: Path) -> bool:
    """Whether a later Tessellate has already changed this notebook's tables: its stamp is no migration of ours."""
    try:
        with closing(sqlite3.connect(db_path)) as db:
            row = db.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.DatabaseError:
        return False
    ours = [path.read_text(encoding="utf-8") for path in (migrations_root() / "migrations" / "versions").glob("*.py")]
    return bool(row and ours) and not any(row[0] in text for text in ours)


def unreadable(db_path: Path) -> bool:
    """Whether a later release keeps something of ours under another name: a table that lacks a column of ours and has
    one we do not know, or a table standing whole under a name that is not ours.

    Our column would be added again, empty, and every note would read as nothing. A column only added or only dropped
    is left alone, so an older release still opens a newer notebook (L-general-7051)."""
    from tessellate.core.database import Base  # the models, which nothing here needs until a stamp is unknown

    if not from_newer_version(db_path):
        return False
    held: dict[str, set[str]] = {}
    with closing(sqlite3.connect(db_path)) as db:
        tables = db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND sql NOT LIKE 'CREATE VIRTUAL%'").fetchall()
        for (table,) in tables:
            held[table] = {row[0] for row in db.execute("SELECT name FROM pragma_table_info(?)", (table,))}
    ours = {table.name: {column.name for column in table.columns} for table in Base.metadata.tables.values()}
    strangers = [columns for name, columns in held.items() if name not in ours]
    return any(
        bool(columns - held[name] and held[name] - columns) if name in held else any(columns <= other for other in strangers)
        for name, columns in ours.items()
    )
