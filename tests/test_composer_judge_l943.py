"""L-chat-943: yes/no and judgement asks lead with the verdict the notes support, and say nothing the notes do not."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import composer

TODAY = date(2026, 12, 21)
NOW = datetime(2026, 12, 21, 12)
NOTES = [
    {"id": 1, "content": "# Internship applications\n\nApplied to Deloitte on 3 Nov (waiting).\nApplied to PwC on 10 Nov (rejected).\nSaw KPMG at the fair on 12 Nov.", "written": "2026-11-12"},
    {"id": 2, "content": "# Car options\n\nCorolla 15,200 dollars, 2019, low mileage.\nBudget is 15000 at most.", "written": "2026-11-10"},
    {"id": 3, "content": "# Golf\n\n5 Dec: shot 97.\n17 Dec: shot 93.", "written": "2026-12-17"},
    {"id": 4, "content": "# Money\n\nLent Tom 50 dollars, he will pay me back Friday.", "written": "2026-12-10"},
    {"id": 5, "content": "# Shifts\n\nSam asked me to cover the Thursday shift 4 to 10.", "written": "2026-12-20"},
]


def _say(question: str, notes: list[dict] = NOTES) -> str:
    return composer.compose(question, notes, today=TODAY, now=NOW)["text"]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("did I apply to pwc", "Yes. Applied to PwC on 10 Nov (rejected)."),
        ("did I apply to kpmg", "Your notes do not say."),
        ("can I afford the corolla", "No. Corolla is 15,200, 200 over your budget of 15,000."),
        ("is my golf getting better", "It is 4 lower: 97 on 5 Dec, then 93 on 17 Dec."),
        ("who owes me money", "Tom owes you 50 dollars."),
        ("should I cover the thursday shift", "Your notes do not decide that. They say: Sam asked me to cover the Thursday shift 4 to 10."),
    ],
)
def test_a_judgement_ask_leads_with_what_the_notes_support(question, expected):
    assert _say(question) == expected


def test_an_ask_about_something_no_note_holds_is_left_as_the_composer_wrote_it():
    assert "google" in _say("did I apply to google").lower()
    assert not _say("did I apply to google").startswith(("Yes", "No."))


def test_afford_under_budget_says_yes_and_by_how_much():
    notes = [{"id": 1, "content": "# Car\n\nCorolla 14,000 dollars.\nBudget is 15000.", "written": "2026-12-01"}]
    assert _say("can I afford the corolla", notes) == "Yes. Corolla is 14,000, 1,000 under your budget of 15,000."


def test_a_trend_needs_two_figures():
    notes = [{"id": 1, "content": "# Golf\n\n5 Dec: shot 97.", "written": "2026-12-05"}]
    assert "lower" not in _say("is my golf getting better", notes)
