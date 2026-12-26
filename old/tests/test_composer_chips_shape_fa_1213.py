"""Follow-ons fit the answer's shape (the owner, 2026-12-13).

A checklist answer offered "Who is it with?" and "How much does it cost?",
read off a word anywhere in the note ("with Windows", "cost"). A note that is
a list is no single "it": its fact chips are not offered; an event note keeps
them.
"""

from __future__ import annotations

from tessellate.ai import composer_chips

CHECKLIST = {"id": 1, "content": "# test-checklist\n\n- Do this on a real PC with Windows 11.\n- Check the installer cost nothing to run.\n- Open the file dialogue and pick a folder.\n- Sleep the PC and wake it."}
EVENT = {"id": 2, "content": "# Lunch\n\nLunch with Sam on Friday at the cafe, cost $20."}
EVENT_CHIPS = {"Who is it with?", "How much does it cost?"}


def test_a_checklist_answer_offers_no_event_chips():
    chips = composer_chips.frame_chips({"note_ids": [1], "ask": "files"}, [CHECKLIST], "Your test-checklist note lists four items.")
    assert not EVENT_CHIPS & set(chips), chips


def test_an_event_note_keeps_them():
    chips = composer_chips.frame_chips({"note_ids": [2], "ask": "lunch"}, [EVENT], "Lunch on Friday at the cafe.")
    assert EVENT_CHIPS <= set(chips), chips
