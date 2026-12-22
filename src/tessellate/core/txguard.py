"""A transaction SQLite ended by itself is never committed as if it were whole.

On a full disk, a failed read or write of the file, or no memory, SQLite may
undo the *whole* transaction, not only the statement that failed. Code that
swallows that error (the search index does, on purpose: a note is worth more
than its index row) then goes on in a new, empty transaction, and the commit
succeeds with the person's words not in it. So the error is remembered on the
connection and the commit is refused with it: the caller rolls back and says
what happened.
"""

from __future__ import annotations

import sqlite3

from sqlalchemy import event
from sqlalchemy.engine import Engine

_KEY = "ended_by_sqlite"
#: The primary result codes after which SQLite may have rolled everything back.
_ENDS = {sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR, sqlite3.SQLITE_NOMEM}


def _raw(connection):  # noqa: ANN001, ANN202
    return connection.connection.driver_connection


def watch(engine: Engine) -> None:
    """Put the guard on one engine."""

    @event.listens_for(engine, "handle_error")
    def _note(context) -> None:  # noqa: ANN001
        error, connection = context.original_exception, context.connection
        code = getattr(error, "sqlite_errorcode", None)
        if connection is None or code is None or code & 0xFF not in _ENDS or context.is_disconnect:
            return
        if not _raw(connection).in_transaction:
            connection.info.setdefault(_KEY, error)

    @event.listens_for(engine, "commit")
    def _refuse(connection) -> None:  # noqa: ANN001
        error = connection.info.pop(_KEY, None)
        if error is not None:
            _raw(connection).rollback()
            raise sqlite3.OperationalError(str(error)) from error

    @event.listens_for(engine, "rollback")
    def _forget(connection) -> None:  # noqa: ANN001
        connection.info.pop(_KEY, None)
