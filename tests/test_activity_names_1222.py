"""Runs the endpoints: an Activity row names what the run worked on and never a
locked private note (owner, 2026-12-22: "Note 110 filed in Uncategorised")."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from tessellate.core import activity, crypto, jobruns, run_about, run_chat, vault
from tessellate.core.database import Conversation, Entry, JobRunLog
from tessellate.core.database_models_more import Document
from tests._clock import SUITE_NOW, pin_clock
from tests.test_process_ledger import _wait_for
from tests.test_question_seal_review_637 import CANARY, PASS, _stream

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _clean():
    activity.clear()
    jobruns.clear_live()
    jobruns.clear_finished()
    yield
    activity.clear()
    jobruns.clear_live()
    jobruns.clear_finished()


def _run(kind: str, *about, title: str = "", result: str = "", fail: str = "", **kw) -> None:
    with jobruns.job_run(kind, title=title, persist=False, **kw) as run:
        run.about = [list(pair) for pair in about]
        run.say("Asked tiny about the plumber.")
        run.result = result
        if fail:
            run.fail(fail)


def _add(session, row):
    session.add(row)
    session.commit()
    return row


def _history(client) -> dict:
    return client.get("/activity/history").json()["runs"][0]


def test_a_filed_note_is_named_and_can_be_opened(client, session):
    note = _add(session, Entry(content="# Shopping list\n\nmilk"))
    _run("file-entry", ("note", note.id), title="Filing a note", result="Filed in Errands, with no model")
    for row in (_history(client), client.get("/activity").json()["finished"][0]):
        assert row["about"] == [{"kind": "note", "id": note.id, "name": "Shopping list"}]
    #: Read when it is drawn, so a renamed note reads by its name now.
    note.content = "# Weekly shop"
    session.commit()
    assert _history(client)["about"][0]["name"] == "Weekly shop"


def test_a_board_a_document_and_a_chat_are_named_too(client, session):
    board = _add(session, Entry(content="# Kitchen plan", is_board=True))
    document = _add(session, Document(title="Lease", content="words"))
    chat = _add(session, Conversation(title="About mice", messages="[]"))
    _run("generation", ("board", board.id), ("document", document.id), ("chat", chat.id), title="All three")
    assert [(a["kind"], a["name"]) for a in _history(client)["about"]] == [
        ("board", "Kitchen plan"), ("document", "Lease"), ("chat", "About mice"),
    ]


def test_a_private_note_is_never_named_while_locked(client, session):
    vault.set_key(crypto.new_dek())
    note = _add(session, Entry(content="# ZEBRAQUARTZ\n\nwords", is_private=True))
    _run("file-entry", ("note", note.id), title="Filing a note", result="Filed in Quagmire, by Atlas")
    row = _history(client)
    assert row["about"][0]["name"] == "ZEBRAQUARTZ" and row["result"] == "Filed in Quagmire, by Atlas"
    vault.close()
    for path in ("/activity", "/activity/history"):
        body = client.get(path).text
        assert "ZEBRAQUARTZ" not in body and "Quagmire" not in body and "plumber" not in body
    assert _history(client)["about"] == [{"kind": "note", "id": None, "name": "A private note"}]


def test_a_private_document_is_never_named_while_locked(client, session):
    vault.set_key(crypto.new_dek())
    document = _add(session, Document(title="ZEBRAQUARTZ", content="words", is_private=True))
    _run("generation", ("document", document.id), title="Reviewing a document")
    vault.close()
    assert "ZEBRAQUARTZ" not in client.get("/activity").text + client.get("/activity/history").text
    assert _history(client)["about"][0]["id"] is None


def test_a_chats_title_is_not_said_while_locked(ai_client, session):
    """A chat is titled with its first question, which the run's own title hides while locked."""
    vault.close()
    vault.create(session, PASS)
    chat = _add(session, Conversation(title="ZEBRAQUARTZ3", messages="[]"))
    _run("generation", ("chat", chat.id), title="Answering a question")
    vault.close()
    assert "ZEBRAQUARTZ3" not in ai_client.get("/activity").text + ai_client.get("/activity/history").text
    assert _history(ai_client)["about"] == [{"kind": "chat", "id": chat.id, "name": "A chat"}]


def test_a_run_about_something_this_caller_cannot_see_keeps_its_result_to_itself(client):
    _run("file-entry", ("note", 99999), title="Filing a note", result="Filed in Quagmire, by Atlas")
    for path in ("/activity", "/activity/history"):
        body = client.get(path).text
        assert "Quagmire" not in body and "plumber" not in body


def test_a_private_note_is_not_offered_try_again(client, session):
    """`POST /entries/{id}/reevaluate` refuses a private note, open vault or not."""
    vault.set_key(crypto.new_dek())
    note = _add(session, Entry(content="# Mine", is_private=True))
    _run("file-entry", ("note", note.id), fail="The model stopped.")
    assert _history(client)["retry"] == ""


