"""The plain way to ask for an act Chat has (audit b1, 2026-12-22), and a remark that is plainly a to-do.

Nothing here is given a model: each line is read by the app's own rules, and a thing that changes keeps its card.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands
from tests._chat_acts import ask, card, events, note, remind, run, said

NOW = datetime(2026, 12, 22, 9)


@pytest.mark.parametrize(("line", "intent", "wanted"), [
    ("rename the Ideas category to Sparks", "rename_category", {"old": "Ideas", "new": "Sparks"}),
    ("add Sam as a contact with email sam@example.com", "contact_add", {"name": "Sam", "details": {"email": "sam@example.com"}}),
    ("add Sam Lee to my contacts", "contact_add", {"name": "Sam Lee"}),
    ("add an event: dentist 1 January 8:30", "event", {"due_at": datetime(2027, 1, 1, 8, 30)}),
    ("schedule lunch with Priya on Thursday at 1pm", "event", {"due_at": datetime(2026, 12, 24, 13), "people": ["Priya"]}),
    ("schedule a meeting with Sam tomorrow at 3pm", "event", {"due_at": datetime(2026, 12, 23, 15), "people": ["Sam"]}),
    ("schedule lunch with Priya on Thursday", "event", {"clock_unsaid": True, "people": ["Priya"]}),
    ("book the dentist for Friday at 3pm", "event", {"due_at": datetime(2026, 12, 25, 15)}),
    ("read me the allergy note", "open", {"about": "allergy"}),
])
def test_the_plain_way_is_read(line, intent, wanted):
    found = commands.read_typed(line, NOW)
    assert found and found["intent"] == intent, (line, found)
    assert {k: found[k] for k in wanted} == wanted


@pytest.mark.parametrize("line", ["schedule my week", "schedule my week with my reminders on Monday", "schedule my Thursday at work", "book a table", "book club at 7", "read the note", "log my run", "arrange my notes by date"])
def test_what_only_looks_like_one_is_not_an_event(line):
    found = commands.read_typed(line, NOW)
    assert not found or found["intent"] not in ("event", "contact_add", "open"), (line, found)


def test_scheduling_one_thing_offers_the_event_and_not_a_plan_of_the_day(client):
    line, act = ask(client, "schedule lunch with Priya on Thursday at 1pm")
    assert act and act["steps"][0]["name"] == "add_event", line
    line, act = ask(client, "plan my Thursday")
    assert act is None and "laid out" in line or "plan" in line.lower()


def test_two_categories_named_in_a_merge_are_merged_and_nothing_else_is(client):
    for name in ("Reading", "Ideas"):
        answered = client.post("/entries", json={"content": f"In {name}", "category": name})
        assert answered.status_code < 300
    line, act = ask(client, "merge Reading into Ideas")
    assert act and act["steps"][0]["name"] == "merge_categories", line
    line, act = ask(client, "merge Reading into Nowhere")
    #: The app-verb line, in the words 5893c70bce gave it (it no longer names a Merge button there is not).
    assert act is None and "I do not merge notes from here" in line and "category" not in line


def test_a_list_that_is_a_note_is_renamed_as_the_note(client):
    kept = note(client, "# Reading list\n\n- Dune")
    line, act = ask(client, "rename the reading list to Books")
    assert act and act["steps"][0]["arguments"]["note_id"] == kept, line
    run(client, act["steps"])
    answered = client.get(f"/entries/{kept}")
    assert answered.json()["content"] == "# Books\n\n- Dune"


def test_a_figure_for_a_goal_starts_no_counter_named_after_the_sentence(client):
    line, act = ask(client, "log 12 km on my running goal")
    assert "km on my running goal" not in (act or {}).get("label", ""), line


@pytest.mark.parametrize(("line", "wanted"), [
    ("I need to call the plumber tomorrow", "Shall I remind you to call the plumber tomorrow?"),
    ("I must email Sam on Friday", "Shall I remind you to email Sam on Friday?"),
    ("I need to renew my passport", "Shall I remind you to renew your passport tomorrow at 9?"),
])
def test_a_remark_that_is_a_to_do_is_told_how_to_be_reminded(client, line, wanted):
    note(client, "# Boiler\n\nSerial 21-19")
    turn = events(client, line)
    assert wanted in said(turn) and "couldn" not in said(turn), said(turn)
    assert card(turn) is None, "nothing is set until it is asked for (decision 79)"


@pytest.mark.parametrize("line", ["I need to know the boiler pressure", "I must admit it was great", "I have to say this is good", "I need to call the plumber tomorrow?"])
def test_an_ask_or_a_figure_of_speech_is_not_a_to_do(client, line):
    note(client, "# Garden\n\nBeans")
    assert "something to do" not in said(events(client, line))


def test_a_reminder_card_names_the_reminder(client):
    remind(client, "remind me to pay the rent tomorrow at 9am")
    line, act = ask(client, "cancel the rent reminder")
    assert act and act["label"].startswith("Remove the reminder “"), line


def test_a_figure_for_a_goal_says_it_is_a_counter_of_its_own(client):
    line, act = ask(client, "log 12 km on my running goal")
    assert "Goals keep steps, not figures" in line and act["label"] == "Start a counter for running km with 12 today", line
    run(client, act["steps"])
    line, act = ask(client, "log 5 km on my running goal")
    assert "17 in all" in act["label"], line
