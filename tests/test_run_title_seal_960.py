"""A chat run's stored title is sealed once a vault exists (L-general-960).

The History tab keeps every finished run across restarts (`job_run_log`); a
chat run's title and label quote the question ("Answering 'what did...'"), so
with a vault they go in sealed, read back while the key is loaded and as the
placeholder while it is not. An older plain row is hidden while locked and
sealed by the sweep after a grant (`question_seal.seal_legacy`). With no vault
the title is kept as before (hub decision 2026-12-20). Fake transport.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tessellate.core import crypto, deps, jobrun_log, jobruns, question_seal, vault

from tests.test_question_seal_review_637 import CANARY, PASS, _raw, _stream

WORD = "ZEBRAQUARTZ3"


@pytest.fixture
def open_vault(session):
    vault.close()
    vault.create(session, PASS)
    session.commit()
    yield
    vault.close()


def _chat_rows(session) -> list[str]:
    return _raw(session, "SELECT title || '|' || label FROM job_run_log WHERE kind = 'generation'")


def _stored_titles() -> list[str]:
    """What the History tab reads back after a restart (the ring empty)."""
    rows = jobrun_log.stored(50, deps.get_db(), set())
    return [f"{r['title']}|{r['label']}" for r in rows if r["kind"] == "generation"]


def _old_plain_row(session) -> None:
    session.execute(
        text(
            "INSERT INTO job_run_log (run_id, kind, title, label, origin, why, outcome, detail, started, ended, count, lines, logged_at)"
            " VALUES ('run-old', 'generation', :t, :t, 'you', '', 'completed', '', 1.0, 2.0, 1, '[]', '2026-12-19 10:00:00')"
        ),
        {"t": f"Answering '{CANARY[:40]}'"},
    )
    session.commit()


def test_with_a_vault_the_stored_title_and_label_are_sealed(ai_client, fake_ollama, session, open_vault):
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)

    raw = _chat_rows(session)
    assert raw and WORD not in "".join(raw)
    assert all(crypto.is_encrypted(part) for row in raw for part in row.split("|"))
    stored = _stored_titles()
    assert stored and all(WORD in part for row in stored for part in row.split("|"))
    assert any(WORD in run["title"] for run in jobruns.finished())  # the screen keeps the words


def test_locked_a_sealed_title_reads_as_the_placeholder(ai_client, fake_ollama, session, open_vault):
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)
    vault.close()

    assert set(_stored_titles()) == {f"{question_seal.TURN_HIDDEN}|{question_seal.TURN_HIDDEN}"}


def test_with_no_vault_the_title_is_kept_as_before(ai_client, fake_ollama, session):
    vault.close()
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)

    raw = _chat_rows(session)
    assert raw and all(WORD in row for row in raw)


def test_an_old_plain_title_is_hidden_while_locked_and_sealed_by_the_sweep(session, open_vault):
    _old_plain_row(session)
    vault.close()
    assert _stored_titles() == [f"{question_seal.TURN_HIDDEN}|{question_seal.TURN_HIDDEN}"]

    assert vault.open_with(session, PASS)
    question_seal.seal_legacy(deps.get_db())
    raw = _chat_rows(session)
    assert len(raw) == 1 and all(crypto.is_encrypted(part) for part in raw[0].split("|"))
    old = f"Answering '{CANARY[:40]}'"
    assert _stored_titles() == [f"{old}|{old}"]


def test_a_run_title_that_quotes_nothing_is_left_alone_by_the_sweep(session, open_vault):
    session.execute(
        text(
            "INSERT INTO job_run_log (run_id, kind, title, label, origin, why, outcome, detail, started, ended, count, lines, logged_at)"
            " VALUES ('run-p', 'generation', 'Private chat', 'Private chat', 'you', '', 'completed', '', 1.0, 2.0, 1, '[]', '2026-12-19 10:00:00')"
        )
    )
    session.commit()
    question_seal.seal_legacy(deps.get_db())

    assert _chat_rows(session) == ["Private chat|Private chat"]
