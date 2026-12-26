"""T3 (INBOX 830, the owner: "if I have confirmed a pattern then I cant undo
it"): a pattern answered in Tidy keeps its row with an Undo while Tidy is
open. Not right answers with the correction it recorded, so the Undo takes
exactly that back; Confirm's Undo removes the confirmed fact. Both bring the
pattern back as it was asked."""

from __future__ import annotations

import pytest

from tests._app_js import frontend_text
from tests._clock import SUITE_NOW, pin_clock
from tests.test_insight_verdicts import _golf, _golf_notebook


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def test_not_right_answers_with_its_correction_and_deleting_it_brings_the_pattern_back(client, session):
    _golf_notebook(session)
    pattern = _golf(client)
    done = client.post("/insights/dismiss", json=pattern).json()
    assert done["correction_ids"] and all(isinstance(i, int) for i in done["correction_ids"])
    assert _golf(client) is None
    for correction in done["correction_ids"]:
        gone = client.delete(f"/learned/corrections/{correction}")
        assert gone.status_code < 300
    back = _golf(client)
    assert back and not back["confirmed"]


def test_undo_of_confirm_brings_the_pattern_back_unconfirmed(client, session):
    _golf_notebook(session)
    pattern = _golf(client)
    made = client.post("/insights/confirm", json=pattern).json()
    assert _golf(client)["confirmed"]
    removed = client.delete(f"/insights/confirmed/{made['id']}")
    assert removed.status_code == 200
    back = _golf(client)
    assert back and not back["confirmed"] and back["text"] == pattern["text"]


def _tidy_patterns() -> str:
    text = frontend_text("tidy.js")
    start = text.index("async function tidyPatterns(")
    return text[start : text.index("\n  }\n", start)]


def test_a_pattern_answered_in_tidy_keeps_an_undo_on_its_row():
    body = _tidy_patterns()
    #: Not right replaces the row with a settled one carrying Undo, never removes it.
    assert "row.remove()" not in body
    assert "tidyPatternSettled(pattern, verdict, result" in body
    settled = frontend_text("tidy.js")
    settled = settled[settled.index("function tidyPatternSettled(") :][:1100]
    assert "insightDone.back(pattern, verdict, result)" in settled and "undoButton(back" in settled
    #: What takes an answer back is one function, for Tidy, the dashboard, Chat and Ask alike (L-general-8403).
    late = frontend_text("status-late.js")
    back = late[late.index("function insightBack(") :][:900]
    assert "/learned/corrections/" in back and "correction_ids" in back and "undo: true" in back
    assert "ph:arrow-counter-clockwise Undo" in late
    #: A pattern confirmed here keeps an Undo on its confirmed row too.
    assert "state.answered" in body and 'method: "DELETE"' in body


def test_focus_returns_to_the_restored_row_after_undo():
    """The ux-auditor found focus on BODY after Undo; it goes to the row's first button."""
    text = frontend_text("tidy.js")
    undo = text[text.index("function tidyPatternUndo(") :][:900]
    assert "line.dataset.key === key" in undo and ".focus()" in undo
    assert "row.dataset.key = body.patterns[i]?.key" in _tidy_patterns()
