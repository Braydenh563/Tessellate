"""Composer audit 2026-12-12 row 18 (L-chat-487), in part: "compare my two
5km runs" ended "“Ran 5km in 27:40 along the…” is the longer, 10 words to
8.": word count is no verdict; the times both runs give are. Fixed clock."""

from __future__ import annotations

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat


def _runs(session, *lines):
    for line in lines:
        manager.create_entry(session, line, "Health", tags=["running"])
    session.commit()


def test_two_runs_are_compared_on_their_times(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _runs(session, "Ran 5km in 27:40 along the river.", "Ran 5km in 29:10. Knee hurt a bit.")
    said = _chat(client, "compare my two 5km runs")["text"]
    assert "words to" not in said, said
    assert "is the quicker, 27:40 to 29:10" in said, said


def test_two_notes_with_no_shared_measure_get_no_verdict(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _runs(session, "Ran 5km along the river with Sam, lovely morning.", "Ran 5km in the rain.")
    said = _chat(client, "compare my two 5km runs")["text"]
    assert "words to" not in said and "the longer" not in said, said
