"""The review of the question seal (L-general-637, L-general-804).

Hub decision 2026-12-20: with no vault there is no key and the notes are plain
too, so a question is kept as before and Ask again works; with a vault every
copy of the question (the audit row, the Ask history row) is sealed, old plain
rows are sealed by the sweep after a grant and read as hidden while locked, a
lock between the log write and the commit degrades to 'question hidden' rather
than failing the turn, and Activity search reads sealed questions while
unlocked. Fake transport; no clock is read by the code under test.
"""

from __future__ import annotations

import json
import logging

import pytest
from sqlalchemy import text

from tessellate.core import crypto, deps, events, question_seal, read_counts, vault
from tessellate.core.database import AskTurn
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import manager

CANARY = "What did Dr Hollowell say about ZEBRAQUARTZ3?"
HIDDEN = "question hidden"
PASS = "test-passphrase"


def _stream(client, question, **body):
    with client.stream("POST", "/chat/stream", json={"question": question, "notes_only": True, **body}) as r:
        for line in r.iter_lines():
            if line.strip():
                json.loads(line)


def _raw(session, sql: str) -> list[str]:
    session.expire_all()
    return [row[0] or "" for row in session.execute(text(sql)).all()]


def _asked(client, q: str = "") -> list[str]:
    items = client.get("/library", params={"q": q} if q else None).json()
    items = items.get("items", items) if isinstance(items, dict) else items
    return [i["preview"] for i in items if i.get("kind") == "activity" and i["title"].startswith("Asked")]


def _recent(client) -> list[str]:
    return client.get("/chat/recent").json()


def _history(client, q: str = "") -> list[str]:
    turns = client.get("/ask-history", params={"q": q} if q else None).json()["turns"]
    return [t["question"] for t in turns]


def _plain_row(session, detail: str = CANARY) -> None:
    """A row an older version wrote: the question in the clear."""
    session.execute(
        text("INSERT INTO audit_log (action, entity_type, detail, actor, created_at) VALUES ('queried', 'chat', :d, 'user', '2026-12-01 10:00:00')"),
        {"d": detail},
    )
    session.commit()


@pytest.fixture
def open_vault(session):
    vault.close()
    vault.create(session, PASS)
    session.commit()
    yield
    vault.close()


def test_with_no_vault_the_question_is_kept_and_offered_again(ai_client, fake_ollama, session):
    vault.close()
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)

    assert _raw(session, "SELECT detail FROM audit_log WHERE action = 'queried'") == [CANARY]
    assert _recent(ai_client) == [CANARY]


def test_an_old_plain_row_is_hidden_while_locked_and_sealed_after_unlock(ai_client, session, open_vault):
    _plain_row(session)
    vault.close()

    assert _recent(ai_client) == []
    assert _asked(ai_client) == [HIDDEN]
    assert _asked(ai_client, "ZEBRAQUARTZ3") == []

    assert vault.open_with(session, PASS)
    assert question_seal.seal_legacy(deps.get_db()) == 1
    raw = _raw(session, "SELECT detail FROM audit_log WHERE action = 'queried'")
    assert len(raw) == 1 and crypto.is_encrypted(raw[0])
    assert _recent(ai_client) == [CANARY]


def test_the_sweep_seals_an_old_plain_ask_history_question(session, open_vault):
    session.execute(
        text(
            "INSERT INTO ask_turns (question, answer, raw_result_ids, search_mode, when_phrase, match_info, connected_ids,"
            " grounding, composed, pinned, workspace_id, created_at)"
            " VALUES (:q, 'An answer', '[]', '', '', '{}', '[]', '[]', 0, 0, 'default', '2026-12-01 10:00:00')"
        ),
        {"q": CANARY},
    )
    session.commit()
    question_seal.seal_legacy(deps.get_db())

    raw = _raw(session, "SELECT question FROM ask_turns")
    assert len(raw) == 1 and crypto.is_encrypted(raw[0])


