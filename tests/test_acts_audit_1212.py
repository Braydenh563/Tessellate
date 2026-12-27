"""The chat acts the 2026-12-12 composer and AI audits found misread (L-chat-530, 533, 550 and the rows after).

Each case is a sentence the audit typed and the reading it should have had.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands

NOW = datetime(2026, 12, 12, 10, 0)


@pytest.mark.parametrize("said", ["put a pin on the dentist note", "stick a star on the dentist note", "pin the dentist note"])
def test_pin_phrasings_pin(said):
    assert commands.read(said, NOW)["intent"] == "pin"


@pytest.mark.parametrize("said", ["remove the pin from the lentil soup note", "take the star off the lentil soup note", "unpin the lentil soup note"])
def test_unpin_phrasings_unpin(said):
    assert commands.read(said, NOW)["intent"] == "unpin"


@pytest.mark.parametrize("said", ["can I delete the lentil soup note?", "would you delete the lentil soup note?", "how do I delete the lentil soup note", "should I delete the boiler note"])
def test_a_question_about_deleting_is_not_the_order(said):
    assert commands.read(said, NOW) is None


@pytest.mark.parametrize("said", ["delete the lentil soup note", "can you delete the lentil soup note", "please delete the lentil soup note"])
def test_a_request_to_delete_still_reads(said):
    assert commands.read(said, NOW)["intent"] == "delete"


def test_an_empty_reminder_asks_what_for():
    parsed = commands.read("remind me to", NOW)
    assert parsed["text"] == "" and commands.ask_when_for(parsed).startswith("What should I remind you about")


@pytest.mark.parametrize(
    ("said", "named"),
    [("remind me at 25:00 to stretch", "25:00 is not a time"), ("remind me in -5 minutes to stretch", "-5 minutes"), ("remind me yesterday to pay rent", "Yesterday has passed")],
)
def test_an_unusable_time_is_named_back(said, named):
    parsed = commands.read(said, NOW)
    assert parsed["due_at"] is None and named in commands.ask_when_for(parsed)
    assert "reminder to" not in commands.ask_when_for(parsed)


def test_a_good_time_is_untouched():
    parsed = commands.read("remind me tomorrow to call mum", NOW)
    assert parsed["time_given"] and "unreadable" not in parsed


# --- chat-level: the acts that need a notebook (L-chat-492 onward) -----------------------------


def _events(client, question, history=None):
    import json

    body = {"question": question, "use_tools": True, "history": history or []}
    with client.stream("POST", "/chat/stream", json=body) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _said(events):
    return " ".join(e["delta"] for e in events if e["type"] == "answer")


def _card(events):
    return next((e for e in events if e["type"] == "act"), None)


def test_last_note_is_the_newest_in_every_act(client):
    client.post("/entries", json={"content": "# Old one\n\nfirst"})
    client.post("/entries", json={"content": "# Newest one\n\nsecond"})
    card = _card(_events(client, "delete my last note"))
    assert card and "Newest one" in card["label"], card


@pytest.mark.parametrize("said", ["rewrite my sleep note more formally", "fix the spelling in my last note", "write a note summarising my week"])
def test_a_writing_act_says_it_needs_a_model(client, said):
    client.post("/entries", json={"content": "# Sleep\n\nwoke up late, skipped breakfast"})
    events = _events(client, said)
    assert "needs a model" in _said(events) and _card(events) is None, _said(events)


def test_changing_a_reminder_to_a_day_reschedules_it():
    found = commands.read("change the dentist to 19 December", NOW)
    assert found and found["intent"] == "reschedule" and found["about"] == "dentist" and found["due_at"].month == 12 and found["due_at"].day == 19


def test_changing_a_setting_is_not_a_reschedule():
    assert (commands.read("change the theme to dark", NOW) or {}).get("intent") != "reschedule"


def test_an_actions_section_counts_as_open_lines(client):
    client.post("/entries", json={"content": "# Meeting\n\nActions:\n- send report\n- book room\n\nNotes: all fine"})
    text = _said(_events(client, "turn the meeting note into reminders for tomorrow"))
    assert "send report" in text or "2 reminders" in text, text


def test_a_made_quiz_is_said_and_can_be_taken_back(client):
    client.post("/entries", json={"content": "# Cloud computing\n\nCloud computing rents servers by the hour. A region is a group of data centres. Serverless runs code on demand."})
    #: Since L-chat-691 a quiz is kept only when the person says so after the score, so the
    #: saying and the taking back are read from "Save this quiz", not from the start.
    question, history = "quiz me on cloud computing with 2 questions", []
    said = _said(_events(client, question))
    assert "Quiz on" in said and "Saved to your Library" not in said, said
    for _ in range(4):
        if "Quiz finished" in said:
            break
        history.append({"question": question, "answer": said})
        question = "skip"
        said = _said(_events(client, question, history))
    assert "Quiz finished" in said, said
    history.append({"question": question, "answer": said})
    said = _said(_events(client, "Save this quiz", history))
    assert "Saved to your Library as “Quiz:" in said and "undo that" in said, said


def test_a_reminder_does_not_link_a_note_that_only_owns_the_name(client, session):

    client.post("/entries", json={"content": "# Mum's lasagne\n\nmum's lasagne uses bechamel."})
    card = _card(_events(client, "remind me every Sunday to call mum"))
    assert card and "note_id" not in card["steps"][0]["arguments"], card


def test_a_reminder_and_a_line_that_are_one_job_are_ticked_with_one_yes(client, session):
    """One tick does both (`one_tick.mark`), so there is nothing to choose between (L-chat-7963)."""
    from tessellate.ai import acts
    from tessellate.core.database import Entry, Reminder

    client.post("/entries", json={"content": "# Chores\n\n- [ ] buy milk"})
    client.post("/reminders", json={"text": "Buy milk", "due_at": "2030-12-14T09:00:00"})
    card = _card(_events(client, "mark buy milk done"))
    acts.run(session, card["steps"])
    session.expire_all()
    assert "[x] buy milk" in session.query(Entry).one().content and session.query(Reminder).one().done


def test_two_things_with_one_name_are_told_apart_with_buttons(client):
    #: A reminder that repeats is never the end of a job, so it and the line are two things.
    client.post("/entries", json={"content": "# Chores\n\n- [ ] buy milk"})
    client.post("/reminders", json={"text": "Buy milk", "due_at": "2030-12-14T09:00:00", "recurring": "weekly"})
    events = _events(client, "mark buy milk done")
    offer = next((e for e in events if e["type"] == "offer"), None)
    assert "reminder" in _said(events) and offer and len(offer["offer"]["asks"]) == 2, events
    assert "more of its name" not in _said(events)


def test_a_snooze_step_carries_one_aware_form(client):
    client.post("/reminders", json={"text": "Dentist filling", "due_at": "2030-12-14T09:00:00"})
    card = _card(_events(client, "snooze dentist filling until Monday at 9am"))
    args = card["steps"][0]["arguments"]
    assert args["due_at"].endswith("+00:00") and args["was"].endswith("+00:00"), args


@pytest.mark.parametrize("voice", ["natural", "professional"])
def test_every_confirm_line_is_the_label_then_its_closing(voice):
    import re

    from tessellate.ai import composer_replies

    label = "Snooze “Dentist filling” to Monday at 9am"
    for line in composer_replies.CONFIRM[voice]:
        said = line.format(label=label, change=label.lower())
        #: A short lead may open the line; the label is whole, then the closing words.
        assert re.match(rf"^(?:[A-Z][a-z ]+\. )?{re.escape(label)}[.?] ", said) and "{change}" not in line, said


def test_higher_chip_needs_two_amounts():
    from tessellate.ai import composer_chat

    assert not composer_chat.comparable("Bench press: 3 sets on bench, 10 reps on squat.")
    assert not composer_chat.comparable("You wrote it on 9 March and on 12 April.")
    assert composer_chat.comparable("Rent is $900. Food is $300.")


def test_day_chip_skips_a_clause_for_a_name():
    from tessellate.ai import composer_chips

    frame = {"dates": ["2027-03-09"]}
    assert composer_chips._day_chips(frame, "Maya's birthday is 9 March", "2026-12-12") == []
    assert composer_chips._day_chips(frame, "Dentist", "2026-12-12") == ["Remind me about Dentist the day before"]


def test_week_chip_needs_a_cited_date():
    from tessellate.ai import composer_chips

    frame = {"dates": ["2027-03-09"]}
    assert composer_chips.week_chips(frame, "2026-12-12", "Nothing dated in that note.") == []
    assert composer_chips.week_chips(frame, "2026-12-12", "It is on 9 March.") == [composer_chips.WEEK_CHIP]


def test_two_acts_in_one_sentence_name_the_second(client):
    client.post("/entries", json={"content": "# Dentist\n\ncheck-up at 9"})
    events = _events(client, "pin the dentist note and remind me to call them tomorrow")
    assert _card(events) and "Dentist" in _card(events)["label"], events
    assert "Not done yet" in _said(events) and "remind me to call them tomorrow" in _said(events)


def test_two_notes_in_one_delete_are_two_acts():
    from tessellate.ai import two_acts

    assert two_acts.split("delete the dentist note and the boiler note") == ("delete the dentist note", "delete the boiler note")
    assert two_acts.split("delete the dentist note") is None
