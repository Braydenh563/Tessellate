"""Every kind of thing moves to another space, with its category by name, its own pictures and one Undo
(L-general-4617), and deleting a space keeps what its documents and files are filed under."""

from __future__ import annotations

import pytest

from tessellate.core import chat_folders, deps
from tessellate.core.database import Attachment, Bookmark, Category, Contact, Conversation, Document, MediaUpload, Recording, Reminder, Space
from tests._clock import SUITE_NOW
from tests.test_private_space_files import SECRET, _h, _on_disk, _png, _space, _unlock, signed_in  # noqa: F401

MADE = {
    "document": lambda: Document(title="Plan", content="words"),
    "media": lambda: MediaUpload(filename="a.png", original_name="a.png"),
    "recording": lambda: Recording(title="Talk", state="saved"),
    "bookmark": lambda: Bookmark(url="https://example.org", title="A link"),
    "reminder": lambda: Reminder(text="Call", due_at=SUITE_NOW),
    "contact": lambda: Contact(name="Ada"),
    "chat": lambda: Conversation(title="Talk"),
}


@pytest.fixture()
def work(client):
    s = deps.get_db().session()
    assert s.get(Space, "work")  # made with the notebook
    yield s
    s.close()


def _category(s, space: str) -> int:
    row = Category(name="Travel", workspace_id=space)
    s.add(row)
    s.commit()
    return row.id


@pytest.mark.parametrize("kind", MADE)
def test_each_kind_moves_and_goes_back(client, work, kind) -> None:
    row = MADE[kind]()
    work.add(row)
    work.commit()
    if hasattr(row, "category_id"):
        row.category_id = _category(work, "default")
        work.commit()
    moved = client.post("/spaces/work/move", json={"kind": kind, "ids": [row.id]}).json()
    assert moved == {"moved": 1, "from": {kind: {str(row.id): "default"}}, "held": 0}
    work.refresh(row)
    assert row.workspace_id == "work"
    if hasattr(row, "category_id"):
        there = work.get(Category, row.category_id)
        assert (there.name, there.workspace_id) == ("Travel", "work")
    reply = client.post("/spaces/work/move", json={"kind": kind, "ids": [row.id]}, headers=_h("work"))
    assert reply.json()["moved"] == 0
    reply = client.post("/spaces/default/move", json={"kind": kind, "ids": [row.id]}, headers=_h("work"))
    assert reply.json()["moved"] == 1
    work.refresh(row)
    assert row.workspace_id == "default"


def test_a_document_takes_its_pages_and_only_its_own_pictures(client, work) -> None:
    for name in ("mine.png", "shared.png"):
        work.add(MediaUpload(filename=name, original_name=name))
    top = Document(title="Top", content="![a](/media/mine.png) ![b](/media/shared.png)")
    work.add(top)
    work.flush()
    page = Document(title="Page", content="under it", parent_id=top.id)
    due = Reminder(text="Read it", due_at=SUITE_NOW, document_id=top.id)
    work.add_all([page, due])
    work.commit()
    client.post("/entries", json={"content": "![b](/media/shared.png)"})
    moved = client.post("/spaces/work/move", json={"kind": "document", "ids": [top.id]}).json()
    assert moved["moved"] == 1 and set(moved["from"]["document"]) == {str(top.id), str(page.id)}
    work.expire_all()
    assert {r.filename: r.workspace_id for r in work.query(MediaUpload)} == {"mine.png": "work", "shared.png": "default"}
    assert due.workspace_id == "work"


def test_what_a_note_holds_stays_with_its_note_and_bad_asks_are_refused(client, work) -> None:
    note = client.post("/entries", json={"content": "host"}).json()["id"]
    held = Attachment(entry_id=note, filename="t.pdf", stored_name="t.pdf", mime="application/pdf")
    work.add(held)
    work.commit()
    reply = client.post("/spaces/work/move", json={"kind": "attachment", "ids": [held.id]})
    assert reply.json() == {"moved": 0, "from": {}, "held": 1}
    reply = client.post("/spaces/work/move", json={"kind": "nonsense", "ids": [1]})
    assert reply.status_code == 400
    reply = client.post("/spaces/all/move", json={"kind": "document", "ids": [1]})
    assert reply.status_code == 400
    reply = client.post("/spaces/nowhere/move", json={"kind": "document", "ids": [1]})
    assert reply.status_code == 404


def test_a_private_space_seals_what_comes_in_and_opens_what_goes_out(signed_in) -> None:  # noqa: F811
    client = signed_in
    space = _space(client)
    _unlock(client)
    upload = client.post("/media/upload", files={"file": ("shot.png", _png(), "image/png")}).json()
    doc = client.post("/documents", json={"title": "Plan", "content": SECRET.decode()}).json()["id"]
    media = upload.get("id") or client.get("/media").json()[0]["id"]
    assert SECRET in _on_disk()
    for kind, row_id in (("media", media), ("document", doc)):
        reply = client.post(f"/spaces/{space}/move", json={"kind": kind, "ids": [row_id]})
        assert reply.json()["moved"] == 1
    assert SECRET not in _on_disk()
    assert client.get(f"/documents/{doc}", headers=_h(space)).json()["content"] == SECRET.decode()
    for kind, row_id in (("media", media), ("document", doc)):
        out = {"kind": kind, "ids": [row_id], "keep_private": False}
        reply = client.post("/spaces/default/move", json=out, headers=_h(space))
        assert reply.json()["moved"] == 1
    assert SECRET in _on_disk()
    s = deps.get_db().session()
    assert s.get(Document, doc).is_private is False and s.get(Document, doc).content == SECRET.decode()
    s.close()


def test_a_chat_moved_into_a_private_space_takes_its_folder_name_off_the_plain_list(signed_in) -> None:  # noqa: F811
    client = signed_in
    space = _space(client)
    _unlock(client)
    s = deps.get_db().session()
    chat = Conversation(title="Talk")
    s.add(chat)
    s.commit()
    client.post("/chat-folders", json={"name": "Surprise party", "chat_ids": [chat.id]})
    client.post("/chat-folders", json={"name": "Work"})
    assert "Surprise party" in chat_folders.kept(deps.get_config())
    moved = client.post(f"/spaces/{space}/move", json={"kind": "chat", "ids": [chat.id]})
    assert moved.json()["moved"] == 1
    s.close()
    assert chat_folders.kept(deps.get_config()) == ["Work"]
    inside = client.get("/chat-folders", headers=_h(space)).json()["folders"]
    assert "Surprise party" in [folder["name"] for folder in inside]


def test_deleting_a_space_into_another_keeps_a_merged_category_on_documents_and_files(client, work) -> None:
    _category(work, "default")
    there = _category(work, "work")
    doc = Document(title="Plan", content="words", workspace_id="work", category_id=there)
    work.add(doc)
    work.commit()
    gone = client.delete("/spaces/work").json()
    work.expire_all()
    assert work.get(Category, doc.category_id).name == "Travel" and doc.workspace_id == "default"
    reply = client.post("/spaces/restore", json=gone["restore"])
    assert reply.status_code == 200
    work.expire_all()
    assert doc.category_id == there and doc.workspace_id == "work"
