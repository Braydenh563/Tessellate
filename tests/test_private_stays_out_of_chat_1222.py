"""A private note, document, file or picture never reaches the model from a chat, and the answer says so
(audit 1222 A1 and B1). Fake transport only."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import select, update

from tessellate.ai import private_asks
from tessellate.core import ai_reads, deps, vault
from tessellate.core.database import Attachment, Document, Entry, MediaUpload
from tests.test_private_spaces_round2 import _in, _signed_in, _space, _unlock

SECRET = "Quokkatown station locker 88"
OTHER = "Sourdough wants a long proof"
STAYS = "stay out of chat"


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _note(client, text, private=False) -> int:
    made = client.post("/entries", json={"content": text}).json()["id"]
    if private:
        reply = client.post(f"/entries/{made}/privacy", json={"private": True})
        assert reply.status_code == 200
    return made


def _private_document(client, title="Will") -> int:
    made = client.post("/documents", json={"title": title, "content": SECRET}).json()["id"]
    with deps.get_db().session() as s:
        s.execute(update(Document).where(Document.id == made).values(is_private=True))
        s.commit()
    return made


def _said(client, question, **fields) -> tuple[str, dict]:
    model = deps.get_ollama()  # what filing sent while a note was still ordinary is not this turn's
    model.chat_calls.clear()
    model.tool_rounds.clear()
    events = [json.loads(line) for line in client.post("/chat/stream", json={"question": question, **fields}).text.splitlines() if line.strip()]
    return "".join(e.get("delta") or "" for e in events if e.get("type") == "answer"), next(e for e in events if e.get("type") == "meta")


def _sent(fake) -> str:
    return json.dumps([fake.chat_calls, fake.tool_rounds], default=str)


@pytest.fixture(params=["model", "none"])
def either(request, app_state):
    """The same client with a model up, and with none."""
    return request.getfixturevalue("ai_client" if request.param == "model" else "client")


def test_a_private_note_attached_is_said_to_be_left_out(either):
    _note(either, OTHER)
    note = _note(either, SECRET, private=True)
    said, meta = _said(either, "summarise this note", note_ids=[note])
    assert said == "That note is private. Private notes stay out of chat, so I have not read it."
    assert meta["raw_results"] == []


def test_the_answer_in_one_piece_says_it_too(either):
    note = _note(either, SECRET, private=True)
    reply = either.post("/chat", json={"question": "summarise this note", "note_ids": [note]})
    assert STAYS in reply.json()["ai_response"]


@pytest.mark.parametrize("how", ["attached", "open"])
def test_a_private_document_never_reaches_the_model(either, fake_ollama_of, how):
    document = _private_document(either)
    fields = {"document_ids": [document]} if how == "attached" else {"open_document_id": document}
    said, _ = _said(either, "summarise this", **fields)
    assert said == "That document is private. Private documents stay out of chat, so I have not read it."
    assert SECRET not in _sent(fake_ollama_of) + said


@pytest.fixture()
def fake_ollama_of(either):  # noqa: ARG001 - after the client, which sets the provider
    return deps.get_ollama()


@pytest.mark.parametrize("question", ["what's in my Last Will document", "what documents do I have", "tell me about Quokkatown"])
def test_no_other_door_reads_a_private_document(either, fake_ollama_of, question):
    _private_document(either, "Last Will")
    said, meta = _said(either, question)
    assert SECRET not in _sent(fake_ollama_of) + said + json.dumps(meta)
    assert "Last Will" not in said


@pytest.mark.parametrize("tool, args", [("get_document", {"document_id": 1}), ("list_documents", {}), ("list_documents", {"query": "Quokkatown"})])
def test_no_tool_reads_a_private_document(client, session, tool, args):
    from tessellate.ai.tools import execute_tool

    assert _private_document(client) == 1
    assert "locker 88" not in json.dumps(execute_tool(session, tool, args), default=str)
    assert session.info.get(ai_reads.FOR_AI) is None


def test_the_person_still_reads_their_own(client):
    document = _private_document(client)
    assert client.get(f"/documents/{document}").json()["content"] == SECRET
    _said(client, "hello")
    assert client.get(f"/documents/{document}").json()["content"] == SECRET


def test_a_private_note_beside_a_readable_one_leaves_the_readable_one(ai_client, fake_ollama):
    ids = [_note(ai_client, OTHER), _note(ai_client, SECRET, private=True)]
    said, _ = _said(ai_client, "summarise these", note_ids=ids)
    assert STAYS not in said
    assert OTHER in _sent(fake_ollama) and SECRET not in _sent(fake_ollama)


@pytest.mark.parametrize("question", [
    "what does my private note say?", "what do my private notes say", "read my private notes", "can you see my private notes",
    "summarise my private note", "what is in my private notes", "show me the private notes", "do you read my private notes",
])
def test_a_question_about_private_notes_gets_the_true_answer(either, fake_ollama_of, question):
    _note(either, OTHER)
    note = _note(either, SECRET, private=True)
    said, meta = _said(either, question)
    assert said == f"I never read private notes. You have 1: [open it](#/notes/{note})."
    assert meta["raw_results"] == [] and OTHER not in _sent(fake_ollama_of)


def test_the_trail_says_nothing_was_searched(either):
    _note(either, SECRET, private=True)
    text = either.post("/chat/stream", json={"question": "what does my private note say?"}).text
    trail = [step["text"] for e in map(json.loads, text.splitlines()) for step in (e["lines"] if e.get("type") == "why" else [])]
    assert private_asks.STEP in trail
    assert not [line for line in trail if "matched" in line or "Cited" in line]


def test_it_counts_them_or_says_there_are_none(client):
    assert _said(client, "what does my private note say?")[0] == "You have no private notes. When you make one, I never read it."
    for n in range(3):
        _note(client, f"{SECRET} {n}", private=True)
    assert _said(client, "what do my private notes say?")[0] == "I never read private notes. You have 3. They are in Notes, under Private."


@pytest.mark.parametrize("question", [
    "how many private notes do I have", "how do I make a note private", "make this note private", "how do I read a private note on my phone",
    "are private notes encrypted", "what is a private note", "write a private note about the flat", "what did the private tutor say in my notes",
    "delete my private note", "unlock my private notes",
])
def test_a_count_a_how_to_and_an_act_are_not_that_question(question):
    assert not private_asks.asked(question)


def test_a_file_or_picture_of_a_private_note_is_left_out(client, session):
    from tessellate.api import chat_attach, chat_request

    note = _note(client, OTHER)
    file = client.post(f"/entries/{note}/files", files={"file": ("plan.txt", SECRET.encode(), "text/plain")})
    assert file.status_code in (200, 201), file.text
    file_id = session.scalar(select(Attachment.id))
    assert SECRET in chat_attach._attached_files(session, [file_id])[0]["content"]
    picture = MediaUpload(filename="secret.txt", original_name="secret.txt")
    session.add(picture)
    session.commit()
    reply = client.post(f"/entries/{note}/privacy", json={"private": True})
    assert reply.status_code == 200
    session.execute(update(MediaUpload).values(in_private_note=True))
    session.commit()
    session.expire_all()
    assert session.get(Entry, note).is_private
    assert chat_attach._attached_files(session, [file_id]) == []
    assert chat_attach._attached_media_files(session, [picture.id]) == []
    with ai_reads.reading_for_ai(session):
        assert chat_request._resolve_chat_images(session, [picture.id]) == []
    said, _ = _said(client, "what does this say", file_ids=[file_id])
    assert said == "That file is private. Private files stay out of chat, so I have not read it."
    for name in ("media_file_ids", "image_media_ids"):
        assert _said(client, "what does this say", **{name: [picture.id]})[0] == said


@pytest.mark.parametrize("tool, args", [("search_files", {"query": "locker"}), ("read_file", {"kind": "upload", "file_id": 1}), ("list_library", {"kind": "images"})])
def test_no_tool_reads_a_file_a_private_note_holds(client, session, tool, args):
    from tessellate.ai.tools import TOOLS, execute_tool

    session.add(MediaUpload(filename="a.png", original_name="locker 88.png", ocr_text=SECRET, in_private_note=True))
    session.commit()
    assert tool in TOOLS
    assert "88" not in json.dumps(execute_tool(session, tool, args), default=str)


@pytest.mark.parametrize("client_name", ["client", "ai_client"])
def test_a_document_kept_private_when_its_space_turned_ordinary_stays_out(request, client_name):
    """The way one gets there: "Keep it private" is the default answer."""
    client = _signed_in(request.getfixturevalue(client_name))
    space = _space(client)
    _unlock(client)
    document = client.post("/documents", json={"title": "Will", "content": SECRET}, headers=_in(space)).json()["id"]
    reply = client.put(f"/spaces/{space}/private", json={"private": False})
    assert reply.status_code == 200
    client.headers.update(_in(space))
    assert client.get(f"/documents/{document}").json()["is_private"]
    assert STAYS in _said(client, "summarise this", document_ids=[document])[0]
    assert SECRET not in _sent(deps.get_ollama())


def test_a_chat_inside_an_open_private_space_reads_that_space_only(ai_client, fake_ollama):
    """The owner, INBOX 1727: AI only from a chat inside the space."""
    client = _signed_in(ai_client)
    space = _space(client)
    _unlock(client)
    note = client.post("/entries", json={"content": SECRET}, headers=_in(space)).json()["id"]
    document = client.post("/documents", json={"title": "Will", "content": OTHER}, headers=_in(space)).json()["id"]
    #: From any other space its ids are not there to attach.
    reply = client.post("/chat/stream", json={"question": "summarise this", "note_ids": [note]})
    assert reply.status_code == 422
    client.headers.update(_in(space))
    for question, fields, words in [
        ("summarise this", {"note_ids": [note]}, SECRET), ("summarise this", {"document_ids": [document]}, OTHER),
        ("what does my private note say about the locker?", {}, SECRET),
    ]:
        said, _ = _said(client, question, **fields)
        assert STAYS not in said and private_asks.NEVER not in said
        assert words in _sent(fake_ollama)


def test_attach_counts_private_rows_and_never_offers_them():
    from tests.test_clipped_readers_1525c import _block, _text

    draw = _block(_text("attach-to.js"), "async function renderNotePickerList(")
    assert "rows.filter((row) => inside || !row.is_private || shape.isOn(row))" in draw
    assert "stay out of chat." in draw and "open.filter(" in draw
