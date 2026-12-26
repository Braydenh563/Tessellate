"""A transaction SQLite ended by itself is never committed as if it were whole.

On a full disk, a failed read or write of the file, or no memory, SQLite may
undo the *whole* transaction, not only the statement that failed. Code that
swallows that error (the search index does, on purpose: a note is worth more
than its index row) then goes on in a new, empty transaction, and the commit
succeeds with the person's words not in it. So the error is remembered on the
connection and the commit is refused with it: the caller rolls back and says
what happened.

A savepoint outside a transaction starts one as a write. Left to SQLite it is a
read: the first row read inside it fixes what it sees, another connection's
commit then refuses its first write at once ("database is locked", with no
wait), and its release commits it apart from the save it belongs to.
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


def begin_write(connection) -> bool:  # noqa: ANN001
    """Take the file's one writer, waiting for it, unless a transaction is open; True when this opened one."""
    if _raw(connection).in_transaction:
        return False
    connection.exec_driver_sql("BEGIN IMMEDIATE")
    return True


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

    @event.listens_for(engine, "savepoint")
    def _as_a_write(connection, _name) -> None:  # noqa: ANN001
        begin_write(connection)
