"""The follow-on rests of the composer audit 2026-12-12 row 479 (LEDGER
L-chat-621, 622, 623): "the second one" after a one-note list read a stray
note; "per month?" carried the app's tool offer; "which came first" after a
week was general knowledge and "merge them" after it searched for "came"; a
run with no day of its own was never compared; "when is he moving" said the
climbing day. Each answer is read aloud in its assertion. Fixed clock."""

from __future__ import annotations

import pytest

from tests import _seed_composer_1212 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def chain(client, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)

    def run(*questions: str) -> str:
        history: list[dict] = []
        for q in questions:
            ev = _chat(client, q, history)
            frame = (ev.get("frame") or [{}])[0].get("frame")
            history.append({"question": q, "answer": ev["text"], **({"frame": frame} if frame else {})})
        return history[-1]["answer"]

    return run


@pytest.mark.parametrize(("ordinal", "item"), [("second", "Read 20 books"), ("third", "Save $5,000 for Japan")])
def test_an_ordinal_after_a_one_note_list_is_its_item(chain, ordinal, item):
    #: Read aloud: "The second item is Read 20 books."
    said = chain("what are my goals", f"the {ordinal} one")
    assert item in said and "eye contact" not in said, said


def test_a_list_note_named_with_this_in_its_title_is_found(chain):
    assert "Read 20 books" in chain("what is the second item in Goals for this year")


def test_a_short_follow_on_carries_no_tool_offer(chain):
    #: Read aloud: "Rent is $1,800 a month, written back in October."
    said = chain("how much is rent", "per month?")
    assert "$1,800" in said and "tool for that" not in said, said


def test_which_came_first_after_a_week_is_the_older_note(chain):
    #: Read aloud: "Standup notes is older: 8 December against 11 December for 1:1 with Dana."
    said = chain("what did I do this week", "which came first")
    assert "**Standup notes** is older" in said and "general knowledge" not in said, said


def test_merge_them_after_a_comparison_is_the_apps_verb(chain):
    #: The line names Tidy since 5893c70bce: no button merges any two notes you pick, so "use Merge" was untrue.
    said = chain("what did I do this week", "which came first", "merge them")
    assert "I do not merge notes from here" in said and "Near-duplicate notes" in said and "came" not in said, said


def test_a_run_with_no_day_is_dated_by_its_note(chain):
    #: Read aloud: "15 November was faster: 5km in 27:40, against 29:10 on 28 October, 90 seconds quicker."
    said = chain("what do I know about running", "which was faster")
    assert said.startswith("15 November was faster") and "29:10" in said, said


@pytest.mark.parametrize("questions", [("when is Jonas moving",), ("what is Jonas up to", "when is he moving")])
def test_when_is_he_moving_is_the_move_not_the_climbing_day(chain, questions):
    #: Read aloud: "Jonas is moving to Berlin in June, written on 10 October, about two months ago."
    said = chain(*questions)
    assert "moving to Berlin in June" in said and not said.startswith("Thursdays"), said


def test_a_habit_asked_is_still_its_weekdays(chain):
    assert chain("when does Jonas climb").startswith("Thursdays")
