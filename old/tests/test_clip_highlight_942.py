"""A second passage clipped from a page already clipped is added to its note (L-world-class-942).

The clipper returned the old note before reading the body, so the new
selection was dropped ("Already in your notes, so nothing new was saved").
Readwise and the Evernote clipper add each highlight to the page's note.
"""

from __future__ import annotations

from datetime import datetime

from tests._app_js import frontend_text
from tests._clock import pin_clock

URL = "https://a.example/highlights"


def _clip(client, selection: str):
    return client.post("/links/clip-page", json={"url": URL, "title": "H", "html": "", "selection": selection})


def test_a_second_selection_is_added_under_the_note_as_a_dated_highlight(client, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 12, 9, 30))
    first = _clip(client, "The first passage worth keeping.").json()["entry"]
    again = _clip(client, "A different selection the second time.")
    assert again.status_code == 200
    body = again.json()
    assert body["existing"] is True and body["highlighted"] is True
    assert body["entry"]["id"] == first["id"]
    content = client.get(f"/entries/{first['id']}").json()["content"]
    assert "The first passage worth keeping." in content
    assert "A different selection the second time." in content
    assert "2026-12-12" in content.split("The first passage worth keeping.")[1]
    # The way back: the note as it was.
    assert body["before"] == first["content"]


def test_the_same_selection_twice_adds_nothing(client):
    _clip(client, "Kept once.")
    again = _clip(client, "Kept once.").json()
    assert again["highlighted"] is False
    assert again["entry"]["content"].count("Kept once.") == 1


def test_a_repeat_with_no_selection_changes_nothing(client):
    first = _clip(client, "Only passage.").json()["entry"]
    again = client.post("/links/clip-page", json={"url": URL, "title": "H", "html": "<p>Whole page</p>", "selection": ""}).json()
    assert again["highlighted"] is False
    assert again["entry"]["content"] == first["content"]


def test_the_clip_window_says_so_and_offers_undo():
    clip = frontend_text("clip.js")
    assert "body.highlighted" in clip
    assert "Added the passage to the page's note." in clip
