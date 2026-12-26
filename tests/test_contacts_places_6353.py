"""L-general-6353: a contact's page lists every place that links it, goals and bookmarks included."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests._clock import pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 26, 10, 30))


def _made(client, path, body):
    said = client.post(path, json=body)
    assert said.status_code in (200, 201), said.text
    return said.json()


def _places(client, contact):
    return sorted((r["kind"], r["title"]) for r in client.get(f"/contacts/{contact['id']}").json()["mentioned_in"])


def test_a_bookmark_and_a_goal_that_name_a_contact_are_listed(client):
    ada = _made(client, "/contacts", {"name": "Ada Lovelace"})
    _made(client, "/bookmarks", {"url": "https://example.org/a", "title": "Her paper", "note": "from [[@Ada Lovelace]]"})
    _made(client, "/goals", {"title": "Coffee with [[@Ada Lovelace]]"})
    _made(client, "/goals", {"title": "Reading", "items": [{"text": "ask [[@Ada Lovelace]]"}]})
    _made(client, "/goals", {"title": "Nobody", "items": [{"text": "ask someone"}]})
    assert _places(client, ada) == [("bookmark", "Her paper"), ("goal", "Coffee with @Ada Lovelace"), ("goal", "Reading")]


def test_a_goal_linked_to_a_contact_from_the_picker_is_listed_once(client):
    ada = _made(client, "/contacts", {"name": "Ada Lovelace"})
    goal = _made(client, "/goals", {"title": "Coffee with [[@Ada Lovelace]]"})
    _made(client, f"/goals/{goal['id']}/links", {"kind": "contact", "id": ada["id"]})
    assert _places(client, ada) == [("goal", "Coffee with @Ada Lovelace")]


def test_a_binned_bookmark_and_goal_leave_the_page(client):
    ada = _made(client, "/contacts", {"name": "Ada Lovelace"})
    mark = _made(client, "/bookmarks", {"url": "https://example.org/a", "title": "Her paper", "note": "[[@Ada Lovelace]]"})
    goal = _made(client, "/goals", {"title": "[[@Ada Lovelace]]"})
    said = [client.delete(f"/bookmarks/{mark['id']}"), client.delete(f"/goals/{goal['id']}")]
    assert [s.status_code < 300 for s in said] == [True, True]
    assert _places(client, ada) == []


def test_a_note_that_names_a_contact_shows_the_words_around_the_name(client):
    """L-general-6554: the page shows the passage, not a title alone, and nothing when the title is all there is."""
    ada = _made(client, "/contacts", {"name": "Ada Lovelace"})
    _made(client, "/entries", {"content": "Engine meeting\n\n" + "We went over the tables. " * 20 + "[[@Ada Lovelace]] wants the **notes** by Friday. " + "Then lunch. " * 40})
    _made(client, "/entries", {"content": "Met [[@Ada Lovelace]]"})
    rows = client.get(f"/contacts/{ada['id']}").json()["named_in"]
    long, short = sorted(rows, key=lambda r: -len(r["passage"]))
    assert short["passage"] == ""
    assert "Ada Lovelace wants the notes by Friday." in long["passage"]
    assert long["passage"].startswith("…") and long["passage"].endswith("…")
    assert "Engine meeting" not in long["passage"]
    assert len(long["passage"]) <= 222 and "**" not in long["passage"] and "[[" not in long["passage"]