def test_an_ask_history_question_is_sealed_whenever_a_vault_exists(ai_client, fake_ollama, session, open_vault):
    manager.create_entry(session, "Dr Hollowell said ZEBRAQUARTZ3 is fine")
    session.commit()
    fake_ollama.librarian_reply = "Dr Hollowell said it is fine."
    _stream(ai_client, CANARY)

    raw = _raw(session, "SELECT question FROM ask_turns")
    assert raw and all(crypto.is_encrypted(q) for q in raw)
    assert _history(ai_client) == [CANARY]
    assert _history(ai_client, "zebraquartz3") == [CANARY]


def test_the_log_line_names_the_length_not_the_words(ai_client, fake_ollama, open_vault, caplog):
    fake_ollama.librarian_reply = "Nothing found."
    with caplog.at_level(logging.DEBUG):  # a repeated run title logs at DEBUG (`jobrun_log.level`)
        _stream(ai_client, CANARY)

    said = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("tessellate"))
    assert "ZEBRAQUARTZ3" not in said
    assert f"question of {len(CANARY)} characters" in said
    assert "Answering a question of" in said  # the run's own start and end lines


def test_a_lock_between_the_log_write_and_the_commit_stores_question_hidden(session, open_vault):
    manager.log_action(session, "queried", "chat", detail=CANARY)
    vault.close()
    session.commit()

    assert _raw(session, "SELECT detail FROM audit_log WHERE action = 'queried'") == [HIDDEN]


def test_a_lock_mid_turn_does_not_fail_the_turn(ai_client, fake_ollama, session, open_vault, monkeypatch):
    note = manager.create_entry(session, "Dr Hollowell said ZEBRAQUARTZ3 is fine")
    session.commit()
    real = manager.log_action

    def log_then_lock(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        row = real(*args, **kwargs)
        vault.close()
        return row

    monkeypatch.setattr(manager, "log_action", log_then_lock)
    fake_ollama.librarian_reply = "Dr Hollowell said it is fine."
    _stream(ai_client, "what did Dr Hollowell say about ZEBRAQUARTZ3")
    read_counts.settle()  # a question's reads are written off the request

    assert _raw(session, "SELECT detail FROM audit_log WHERE action = 'queried'") == [HIDDEN]
    assert session.execute(text("SELECT access_count FROM entries WHERE id = :i"), {"i": note.id}).scalar() >= 1
    forgot = ai_client.delete("/chat/recent", params={"question": CANARY})
    assert forgot.status_code == 200


def test_activity_search_finds_a_sealed_question_while_unlocked(ai_client, fake_ollama, open_vault):
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)

    assert _asked(ai_client, "zebraquartz3") == [CANARY]
    assert _asked(ai_client, "mmenc") == []


def test_activity_search_never_matches_the_placeholder(ai_client, fake_ollama, session, open_vault):
    vault.close()
    _stream(ai_client, "a question asked while locked")

    assert HIDDEN in _raw(session, "SELECT detail FROM audit_log WHERE action = 'queried'")
    assert _asked(ai_client, "hidden") == []


def test_a_question_inside_a_write_scope_gets_its_own_sealed_row(session, open_vault):
    @events.writes("entry", "created")
    def write():  # noqa: ANN202
        manager.log_action(session, "created", "entry", 1, "a note")
        manager.log_action(session, "queried", "chat", detail=CANARY)

    write()
    session.commit()

    dump = "\n".join(_raw(session, "SELECT COALESCE(detail, '') || ' ' || COALESCE(payload, '') FROM audit_log"))
    assert "ZEBRAQUARTZ3" not in dump
    assert session.query(AuditLog).filter_by(action="queried").one().detail == CANARY
    assert session.query(AskTurn).count() == 0


def test_the_grant_sweep_seals_an_old_plain_question(client, session):
    from tessellate.entry import private_files

    from tessellate.core import jobs

    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    jobs.join_threads()  # the setup's own grant sweep, which holds the one-at-a-time lock while it runs
    _plain_row(session)
    private_files._sweep(token)

    raw = _raw(session, "SELECT detail FROM audit_log WHERE action = 'queried'")
    assert len(raw) == 1 and crypto.is_encrypted(raw[0])