def test_a_locked_panel_does_not_say_a_chat_question(ai_client, session, fake_ollama):
    vault.close()
    vault.create(session, PASS)
    session.commit()
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)
    vault.close()
    assert "ZEBRAQUARTZ3" not in ai_client.get("/activity").text + ai_client.get("/activity/history").text


def test_a_binned_note_keeps_its_name_and_offers_nothing_to_open(client, session, monkeypatch):
    from tessellate.core.database import utcnow

    pin_clock(monkeypatch, SUITE_NOW)
    note = _add(session, Entry(content="# Old", deleted_at=utcnow()))
    _run("file-entry", ("note", note.id), title="Filing a note")
    assert _history(client)["about"] == [{"kind": "note", "id": None, "name": "Old"}]
    _run("file-entry", ("note", 99999), title="Filing another")
    assert _history(client)["about"] == []


def test_a_saved_answer_opens_its_chat(ai_client, session, fake_ollama):
    fake_ollama.librarian_reply = "A mouse."
    _stream(ai_client, "what is a mouse")
    made = ai_client.post("/conversations", json={"question": "what is a mouse", "answer": "A mouse."}).json()
    row = _history(ai_client)
    assert row["about"] == [{"kind": "chat", "id": made["id"], "name": made["title"]}] and row["yours"]


def test_a_chat_saved_while_it_streams_is_linked_when_it_ends():
    with jobruns.job_run("generation", title="Agent: 'plan a trip'", persist=False) as run:
        run_chat.saved("plan a trip", 7)
        run_chat.saved("another question", 8)
    assert run.about == [["chat", 7]] and jobruns.finished()[0]["about"] == [["chat", 7]]


def test_merged_runs_keep_every_note_they_were_about():
    for n in (1, 2, 1):
        _run("embed-entry", ("note", n), title="Updating a note's search vector")
    [row] = jobruns.finished()
    assert row["count"] == 3 and row["about"] == [["note", 1], ["note", 2]]
    assert len(run_about.joined([["note", n] for n in range(40)], [])) == run_about.KEEP


def test_a_row_says_whose_it_is_what_it_folds_into_and_how_to_try_again(client, session):
    note = _add(session, Entry(content="# Shopping list"))
    _run("backup", fail="The disk is full.", origin="schedule")
    row = _history(client)
    assert row["retry"] == "/jobs/passes/backup/run" and not row["yours"] and row["fold"] == ""
    _run("file-entry", ("note", note.id), fail="The model stopped.")
    assert _history(client)["retry"] == f"/entries/{note.id}/reevaluate"
    _run("export", origin="you", fail="No room.")
    row = _history(client)
    assert row["yours"] and row["retry"] == ""
    _run("embeddings-backfill", origin="schedule", result="read 2 notes")
    assert _history(client)["fold"] == "Kept search up to date"


def test_the_filing_job_says_what_it_did_without_a_number(client, session):
    from tessellate.entry import filing_background

    note = _add(session, Entry(content="# Boiler\n\nservice in May", filing_state="pending"))
    filing_background._queue_filing(note)
    _wait_for(lambda: any(r["kind"] == "file-entry" for r in jobruns.finished()))
    row = next(r for r in client.get("/activity/history").json()["runs"] if r["kind"] == "file-entry")
    assert row["title"] == "Filing a note" and row["about"] == [{"kind": "note", "id": note.id, "name": "Boiler"}]
    assert row["result"].startswith("Filed in ") and "note " not in row["result"]


def test_the_migration_turns_a_stored_note_number_into_a_link(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    spec = importlib.util.spec_from_file_location("run_about_migration", ROOT / "migrations/versions/d3b7e1f9a5c4_run_about.py")
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with engine.begin() as bind:
        bind.execute(sa.text("CREATE TABLE job_run_log (run_id VARCHAR(40) PRIMARY KEY, detail VARCHAR(400) NOT NULL)"))
        for run_id, detail in (
            ("a", "note 110 filed in Uncategorised with no model"), ("b", "note 7 re-read, category kept"), ("c", "note vectors are fine"),
        ):
            bind.execute(sa.text("INSERT INTO job_run_log VALUES (:r, :d)"), {"r": run_id, "d": detail})
        with Operations.context(MigrationContext.configure(bind)):
            migration.upgrade()
            migration.upgrade()
        kept = {r: (json.loads(a), d) for r, d, a in bind.execute(sa.text("SELECT run_id, detail, about FROM job_run_log"))}
    assert kept["a"] == ([["note", 110]], "Filed in Uncategorised, with no model")
    assert kept["b"] == ([["note", 7]], "Re-read, category kept")
    assert kept["c"] == ([], "note vectors are fine")


def test_the_log_stores_ids_only(client, session):
    note = _add(session, Entry(content="# Shopping list"))
    _run("file-entry", ("note", note.id), title="Filing a note")
    row = session.get(JobRunLog, jobruns.finished()[0]["run_id"])
    assert row is not None and row.about == [["note", note.id]] and "Shopping" not in f"{row.title}{row.detail}{row.lines}"
