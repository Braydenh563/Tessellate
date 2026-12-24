"""L-chat-734: a reminder's, goal's or document's id is not a note id.

`_frame_ids` took every grounding row's `note_id` whatever its kind, so "who
is Sam?" answered from reminder 5 sent "note 5" to the chips, the Also panel
and the next turn's "it". The frame now holds notes' ids only in `note_ids`
and every other kind's as `refs` of (kind, id).
"""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer, composer_turn_frame

TODAY = date(2026, 12, 19)


def _note(i, title, content, kind=None):
    row = {"id": i, "title": title, "content": f"# {title}\n\n{content}", "category": "Misc", "created_at": "2026-12-01T10:00:00", "tags": []}
    return {**row, "kind": kind} if kind else row


def _frame(question, notes):
    result = composer.compose(question, notes, today=TODAY)
    return result, composer_turn_frame.turn_frame(question, result, notes, TODAY)


@pytest.mark.parametrize("kind", ["reminder", "goal", "document"])
def test_a_non_note_source_is_not_a_note_id_in_the_frame(kind):
    notes = [
        _note(5, "Golf", "Putter grip too thin."),
        _note(5, "Ask Sam", "I asked Dr Patel for an appointment. Sam is my brother and lives in Leeds.", kind),
    ]
    result, frame = _frame("who is Sam?", notes)
    assert result["grounding"], result
    assert frame["note_ids"] == [], frame
    assert frame["refs"] == [{"kind": kind, "id": 5}]


def test_a_note_source_stays_in_note_ids():
    notes = [_note(7, "Sam", "Sam is my brother and lives in Leeds.")]
    result, frame = _frame("who is Sam?", notes)
    assert frame["note_ids"] == [7]
    assert not frame.get("refs")


def test_every_grounding_row_says_its_kind():
    """The lint: no row without `kind`, over the shapes of answer that build rows by hand (the digest's)."""
    notes = [
        _note(1, "Sam", "Sam is my brother and lives in Leeds. He works at the hospital."),
        _note(2, "Ask Sam", "Call Sam about the trip on Friday.", "reminder"),
        _note(3, "Run 5k", "Train three times a week. Sam runs too.", "goal"),
        _note(4, "Trip plan", "We fly to Lisbon on 4 March. Sam books the hotel.", "document"),
        _note(5, "Budget", "Groceries 90 dollars a week. Rent 800."),
    ]
    asks = ["who is Sam?", "what do I know about Sam?", "tell me about my notes", "what is on this week", "how much is rent", "when do we fly to Lisbon", "what are my goals"]
    bare = [(q, row) for q in asks for row in composer.compose(q, notes, today=TODAY).get("grounding") or [] if not row.get("kind")]
    assert not bare, bare[:3]
