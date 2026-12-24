"""A chip is offered only when pressing it answers (L-chat-756, deep audit composer C-28): "Which is higher?" needs two
figures in the answer, a reminder chip needs a name and not a mood sentence, and no chip names "note about X"."""

from __future__ import annotations

from tessellate.ai import composer_chips

TODAY = "2026-12-20"
BUDGET = {"id": 1, "content": "# Budget A\n\nRent: 220\nFood: 90"}
BUDGET_B = {"id": 2, "content": "# Budget B\n\nRent: 250\nFood: 80"}
FRAME = {"note_ids": [1, 2], "dates": [], "ask": "budgets"}


def test_which_is_higher_needs_two_figures_in_the_answer():
    assert "Which is higher?" not in composer_chips.frame_chips(FRAME, [BUDGET, BUDGET_B], "Two budgets are in your notes.", TODAY)
    said = "- Budget A: $220 a week\n- Budget B: $250 a week"
    assert "Which is higher?" in composer_chips.frame_chips(FRAME, [BUDGET, BUDGET_B], said, TODAY)


def test_a_mood_sentence_is_no_name_to_remind_about():
    note = {"id": 3, "content": "# Felt good today\n\nWent for a run."}
    chips = composer_chips.frame_chips({"note_ids": [3], "dates": ["2026-12-25"], "ask": "x"}, [note], "Written on 25 December.", TODAY)
    assert not [c for c in chips if c.startswith("Remind me about")], chips


def test_a_named_event_is_still_offered_a_reminder():
    note = {"id": 4, "content": "# Jess's party\n\nSaturday 2 January at the beach."}
    chips = composer_chips.frame_chips({"note_ids": [4], "dates": ["2027-01-02"], "ask": "x"}, [note], "Jess's party is on 2 January.", TODAY)
    assert "Remind me about Jess's party the day before" in chips, chips


def _next(client, session, monkeypatch, content):
    from tessellate.entry import manager
    from tests._clock import pin_clock
    from tests._seed_chat8 import NOW
    from tests.test_chat_quiz_route_l283 import _chat

    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, content, category_name="Personal", tags=["party"])
    session.commit()
    done = _chat(client, "when is jess's party")
    return [c for e in done.get("done", []) + done.get("grounding", []) for c in e.get("next", [])]


def test_no_chip_names_a_note_about_x(client, session, monkeypatch):
    chips = _next(client, session, monkeypatch, "# Jess's party\n\nJess's party is on 2 January 2027 at the beach.")
    assert "Remind me about Jess's party the day before" in chips, chips
    assert not [c for c in chips if "note about" in c], chips



def test_a_weekly_routine_is_offered_no_reminder_and_no_week(client, session, monkeypatch):
    """"when do I play golf" is a habit: no coming day to remind of and no week to build on (L-chat-756)."""
    from tessellate.entry import manager
    from tests._clock import pin_clock
    from tests._seed_chat8 import NOW
    from tests.test_chat_quiz_route_l283 import _chat

    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "# Golf\n\nI play golf Saturday at 9am.", category_name="Personal", tags=["golf"])
    session.commit()
    done = _chat(client, "when do I play golf")
    chips = [c for e in done.get("done", []) + done.get("grounding", []) for c in e.get("next", [])]
    assert not [c for c in chips if c.startswith(("Remind me", "What else is on that"))], chips


def test_the_week_chip_is_offered_only_when_that_week_holds_something_else(client, session, monkeypatch):
    """The pressed chip is answered by the agenda over the whole notebook, so its trial reads that agenda: the dentist's
    week also holds the Harbor decision (offered); the exam's week holds only the exam (not offered)."""
    import tests._seed_composer_1110 as seed
    from tests.test_composer_chips_1110 import NOW, _ask
    from tessellate.core import clock
    from tests._clock import pin_clock

    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())
    seed.seed(session)
    assert composer_chips.WEEK_CHIP in _ask(client, "when is my dentist appointment")["chips"]
    assert composer_chips.WEEK_CHIP not in _ask(client, "when is the exam")["chips"]


def test_the_week_chip_is_not_offered_untried():
    from datetime import date

    from tessellate.api import chat_chips

    result = {"frame": {"note_ids": [1], "dates": ["2026-12-24"]}, "text": "On 24 December."}
    assert chat_chips._week_lead(result, date(2026, 12, 20), None) is None
    assert chat_chips._week_lead(result, date(2026, 12, 20), lambda a, b, shown: False) is None
    assert chat_chips._week_lead(result, date(2026, 12, 20), lambda a, b, shown: (a, b) == (date(2026, 12, 21), date(2026, 12, 27))) == ""
