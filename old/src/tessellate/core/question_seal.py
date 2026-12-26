"""A typed question is kept sealed once a vault exists (L-general-637, owner 2026-12-20).

`queried` rows (and the `forgot` row that names one) hold the person's own words,
as does `AskTurn.question`. With a vault they go in sealed with its key; Ask again,
Activity and the Ask history read them while it is open. Locked, nothing is
written in the clear (the placeholder is), and an older plain row reads as hidden
too, until the sweep after the next grant seals it (`seal_legacy`, L-general-804).
With no vault there is no key and the notes themselves are plain, so the question
is kept as it always was and Ask again works (hub decision 2026-12-20).
"""

from __future__ import annotations

import json

from sqlalchemy import func, text
from sqlalchemy.orm import Session

QUESTION_ACTIONS = frozenset({"queried", "forgot"})
QUESTION_HIDDEN = "question hidden"
#: `AskTurn.question`'s locked words (its `SealedText(locked=...)`).
TURN_HIDDEN = "A private question"
#: The kind of a chat run, whose stored title quotes the question (`job_run_log`, L-general-960).
CHAT_RUN_KIND = "generation"
#: Rows the sweep rewrites per commit, and sealed rows a search decrypts.
BATCH = 500
SEARCH_CAP = 2000


def _vault_exists(session: Session) -> bool:
    from tessellate.core import vault

    with session.no_autoflush:  # called mid-write: a lookup must not flush the caller's rows
        return vault.exists(session)


def seal(session: Session, words, hidden: str = QUESTION_HIDDEN):  # noqa: ANN001, ANN201
    """`words` as a question column may store them now."""
    if not words:
        return words
    from tessellate.core.database_base import LinkReason, SealOrHide

    if LinkReason.key_source() is not None:
        return SealOrHide(words)  # a lock before the flush stores the placeholder, never refuses
    return hidden if _vault_exists(session) else words


def seal_rows(session: Session, rows: list):  # noqa: ANN201
    """`rows` as a `SealedJSON` column may store them now (a run's lines or steps, which quote what was looked for)."""
    return seal(session, json.dumps(rows), "[]") if rows else rows


def of(session: Session, action: str, detail):  # noqa: ANN001, ANN201
    """`detail` as the log may store it for this action."""
    return seal(session, detail) if action in QUESTION_ACTIONS else detail


def hiding(session: Session) -> bool:
    """Whether a question reads as hidden for this caller: a vault exists and
    its key is not theirs. A sealed value already reads as the placeholder; an
    older plain one must too."""
    from tessellate.core.database_base import LinkReason

    return LinkReason.key_source() is None and _vault_exists(session)


def hiding_among(session: Session, rows) -> bool:  # noqa: ANN001  # audit rows with `action`
    """`hiding`, asked only when `rows` hold a question: a list with none needs no vault lookup
    (the Library's activity, `tests/test_perf_2000.py`'s statement budget)."""
    return any(row.action in QUESTION_ACTIONS for row in rows) and hiding(session)


def shown(action: str, detail, hidden_now: bool):  # noqa: ANN001, ANN201
    """An audit row's `detail` as a reader may show it (`hidden_now` from `hiding`)."""
    return QUESTION_HIDDEN if hidden_now and action in QUESTION_ACTIONS and detail else detail


def hide_runs(db, rows: list[dict]) -> list[dict]:  # noqa: ANN001
    """Chat runs of the in-memory history and the live list, their quoted question hidden while the key is not
    loaded (L-general-973), as `jobrun_log.stored` hides the stored copy. `db` is passed in, as `sweep`'s is:
    importing `deps` here closed an import cycle through jobruns (tests/test_no_import_cycles.py)."""
    quoting = [r for r in rows if r.get("kind") == CHAT_RUN_KIND and " '" in f"{r.get('title') or ''}{r.get('label') or ''}"]
    if not quoting:
        return rows
    with db.session() as session:
        if not hiding(session):
            return rows
    for row in quoting:
        row["title"] = row["label"] = TURN_HIDDEN
        for part in ("log", "lines"):  # a run's own lines can quote it too
            if part in row:
                row[part] = [] if isinstance(row[part], list) else ""
    return rows


def run_log_title(title: str, question) -> str:  # noqa: ANN001
    """A run title as the app log says it: the length, never the words (L-general-804).
    "" (the title itself) for a title that quotes nothing, as a private chat's."""
    words = " ".join(str(question or "").split())
    if not words or " '" not in title:
        return ""
    head = title.split(" '", 1)[0]  # "Answering", "Agent:", "Running <skill>:"
    return f"{head} a question of {len(words)} characters"


def sealed(column):  # noqa: ANN001, ANN201
    """`column` holds ciphertext: its stored head, compared without a LIKE pattern."""
    from tessellate.core import crypto

    return func.substr(column, 1, len(crypto.PREFIX)) == crypto.PREFIX


