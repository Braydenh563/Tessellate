"""Acts on more than one thing, asked in chat with no model (the 2026-12-22 audits): a tag off
every note that has it, the reminders of a week or about a subject, two notes linked."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests._chat_acts import ask, note, remind, run
from tests._clock import pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 22, 10, 0))  # a Tuesday


@pytest.fixture
def tagged(client):
    return [note(client, "# Harbor retro\n\nWe met.", "batchtag"), note(client, "# Sourdough\n\nFlour.", "batchtag"),
            note(client, "# Call Grandma\n\nAbout tea."), note(client, "# Boiler\n\nCall the boiler man.")]


@pytest.mark.parametrize("sentence", [
    "remove the tag batchtag from all notes", "remove the tag batchtag from all my notes", "take the batchtag tag off every note",
    "remove #batchtag from everything", "delete the tag batchtag from all of my notes", "untag batchtag from all notes", "strip batchtag tag from each note",
])
def test_a_tag_comes_off_every_note_that_has_it(client, tagged, sentence):
    line, act = ask(client, sentence)
    assert act, line
    (step,) = act["steps"]
    assert step["name"] == "tag_note" and sorted(step["arguments"]["note_ids"]) == sorted(tagged[:2])
    assert "2 notes" in act["label"] and len(act["items"]) == 2
    done = run(client, act["steps"])
    assert "2 notes" in str(done), done
    answered = client.get(f"/entries/{tagged[0]}")
    assert answered.json()["tags"] == []
    run(client, done["undo"])
    answered = client.get(f"/entries/{tagged[0]}")
    assert answered.json()["tags"] == ["batchtag"]


def test_a_tag_no_note_has_is_said_so(client, tagged):
    line, act = ask(client, "remove the tag garden from all notes")
    assert act is None and "garden" in line and "no note" in line.lower()


def test_a_private_note_keeps_its_tag(client, session, tagged):
    from tessellate.core.database import Entry

    session.get(Entry, tagged[0]).is_private = True
    session.commit()
    _, act = ask(client, "remove the tag batchtag from all notes")
    assert act["steps"][0]["arguments"]["note_ids"] == [tagged[1]]


def test_the_count_is_of_the_notes_that_changed(client, tagged):
    done = run(client, [{"name": "tag_note", "arguments": {"note_ids": tagged, "remove": ["batchtag"]}}])
    assert "2 notes" in str(done), done


def test_all_is_never_read_as_a_slip():
    from tessellate.ai import question_noise

    assert question_noise.guided("take the tag x off all notes", lambda t: "call" in t) is None


@pytest.fixture
def reminders(client):
    for sentence in ("remind me today at 6pm to water the plants", "remind me to call the boiler man on Thursday at 10am",
                     "remind me to book the boiler service on Friday at 10am", "remind me to pay the rent on Monday at 9am"):
        remind(client, sentence)


@pytest.mark.parametrize(("sentence", "names"), [
    ("clear my reminders for this week", ["Water the plants", "Call the boiler man", "Book the boiler service"]),
    ("cancel all reminders about the boiler", ["Call the boiler man", "Book the boiler service"]),
    ("delete my reminders about the boiler", ["Call the boiler man", "Book the boiler service"]),
    ("delete all my boiler reminders", ["Call the boiler man", "Book the boiler service"]),
    ("cancel today's reminders", ["Water the plants"]),
    ("cancel all reminders on Monday", ["Pay the rent"]),
])
def test_reminders_are_cancelled_as_a_set(client, reminders, sentence, names):
    line, act = ask(client, sentence)
    assert act, line
    assert [s["name"] for s in act["steps"]] == ["delete_reminder"] * len(names)
    assert all(any(name in row for row in [act["label"], *act["items"]]) for name in names), act["items"]
    done = run(client, act["steps"])
    assert len(done["undo"]) >= 1
    run(client, done["undo"])


@pytest.mark.parametrize("sentence", ["complete everything due today", "mark today's reminders as done", "tick off all the reminders due today", "finish everything for today"])
def test_what_is_due_is_ticked_as_a_set(client, reminders, sentence):
    line, act = ask(client, sentence)
    assert act, line
    assert [(s["name"], s["arguments"]["done"]) for s in act["steps"]] == [("complete_reminder", True)]


def test_overdue_reminders_are_a_set(client, reminders, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 24, 12, 0))
    _, act = ask(client, "complete all overdue reminders")
    assert len(act["steps"]) == 2 and "overdue" in act["label"]


def test_a_set_with_nothing_in_it_says_so(client, reminders):
    line, act = ask(client, "cancel all reminders about the garden")
    assert act is None and "no reminder" in line.lower() and "garden" in line
    line, act = ask(client, "complete everything due tomorrow")
    assert act is None and "tomorrow" in line


@pytest.mark.parametrize("sentence", ["delete all reminders", "delete all my reminders", "clear my reminders", "cancel every reminder", "remove all of my reminders"])
def test_every_reminder_at_once_is_refused_with_the_way(client, reminders, sentence):
    line, act = ask(client, sentence)
    assert act is None
    assert "in one go" in line and "this week" in line and "“all”" not in line


def test_one_reminder_is_still_one(client, reminders):
    _, act = ask(client, "cancel the rent reminder")
    assert len(act["steps"]) == 1 and "Pay the rent" in act["label"]


def test_two_notes_on_a_subject_are_linked(client):
    one, two = note(client, "# Lentil soup\n\nSoak."), note(client, "# Tomato soup\n\nChop.")
    for sentence in ("link the soup notes", "link my two soup notes together", "link the notes about soup"):
        line, act = ask(client, sentence)
        assert act, line
        assert {act["steps"][0]["arguments"]["note_id"], act["steps"][0]["arguments"]["other_note_id"]} == {one, two}
    note(client, "# Leek soup\n\nStir.")
    line, act = ask(client, "link the soup notes")
    assert act is None and "Leek soup" in line and "which two" in line.lower()


def test_two_things_with_one_verb_are_two_acts(client):
    note(client, "# Dentist\n\nMill Road."), note(client, "# Packing list\n\n- [ ] socks")
    line, act = ask(client, "delete the dentist note and the packing list")
    assert act and "Dentist" in act["label"] and "and the packing" not in act["label"]
    assert "Not done yet" in line and "packing list" in line


@pytest.mark.parametrize("sentence, second", [("tag the dentist note as urgent and pin it", "pin it"), ("tag the dentist note urgent, then favourite it", None)])
def test_a_second_act_that_says_it_is_still_a_second_act(client, sentence, second):
    """"I could not tell which note to tag": the whole sentence was read as one (audit 1222)."""
    note(client, "# Dentist\n\nMill Road.")
    line, act = ask(client, sentence.replace(", then", " and then"))
    assert act and act["steps"][0]["arguments"]["add"] == ["urgent"], line
    assert "Not done yet" in line and (second or "favourite it") in line


def test_a_tag_named_before_a_note_comes_off_it(client):
    one = note(client, "# Harbor project\n\nLaunch.", "work")
    note(client, "# Harbor retro\n\nMet.", "work")
    for sentence in ("remove the tag work from Harbor project", "take the work tag off the Harbor project note"):
        line, act = ask(client, sentence)
        assert act and act["steps"][0]["arguments"]["note_ids"] == [one], (sentence, line)
