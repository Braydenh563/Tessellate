"""Source text: the scripts send the flag the route reads; the route half is asserted on the API.

A picture pasted or dropped into a document or a chat is private to it by default (L-documents-256, L-chat-1108).

Private is the board-only row (K18): not listed in the Library, not searched,
not read, until "Add to library". Settings, "File pasted pictures in the
Library" keeps the old behaviour."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

TINY = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _paste(client):
    return client.post("/media/upload", data={"pasted": "true"}, files={"file": ("p.png", TINY, "image/png")}).json()


def _listed(client, up) -> bool:
    return up["url"].split("/")[-1] in str(client.get("/media").json())


def test_a_pasted_picture_is_private_until_added(client):
    up = _paste(client)
    assert not _listed(client, up)
    assert client.get(f"/media/meta/{up['url'].split('/')[-1]}").json()["board_only"] is True
    client.post(f"/media/{up['id']}/library")
    assert _listed(client, up)


def test_the_switch_files_pasted_pictures_as_before(client):
    assert client.get("/preferences").json()["file_pasted_pictures"] is False
    saved = client.put("/preferences", json={"file_pasted_pictures": True})
    assert saved.status_code == 200
    up = _paste(client)
    assert _listed(client, up)


def test_a_plain_upload_is_still_filed(client):
    up = client.post("/media/upload", files={"file": ("q.png", TINY, "image/png")}).json()
    assert _listed(client, up)


def test_documents_and_chat_send_pasted_and_settings_has_the_switch():
    assert 'form.append("pasted", "true")' in frontend_text("documents-md-actions.js")
    assert 'form.append("pasted", "true")' in frontend_text("chat-turn.js")
    page = (Path(__file__).resolve().parent.parent / "frontend/surfaces/settings.html").read_text(encoding="utf-8")
    assert 'id="pref-file-pasted-pictures"' in page
    assert '"file_pasted_pictures"' in frontend_text("settings-controls.js")
