"""L-chat-940: the answer leads with the clause that holds the asked slot, and leaves out lines that share only the subject's name."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import composer

NOTES = [
    {"id": 1, "content": "# Flat\n\nRent is due on the 1st.\nWifi password is blue-heron-42.\nBins go out on Tuesday night.\nLandlord's phone is 0412 555 019.", "written": "2026-11-01"},
    {"id": 2, "content": "# Budget\n\nRent 210 a week.\nGroceries 90 a week.", "written": "2026-11-02"},
    {"id": 3, "content": "# Mum\n\nMum's birthday is 14 January.\n- She wants a silk scarf\n- Dinner booked at Luigi's", "written": "2026-12-01"},
    {"id": 4, "content": "# Liam\n\nLiam does ratios on Monday with Mr Park. Liam also has swimming on Wednesday. Liam's mum drives.", "written": "2026-12-05"},
]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("how much is rent", "Rent 210 a week. From your **Budget** note."),
        ("what should I get mum", "She wants a silk scarf. From your **Mum** note."),
        ("what is Liam doing", "Liam does ratios on Monday with Mr Park. Liam also has swimming on Wednesday. From your **Liam** note."),
    ],
)
def test_the_asked_slot_leads_and_other_lines_stay_out(question, expected):
    assert composer.compose(question, NOTES, today=date(2026, 12, 21), now=datetime(2026, 12, 21, 12))["text"] == expected


def test_how_much_with_no_amount_line_is_left_to_the_composer():
    said = composer.compose("how much is the wifi", NOTES, today=date(2026, 12, 21), now=datetime(2026, 12, 21, 12))["text"]
    assert "blue-heron-42" in said or "Nothing" in said
