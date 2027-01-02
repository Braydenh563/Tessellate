"""One row as JSON and back, shared by the notebook folder's writers and readers."""

from __future__ import annotations

import json
from datetime import datetime

from tessellate.core import clock


def _iso(value: object) -> object:
    return value.isoformat() if isinstance(value, datetime) else value


def _row(obj: object, left_out: set[str] | dict) -> dict:
    """Every column of a row as JSON-safe values, minus `left_out`."""
    return {
        column.name: _iso(getattr(obj, column.name))
        for column in obj.__table__.columns
        if column.name not in left_out
    }


def _parsed(name: str, value: object) -> object:
    """A sidecar value as the column holds it: every date column ends `_at`."""
    if name.endswith("_at") and isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return None
    return value


def _restore(obj: object, record: dict, skip: set[str] | dict) -> None:
    for column in obj.__table__.columns:
        if column.name in skip or column.name not in record:
            continue
        value = _parsed(column.name, record[column.name])
        if column.name == "deleted_at" and value is not None:
            # The bin clock restarts at the import: the stamp the export
            # carried is when the row was binned elsewhere, and the startup
            # sweep would purge a row just imported before it could be seen.
            value = clock.utc()
        setattr(obj, column.name, value)


def _decoded(data: bytes) -> str | None:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def _json(data: bytes) -> dict | None:
    text = _decoded(data)
    try:
        value = json.loads(text) if text is not None else None
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _keep_updated(row, record: dict) -> None:  # noqa: ANN001
    """A second write to a row is an UPDATE, and `updated_at` has an
    `onupdate` that fires unless the column is in the statement. Setting it
    to the value it already holds is no change to SQLAlchemy, so it is
    marked modified by hand and the row keeps the day it carried."""
    from sqlalchemy.orm.attributes import flag_modified

    value = _parsed("updated_at", record.get("updated_at"))
    if value is not None:
        row.updated_at = value
        flag_modified(row, "updated_at")


def day_of(moment: datetime | None) -> datetime | None:
    """The same instant however it was read: SQLite hands back no zone."""
    return moment.replace(tzinfo=None) if moment else None


def live_first(rows, key) -> dict:  # noqa: ANN001
    """Each row by `key(row)`: of two alike, one in the bin only when no other is."""
    out: dict = {}
    for row in sorted(rows, key=lambda row: row.deleted_at is not None):
        out.setdefault(key(row), row)
    return out


def back_from_bin(session, kind: str, row, record: dict) -> bool:  # noqa: ANN001
    """A row an import has found in the bin comes out of it, unless its record was in the bin too: left there, it was
    counted as already here, and importing a folder again after its Undo brought nothing back."""
    if row.deleted_at is None or record.get("deleted_at") or record.get("is_deleted"):
        return False
    from tessellate.repo import content

    return content.restore(session, kind, row.id)[1]
