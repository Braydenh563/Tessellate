"""One rule of what the table reader reads, for every kind (L-chat-7400): a private thing is neither counted nor said,
in Chat or in Statistics, but inside its own open private space. Shut, open and asked from outside, and inside."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.ai import query_answer, query_kinds
from tessellate.core import spacelock, vault
from tests._clock import pin_clock
from tests.test_parity_1110 import stream

PASSWORD = "testpassword123"
NOW = dt.datetime(2026, 12, 13, 10, 0)
SECRET = "quokka"
QUESTIONS = ("list my notes", "documents as a table", "from most words to fewest, my documents", "reminders as a table with their documents",
             "list my reminders", "reminders in reverse order", "what is my next reminder", "goals by target date", "goals by newest first", "list my goals",
             "list my boards", "list my contacts", "list my bookmarks", "list my spaces", "list my tags")


@pytest.fixture
def notebook(client, session, monkeypatch):
    """One ordinary thing of each kind, and one of each in a private space."""
    pin_clock(monkeypatch, NOW)
    spacelock.close_all()
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]

    def made(path: str, inside: str, body: dict):  # noqa: ANN202
        got = client.post(path, json=body, headers={"X-Workspace-ID": inside} if inside else {})
        assert got.status_code < 300, f"{path}: {got.text}"
        return got.json()["id"]

    def fill(word: str, inside: str = "") -> None:
        note = made("/entries", inside, {"content": f"# {word.title()} note\n\nBody of it.", "tags": [f"{word}tag"]})
        document = made("/documents", inside, {"title": f"{word.title()} page", "content": "word " * 40})
        made("/reminders", inside, {"text": f"Ring about {word}", "document_id": document, "due_at": "2026-12-20T09:00:00"})
        made("/reminders", inside, {"text": f"Post the {word} parcel", "entry_id": note, "due_at": "2026-12-14T08:00:00"})
        made("/goals", inside, {"title": f"Finish the {word} fence", "target_date": "2026-12-30"})
        made("/contacts", inside, {"name": f"{word.title()} Jones"})
        made("/bookmarks", inside, {"url": f"https://example.org/{word}", "title": f"{word.title()} site"})
        made("/whiteboard/boards", inside, {"name": f"{word.title()} board"})

    fill("harbour")
    hidden = made("/spaces", "", {"name": "Quokka room", "is_private": True})
    unlocked = client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    assert unlocked.status_code == 200
    fill(SECRET, hidden)
    session.expire_all()
    yield client, hidden
    spacelock.close_all()


def _ask(client, question: str, space: str) -> tuple[str, str]:  # noqa: ANN001
    head = {"X-Workspace-ID": space} if space else {}
    client.headers.pop("X-Workspace-ID", None)
    client.headers.update(head)
    said = stream(client, question, use_tools=True)["text"], client.post("/statistics/ask", json={"question": question}).text
    client.headers.pop("X-Workspace-ID", None)
    return said


def _leaks(said: str, question: str) -> bool:
    return SECRET in said.lower().replace(question.lower(), "")


@pytest.mark.parametrize("state", ["shut", "outside", "all"])
def test_nothing_private_is_said_from_outside_it(notebook, state):
    client, _hidden = notebook
    if state == "shut":
        spacelock.close_all()
        vault.close()
    for question in QUESTIONS:
        for said in _ask(client, question, "all" if state == "all" else ""):
            assert not _leaks(said, question), (question, said)


def test_inside_its_own_space_it_is_all_read(notebook):
    client, hidden = notebook
    for question in QUESTIONS:
        if question == "list my spaces":
            continue
        chat, stats = _ask(client, question, hidden)
        assert SECRET in chat.lower(), (question, chat)
        assert SECRET in stats.lower(), (question, stats)


@pytest.mark.parametrize("state", ["outside", "shut", "inside"])
def test_every_kind_by_its_rows(notebook, session, state):
    client, hidden = notebook
    if state == "shut":
        spacelock.close_all()
        vault.close()
    session.info["workspace_id"] = hidden if state == "inside" else "default"
    with vault.acting_for(client.headers["X-Auth-Token"]):
        book = query_kinds.book(session, NOW)
        for kind in query_kinds.KINDS:
            held = str([{k: v for k, v in row.items() if k in ("_title", "note", "notes", "space", "tags", "text")} for row in book.rows(kind)]).lower()
            if state != "inside":
                assert SECRET not in held, (kind, held)
            elif kind in ("note", "reminder", "document", "board", "goal", "contact", "bookmark", "space", "tag"):
                assert SECRET in held, (kind, held)


def test_a_reminder_on_a_private_note_is_neither_counted_nor_said(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    note = client.post("/entries", json={"content": "Kept close."}).json()["id"]
    client.post("/reminders", json={"text": "Water the plants", "due_at": "2026-12-20T09:00:00"})
    client.post("/reminders", json={"text": "Zanzibar", "entry_id": note, "due_at": "2026-12-14T08:00:00"})
    closed = client.post(f"/entries/{note}/privacy", json={"private": True})
    assert closed.status_code == 200
    session.expire_all()
    with vault.acting_for(client.headers["X-Auth-Token"]):
        assert query_answer.answer("how many reminders do I have", session, NOW).value == 1
        for question in ("what is my next reminder", "list my reminders"):
            said = query_answer.answer(question, session, NOW).text
            assert "Water the plants" in said and "private note" not in said.lower(), said


def test_the_last_of_a_run_skipped_to_is_numbered(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for word in ("One", "Two", "Three"):
        client.post("/entries", json={"content": f"{word} thing."})
    said = query_answer.answer("skip the first 2 and show me the next 3 notes", session, NOW).text
    assert said.startswith("Notes 3 to 3 of 3"), said