def matches(value, term: str) -> bool:  # noqa: ANN001
    """A decrypted question matching a search, never its placeholder."""
    return bool(value) and value not in (QUESTION_HIDDEN, TURN_HIDDEN) and term.casefold() in value.casefold()


_PLAIN_AUDIT = text(
    "SELECT id, detail FROM audit_log WHERE action IN ('queried', 'forgot') AND detail IS NOT NULL"
    " AND detail != '' AND detail != :hidden AND substr(detail, 1, :n) != :prefix LIMIT :batch"
)
_PLAIN_TURNS = text(
    "SELECT id, question FROM ask_turns WHERE question IS NOT NULL AND question != '' AND question != :hidden"
    " AND substr(question, 1, :n) != :prefix LIMIT :batch"
)
#: A chat run's title quotes the question as " '...'"; "Private chat" quotes nothing.
_PLAIN_RUNS = text(
    "SELECT run_id, title, label FROM job_run_log WHERE kind = :kind AND instr(title, ' ''') > 0"
    " AND substr(title, 1, :n) != :prefix LIMIT :batch"
)
#: What else quotes a question, one column at a time (L-general-3094): table, its key, the column, which rows.
_PLAIN_COLUMNS = (
    ("ask_turns", "id", "when_phrase", "1"), ("ask_turns", "id", "match_info", "1"),
    ("job_run_log", "run_id", "detail", "kind = 'generation'"), ("job_run_log", "run_id", "lines", "kind = 'generation'"),
    ("activity_runs", "run_id", "name", "kind = 'agent'"), ("activity_runs", "run_id", "detail", "kind != 'job'"),
    ("activity_runs", "run_id", "steps", "kind != 'job'"),
)
_SEAL_RUN = text("UPDATE job_run_log SET title = :title, label = :label WHERE run_id = :id")
_SEAL_AUDIT = text("UPDATE audit_log SET detail = :sealed WHERE id = :id")
_SEAL_TURN = text("UPDATE ask_turns SET question = :sealed WHERE id = :id")


def seal_legacy(db) -> int:  # noqa: ANN001  # the notebook's Database (deps.get_db())
    """Seal every question an older version (or a vault set up later) left
    plain, `BATCH` rows per commit; returns how many. Needs the key
    (`vault.key()`), read again per batch, so a lock part way stops the sweep
    and the next grant carries on. Raw SQL: the space hook would narrow an
    ORM read of `ask_turns` to one space, and the value is the same text.
    `db` is passed in: importing `deps` here closed an import cycle through
    jobruns (tests/test_no_import_cycles.py)."""
    from tessellate.core import crypto, vault

    sealed = 0
    with db.session() as session:
        if not vault.exists(session):
            return 0
        for find, write in ((_PLAIN_AUDIT, _SEAL_AUDIT), (_PLAIN_TURNS, _SEAL_TURN)):
            hidden = QUESTION_HIDDEN if find is _PLAIN_AUDIT else TURN_HIDDEN
            while (key := vault.key()) is not None:
                rows = session.execute(
                    find, {"hidden": hidden, "n": len(crypto.PREFIX), "prefix": crypto.PREFIX, "batch": BATCH}
                ).all()
                if not rows:
                    break
                session.execute(write, [{"id": row_id, "sealed": crypto.encrypt(key, words)} for row_id, words in rows])
                session.commit()
                sealed += len(rows)
        while (key := vault.key()) is not None:
            found = {"kind": CHAT_RUN_KIND, "n": len(crypto.PREFIX), "prefix": crypto.PREFIX, "batch": BATCH}
            rows = session.execute(_PLAIN_RUNS, found).all()
            if not rows:
                break
            session.execute(_SEAL_RUN, [
                {"id": run_id, "title": crypto.encrypt(key, title), "label": crypto.encrypt(key, label or "")}
                for run_id, title, label in rows
            ])
            session.commit()
            sealed += len(rows)
        for table, key_name, column, where in _PLAIN_COLUMNS:
            find = text(
                f"SELECT {key_name}, {column} FROM {table} WHERE {where} AND {column} NOT IN ('', '[]', '{{}}', 'null', :hidden)"  # noqa: S608
                f" AND substr({column}, 1, :n) != :prefix LIMIT :batch"
            )
            write = text(f"UPDATE {table} SET {column} = :sealed WHERE {key_name} = :id")  # noqa: S608  # the names above, never input
            while (key := vault.key()) is not None:
                rows = session.execute(find, {"hidden": TURN_HIDDEN, "n": len(crypto.PREFIX), "prefix": crypto.PREFIX, "batch": BATCH}).all()
                if not rows:
                    break
                session.execute(write, [{"id": row_id, "sealed": crypto.encrypt(key, words)} for row_id, words in rows])
                session.commit()
                sealed += len(rows)
    return sealed
