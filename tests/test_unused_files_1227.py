"""What "files nothing uses" may delete: a file used in another space, by something in the bin, by a chat that is
sealed now, or named in any of the notebook's own words is in use."""

import json

import pytest
from sqlalchemy import text

from tessellate.core import crypto, vault


def _upload(client, name="photo.png", **headers) -> dict:
    return client.post("/media/upload", files={"file": (name, b"\x89PNG\r\n\x1a\n", "image/png")}, headers=headers).json()


def _unused(client, **headers) -> set[str]:
    listed = client.get("/media/orphans", headers=headers).json()
    assert listed["skipped_private"] is False
    return {one["url"] for one in listed["orphans"]}


HOME = {"X-Workspace-ID": "default"}


def test_a_picture_whose_note_moved_to_another_space_is_kept(ai_client):
    shown, spare = _upload(ai_client, **HOME), _upload(ai_client, "spare.png", **HOME)
    note = ai_client.post("/entries", json={"content": f"Kiln ![k]({shown['url']})"}, headers=HOME).json()
    garden = ai_client.post("/spaces", json={"name": "Garden"}).json()["id"]
    moved = ai_client.post(f"/spaces/{garden}/move-notes", json={"ids": [note["id"]]}, headers=HOME)
    assert moved.status_code == 200
    assert _unused(ai_client, **HOME) == {spare["url"]}
    ai_client.delete("/media/orphans", headers=HOME)
    kept, gone = ai_client.get(shown["url"]), ai_client.get(spare["url"])
    assert (kept.status_code, gone.status_code) == (200, 404)


def test_a_picture_a_binned_document_shows_is_kept(ai_client):
    shown = _upload(ai_client)
    doc = ai_client.post("/documents", json={"title": "Kiln", "content": f"![k]({shown['url']})"}).json()
    ai_client.delete(f"/documents/{doc['id']}")
    assert shown["url"] not in _unused(ai_client)


def test_a_picture_in_a_sealed_chat_blocks_the_sweep(ai_client, session):
    """A sealed chat reads "[]" while locked, which passed for "no pictures"."""
    shown = _upload(ai_client)
    ai_client.post("/conversations", json={"question": "What is this?", "answer": "A kiln.", "image_media_ids": [shown["id"]]})
    key = crypto.new_dek()
    stored = session.execute(text("SELECT id, messages FROM conversations")).one()
    session.execute(text("UPDATE conversations SET messages = :m WHERE id = :i"), {"m": crypto.encrypt(key, stored.messages), "i": stored.id})
    session.commit()
    vault.close()
    listed, swept = ai_client.get("/media/orphans").json(), ai_client.delete("/media/orphans").json()
    assert listed["skipped_private"] is True and swept["deleted"] == 0


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/contacts", {"name": "Ana", "description": "WORDS"}),
        ("/bookmarks", {"url": "https://kiln.example", "title": "Kiln", "note": "WORDS"}),
        ("/reminders", {"text": "Fire it", "due_at": "2027-01-02T09:00:00", "description": "WORDS"}),
    ],
)
def test_a_picture_named_in_other_words_of_the_notebook_is_kept(ai_client, path, body):
    shown = _upload(ai_client)
    words = json.loads(json.dumps(body).replace("WORDS", f"Look: ![k]({shown['url']})"))
    made = ai_client.post(path, json=words)
    assert made.status_code in (200, 201), made.text
    assert shown["url"] not in _unused(ai_client)


def test_a_picture_only_a_long_older_version_shows_is_kept(ai_client):
    """An older version is packed once it is long enough, and a search of the text cannot look inside."""
    shown = _upload(ai_client)
    note = ai_client.post("/entries", json={"content": f"![k]({shown['url']})\n\n" + "The kiln was fired twice. " * 20}).json()
    ai_client.put(f"/entries/{note['id']}", json={"content": "Rewritten without it."})
    assert shown["url"] not in _unused(ai_client)


def test_a_moved_note_takes_the_pictures_only_it_shows_and_undo_brings_them_back(ai_client):
    own, shared = _upload(ai_client, "own.png", **HOME), _upload(ai_client, "shared.png", **HOME)
    note = ai_client.post("/entries", json={"content": f"![a]({own['url']}) ![b]({shared['url']})"}, headers=HOME).json()
    ai_client.post("/documents", json={"title": "Stays", "content": f"![b]({shared['url']})"}, headers=HOME)
    garden = ai_client.post("/spaces", json={"name": "Garden"}).json()["id"]

    def files(space: str) -> set[str]:
        return {row["url"] for row in ai_client.get("/media", headers={"X-Workspace-ID": space}).json()}

    ai_client.post(f"/spaces/{garden}/move-notes", json={"ids": [note["id"]]}, headers=HOME)
    assert files(garden) == {own["url"]} and files("default") == {shared["url"]}
    ai_client.post("/spaces/default/move-notes", json={"ids": [note["id"]]}, headers={"X-Workspace-ID": "all"})
    assert files("default") == {own["url"], shared["url"]}
