"""Everyday questions in Chat with no model, over whole turns: the page sends each answer's frame back, so these do too.

Each was asked of the running app and came back wrong: a sum not added, half of two questions answered, a new reminder
made of a question about reminders, and "Car mot expires is 112 days away"."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from tessellate.ai import query_answer
from tests import _composer_book as nb
from tests._clock import pin_clock

NOTES = (
    "# Car MOT expires 3 February 2027\n\nBook it at the garage by the station.",
    "# Passport\n\nExpires 14 June 2027. Number is in the drawer.",
    "# Paint costs\n\n- Primer £18.50\n- White paint £42\n- Brushes £9.50",
    "# Van hire\n\nVan hire deposit £60, balance £140.",
    "# Shed job\n\n- [x] Order felt\n- [ ] Fix the door\n- [ ] Paint the frame",
)


@pytest.fixture
def talk(client, session, monkeypatch):
    """The last answer of a conversation, its turns split by " | "."""
    from tessellate.core.database import Entry

    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)
    session.add_all([Entry(content=text, created_at=nb.NOW - timedelta(days=5)) for text in NOTES])
    session.commit()

    def say(turns: str) -> str:
        history: list[dict] = []
        for question in turns.split(" | "):
            with client.stream("POST", "/chat/stream", json={"question": question, "history": history[-6:], "use_tools": False}) as reply:
                events = [json.loads(line) for line in reply.iter_lines() if line.strip()]
            text = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
            frame = next((e["frame"] for e in events if e["type"] == "frame"), None)
            history.append({"question": question, "answer": text, **({"frame": frame} if frame else {})})
        return history[-1]["answer"]

    return say


@pytest.mark.parametrize("turns, total", [
    ("whats in my paint costs note | so whats that in total", "£70"),
    ("whats in my paint costs note | add it up", "£70"),
    ("whats in my paint costs note | add them up please", "£70"),
    ("total of my paint costs note", "£70"),
    ("whats van hire in total", "£200"),
])
def test_a_notes_amounts_are_added_up_with_their_currency(talk, turns, total):
    said = talk(turns)
    assert f"{total} in all" in said or f"comes to {total}" in said


def test_the_amounts_added_are_named(talk):
    said = talk("whats in my paint costs note | so whats that in total")
    assert all(part in said for part in ("£18.50", "£42", "£9.50"))


@pytest.mark.parametrize("turns", [
    "tell me about the shed job | whats left to do on it",
    "whats left to do on the shed job",
])
def test_what_is_left_on_a_note_is_its_unticked_boxes(talk, turns):
    said = talk(turns)
    assert "Fix the door" in said and "Paint the frame" in said and "Order felt" not in said


@pytest.mark.parametrize("asked", ["how many is that", "so how many is that", "how many are left"])
def test_counting_what_is_left_counts_that_list(talk, asked):
    said = talk(f"whats left to do on the shed job | {asked}")
    assert said.startswith("Two of three are still open on Shed job")


def test_which_are_done_after_a_count_is_of_the_same_list(talk):
    assert talk("whats left to do on the shed job | how many are left | which ones are done").endswith("Order felt.")


@pytest.mark.parametrize("asked, first, then", [
    ("when is the dentist and where is it", "Tuesday 20 October at 2pm", "It is at 12 Station Street."),
    ("where is the dentist and when", "at 12 Station Street", "It is Tuesday 20 October at 2pm."),
    ("where is the dentist, and what time is it", "at 12 Station Street", "It is Tuesday 20 October at 2pm."),
])
def test_two_questions_of_one_thing_are_both_answered_in_the_order_asked(talk, asked, first, then):
    said = talk(asked)
    assert first in said and said.endswith(then) and said.index(first) < said.index(then)


@pytest.mark.parametrize("asked", ["do reminders repeat", "can reminders repeat", "can a reminder repeat", "does a reminder repeat every week"])
def test_whether_reminders_repeat_is_how_they_work(talk, asked):
    said = talk(asked)
    assert "Reminders tab" in said and "weekly" in said
    assert "remind you to" not in said


def test_whether_mine_repeat_lists_the_ones_that_do(talk):
    assert "Water the balcony" in talk("do my reminders repeat")


@pytest.mark.parametrize("asked", ["do boards save by themselves", "do notes have a history"])
def test_how_a_kind_of_thing_works_is_the_apps_help_and_no_list(talk, asked):
    assert "**Where:**" in talk(asked)


def test_a_reminder_to_do_a_thing_is_still_made(talk):
    assert "call mum" in talk("do a reminder to call mum tomorrow at 9") and "tomorrow at 9am" in talk("do a reminder to call mum tomorrow at 9")


@pytest.mark.parametrize("turns, said", [
    ("how long until the car mot expires", "The Car MOT expires in 112 days (16 weeks), on Wednesday 3 February 2027."),
    ("when does my passport expire | how long until it expires", "The passport expires in 243 days"),
    ("how long until my passport expires", "Your passport expires in 243 days"),
    ("how long until my passport runs out", "Your passport runs out in 243 days"),
    ("how long until the harbor launch", "is 16 days"),
])
def test_a_countdown_reads_as_a_sentence(talk, turns, said):
    assert said in talk(turns)


@pytest.mark.parametrize("turns, days", [
    ("when does my passport expire | how long is that", "243 days"),
    ("when is the dentist | how far off is it", "6 days"),
    ("when is the dentist and where is it | how far off is it", "6 days"),
    ("when does the car mot expire | how far away is that", "112 days"),
])
def test_how_long_is_that_after_a_day_counts_to_the_day(talk, turns, days):
    said = talk(turns)
    assert days in said and "words" not in said


def test_a_day_held_in_a_notes_title_is_found(talk):
    said = talk("when does the car mot expire")
    assert said.startswith("Your notes say 3 February 2027") and "do not say" not in said


def test_a_day_the_page_writes_month_first_is_still_that_day():
    from tessellate.ai import composer_dialogue

    last = {"question": "when is the dentist and where is it", "answer": "Dentist check-up is Thursday January 14, 2027 at 10am."}
    assert composer_dialogue.follow_on("how far off is it", [last]).question == "how long until 14 January 2027"


@pytest.mark.parametrize("asked", ["whats in my paint costs note", "what is in my paint costs note"])
def test_what_is_in_a_note_is_all_of_it_and_not_one_price(talk, asked):
    said = talk(asked)
    assert all(part in said for part in ("£18.50", "£42", "£9.50"))


def test_what_is_in_a_note_is_not_the_note_of_a_reminder_so_named(talk):
    said = talk("whats in my passport note")
    assert "14 June 2027" in said and "has no note" not in said


def test_the_point_of_a_price_ends_no_line_of_a_budget():
    from tessellate.ai import composer_figures

    lines = composer_figures.budget_lines("# Paint costs\n\n- Primer £18.50\n- White paint £42. Brushes £9.50")
    assert sum(amount for _label, amount in lines.values()) == 70


@pytest.mark.parametrize("asked", ["tag all of them", "tag them", "link these", "please bookmark all of them", "note this down", "document all of this"])
def test_a_kind_said_as_a_verb_is_an_order_and_no_list(client, session, monkeypatch, asked):
    pin_clock(monkeypatch, nb.NOW)
    assert query_answer.answer(asked, session, nb.NOW) is None


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ("notes i have opened more than 10 times", "opened more than 10 times"),
        ("notes viewed at least 3 times", "opened at least 3 times"),
        ("tags used more than 5 times", "used more than 5 times"),
        ("tags used 5 times or fewer", "used at most 5 times"),
    ],
)
def test_a_bound_on_a_number_of_times_is_of_times_and_not_words(talk, asked, said):
    got = talk(asked)
    assert said in got and " words, newest" not in got.split("\n", 1)[0], got
