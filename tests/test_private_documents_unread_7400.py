"""A private document is never read, named or counted by the readers of the notebook's own tables, in Chat or in
Statistics, with the vault open or shut (L-chat-7400): made private itself, made in a private space, or moved into one.
Nor is what a reminder on one says."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.ai import query_answer, query_kinds
from tessellate.core import spacelock, vault
from tessellate.core.database import Document
from tessellate.entry import private_space
from tests._clock import pin_clock
from tests.test_parity_1110 import stream

PASSWORD = "testpassword123"
NOW = dt.datetime(2026, 12, 13, 10, 0)
#: In the title, the text, the file's name and the reminder of each private one, and nowhere else.
SECRETS = ("quokka", "wombat", "numbat", "bilby")
LISTS = ("list my documents", "my documents by words", "documents as a table", "documents by edited date", "my newest document", "my longest document", "what was the last document I edited",
         "documents I made this month", "documents with more than 2 words", "list my code files", "everything I made this month", "list my reminders", "reminders as a table with their documents",
         "reminders on a document", "average words per document", "documents by space", "which space has the most documents", "total words in my documents")
NAMED = ("how many words are in {}", "when did I make {}", "when did I edit {}", "documents about {}", "documents called {}", "what is in {}", "tell me about {}", "is there a document called {}",
         "reminders about {}", "when is my {} reminder", "which space is {} in")


@pytest.fixture(params=["open", "shut"])
def asked(client, session, monkeypatch, request):
    """One ordinary document and four private ones, and both boxes asked from outside the private space."""
    pin_clock(monkeypatch, NOW)
    spacelock.close_all()
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]

    def made(path: str, inside: str = "", **body) -> int | str:
        got = client.post(path, json=body, headers={"X-Workspace-ID": inside} if inside else {})
        assert got.status_code < 300, got.text
        return got.json()["id"]

    def document(word: str, inside: str = "", **more) -> int:
        row = made("/documents", inside, title=f"{word.title()} page", content=f"The {word} body, " + "word " * 40, **more)
        made("/reminders", inside, text=f"Ring about {word}", document_id=row, due_at="2026-12-20T09:00:00")
        return row

    made("/documents", title="Harbour page", content="Five plain words of it.")
    hidden = made("/spaces", name="Hidden", is_private=True)
    unlocked = client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    assert unlocked.status_code == 200
    flagged, code, moved = document("quokka"), document("bilby", file_type="py"), document("numbat")
    document("wombat", hidden)
    put = client.post(f"/spaces/{hidden}/move", json={"kind": "document", "ids": [moved]})
    assert put.status_code == 200
    session.expire_all()
    with vault.acting_for(client.headers["X-Auth-Token"]):
        for row in (flagged, code):
            private_space.switch(session, session.get(Document, row), True)
        session.commit()
    if request.param == "shut":
        spacelock.close_all()
        vault.close()
    session.expire_all()
    session.info["as"] = client.headers["X-Auth-Token"]
    yield lambda question: stream(client, question, use_tools=True)["text"] + "\n" + client.post("/statistics/ask", json={"question": question}).text
    spacelock.close_all()


def _told(said: str, question: str) -> list[str]:
    """The private words said that the question did not say itself: Statistics sends the question back with its answer."""
    said = said.lower()
    return [w for w in SECRETS if w in said and w not in question.lower()] + [s for s in ("ring about", " body, word") if s in said]


@pytest.mark.parametrize("question", LISTS)
def test_no_list_or_figure_holds_one(asked, question):
    assert not _told(said := asked(question), question), said


@pytest.mark.parametrize("question", NAMED)
def test_none_is_told_by_its_name(asked, question):
    for word in SECRETS:
        said = asked(question.format(word))
        assert not _told(said, question.format(word)), said
        assert "43 words" not in said and "20 December" not in said, said


def test_the_ordinary_one_is_the_only_one(asked, session):
    """The questions above do reach the documents: one is found, counted and named."""
    assert "Harbour page" in asked("list my documents")
    with vault.acting_for(session.info["as"]):
        assert [row["_title"] for row in query_kinds.book(session, NOW).rows("document")] == ["Harbour page"]
        assert query_answer.answer("how many documents do I have", session, NOW).value == 1
