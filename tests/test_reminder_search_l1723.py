"""Source text: the dock field, its pause and the empty line run only in a browser; the first two tests drive the route, and the sweep that typed into the field is recorded on the LEDGER row.

L-timeline-1723: Reminders had no search. `GET /reminders?q=` keeps those
whose words, details, place or people hold every word of the query, with the
total counting the matches (the Done section pages on it); the dock has a
search field that narrows the open list in the page and asks the server for
the done one.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from tests._app_js import app_js_text, index_html_text
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _remind(client, text, **extra):
    due = (SUITE_NOW + timedelta(hours=2)).isoformat()
    response = client.post("/reminders", json={"text": text, "due_at": due, **extra})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_q_matches_text_details_place_and_people(client):
    rent = _remind(client, "Pay the rent")
    dentist = _remind(client, "Appointment", location="Dentist on Main street")
    call = _remind(client, "Phone call", people=["Sam Lee"])
    _remind(client, "Water the plants")
    def ids(q):
        r = client.get("/reminders", params={"q": q})
        return {row["id"] for row in r.json()}, int(r.headers["X-Total-Count"])
    assert ids("rent") == ({rent}, 1)
    assert ids("DENTIST main") == ({dentist}, 1)
    assert ids("sam") == ({call}, 1)
    assert ids("nothing here") == (set(), 0)
    assert ids("")[1] == 4


def test_q_pages_the_done_list_with_a_matching_total(client):
    made = [_remind(client, f"Invoice {n}") for n in range(3)] + [_remind(client, "Other")]
    for rid in made:
        done = client.post(f"/reminders/{rid}/complete")
        assert done.status_code == 200
    first = client.get("/reminders", params={"only_done": True, "q": "invoice", "limit": 2})
    assert len(first.json()) == 2 and first.headers["X-Total-Count"] == "3"
    rest = client.get("/reminders", params={"only_done": True, "q": "invoice", "limit": 2, "cursor": first.headers["X-Next-Cursor"]})
    assert len(rest.json()) == 1


def test_the_dock_field_narrows_and_carries_q():
    html, js = index_html_text(), app_js_text()
    assert 'id="reminder-search"' in html and 'class="search-field-input" type="search"' in html
    assert 'remindersDone.q = q ? `&q=${encodeURIComponent(q)}`' in js
    assert "${remindersDone.q || \"\"}&cursor=" in js
    assert "No reminders match" in js
    assert '$("reminder-search")?.addEventListener("input", debounced(' in js
