"""A picture pasted into a chat stays private to it until it is added to the Library (L-chat-680)."""

from __future__ import annotations

from tests._app_js import frontend_text
from tests.test_chat_attachments import _conversation_with


def _private_upload(client):
    tiny = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
        b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    return client.post("/media/upload", data={"board": "true"}, files={"file": ("p.png", tiny, "image/png")}).json()


def test_a_private_picture_is_flagged_on_its_message_and_unlisted_until_added(client):
    up = _private_upload(client)
    conv = _conversation_with(client, image_media_ids=[up["id"]])
    card = client.get(f"/conversations/{conv['id']}").json()["messages"][0]["attachments"][0]
    assert card["private"] is True
    assert up["url"].split("/")[-1] not in str(client.get("/media").json())

    client.post(f"/media/{up['id']}/library")
    card = client.get(f"/conversations/{conv['id']}").json()["messages"][0]["attachments"][0]
    assert card["private"] is False
    assert up["url"].split("/")[-1] in str(client.get("/media").json())

    # Undo of Add to library: private to the chat again.
    undone = client.delete(f"/media/{up['id']}/library")
    assert undone.status_code == 204
    card = client.get(f"/conversations/{conv['id']}").json()["messages"][0]["attachments"][0]
    assert card["private"] is True
    assert up["url"].split("/")[-1] not in str(client.get("/media").json())


def test_the_chat_uploads_private_and_offers_add_to_library():
    js = frontend_text("chat-turn.js")
    # `pasted`, not `board`, since L-chat-1108: private by default, filed when Settings asks.
    assert 'form.append("pasted", "true")' in js
    assert "ph:images Add to library" in js
    # One request both ways: POST files it, DELETE (the Undo) makes it private again.
    assert '/library`, { method: on ? "POST" : "DELETE" }' in js
    assert 'offerUndo("Added a picture to the Library"' in js
