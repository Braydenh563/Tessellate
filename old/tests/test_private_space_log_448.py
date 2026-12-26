"""L-general-448: a reminder's and a bookmark's words made inside a private
space were readable in the activity log and the Library while it was locked."""

from __future__ import annotations

import pytest

from tests._frozen_clock import freeze_reminder_clock
from tests.test_private_spaces_round2 import _in, _lock, _signed_in, _space, _unlock

from tessellate.core import spacelock

WORD = "boathouse"


@pytest.fixture()
def signed_in(client):
    yield _signed_in(client)
    spacelock.close_all()


def test_a_locked_private_space_leaves_no_words_in_the_log_or_library(signed_in, monkeypatch):
    freeze_reminder_clock(monkeypatch)
    client = signed_in
    space = _space(client)
    _unlock(client)
    made = client.post("/reminders", json={"text": f"key under the {WORD}", "due_at": "2026-12-01T09:00:00"}, headers=_in(space))
    assert made.status_code in (200, 201), made.text
    kept = client.post("/bookmarks", json={"url": "https://example.com/x", "title": f"map of the {WORD}"}, headers=_in(space))
    assert kept.status_code in (200, 201), kept.text
    _lock(client)
    for path in ("/events?tail=50", "/audit", "/audit/export.csv", f"/library?q={WORD}"):
        got = client.get(path)
        assert got.status_code == 200, (path, got.text)
        assert WORD not in got.text, path
