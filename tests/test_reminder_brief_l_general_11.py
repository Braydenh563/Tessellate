"""Source text: the toast and the sheet run only when the minute poll fires a reminder in a browser; the last test checks the wiring is there, and the sweep that drove it (toast, Brief, sheet rows, the note opened) is recorded on the LEDGER row.

L-general-11: a reminder that names a person or topic brings the last notes
about them when it fires. `GET /reminders/{id}/brief` answers with the names
the reminder's words hold (the notebook's entities, aliases included) and the
newest visible notes naming them; the fire-time toast offers Brief only when
there is something to show, and the sheet lists the notes.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from tests._app_js import frontend_text
from tests._clock import SUITE_NOW, pin_clock
from tessellate.core.database import Entity, EntityMention, Entry


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _soon() -> str:
    return (SUITE_NOW + timedelta(hours=2)).isoformat()


def _entity(session, name, entry_ids, aliases=()):
    entity = Entity(name=name, aliases=list(aliases))
    session.add(entity)
    session.flush()
    for entry_id in entry_ids:
        session.add(EntityMention(entity_id=entity.id, entry_id=entry_id))
    session.commit()
    return entity.id


def _note(client, session, content, days_ago):
    made = client.post("/entries", json={"content": content}).json()
    entry = session.get(Entry, made["id"])
    entry.updated_at = SUITE_NOW - timedelta(days=days_ago)
    session.commit()
    return made["id"]


def _remind(client, text, **extra):
    made = client.post("/reminders", json={"text": text, "due_at": _soon(), **extra})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def test_a_reminder_naming_a_person_brings_their_newest_notes(client, session):
    old = _note(client, session, "# Kiln budget\nSam Lee wants a quote", 30)
    new = _note(client, session, "# Glaze test\nSam Lee liked the blue", 2)
    other = _note(client, session, "# Shopping\nmilk", 1)
    _entity(session, "Sam Lee", [old, new])
    reminder = _remind(client, "Meet Sam Lee about the kiln")

    brief = client.get(f"/reminders/{reminder}/brief").json()
    assert brief["names"] == ["Sam Lee"]
    assert [n["id"] for n in brief["notes"]] == [new, old]
    assert brief["notes"][0]["title"] == "Glaze test"
    assert other not in [n["id"] for n in brief["notes"]]


def test_an_alias_counts_and_the_cap_holds(client, session):
    ids = [_note(client, session, f"# Call {i}\nSammy rang", i) for i in range(8)]
    _entity(session, "Sam Lee", ids, aliases=["Sammy"])
    brief = client.get(f"/reminders/{_remind(client, 'Ring sammy back')}/brief").json()
    assert brief["names"] == ["Sam Lee"]
    assert [n["id"] for n in brief["notes"]] == ids[:5]


def test_a_reminder_naming_nobody_has_an_empty_brief(client, session):
    _entity(session, "Sam Lee", [_note(client, session, "Sam Lee", 1)])
    brief = client.get(f"/reminders/{_remind(client, 'Water the plants')}/brief").json()
    assert brief == {"names": [], "notes": []}


def test_a_name_inside_a_longer_word_does_not_count(client, session):
    _entity(session, "Ann", [_note(client, session, "Ann came", 1)])
    brief = client.get(f"/reminders/{_remind(client, 'Pay the annual fee')}/brief").json()
    assert brief["notes"] == []


def test_private_and_binned_notes_and_the_target_stay_out(client, session):
    shown = _note(client, session, "# Seen\nSam Lee", 3)
    hidden = _note(client, session, "# Hidden\nSam Lee", 1)
    binned = _note(client, session, "# Gone\nSam Lee", 1)
    target = _note(client, session, "# Agenda\nSam Lee", 1)
    session.get(Entry, hidden).is_private = True
    session.get(Entry, binned).is_deleted = True
    session.commit()
    _entity(session, "Sam Lee", [shown, hidden, binned, target])
    reminder = _remind(client, "Meet Sam Lee", entry_id=target)
    assert [n["id"] for n in client.get(f"/reminders/{reminder}/brief").json()["notes"]] == [shown]


def test_notes_from_another_space_stay_out(client, session):
    here = _note(client, session, "# Here\nSam Lee", 3)
    there = _note(client, session, "# There\nSam Lee", 1)
    session.get(Entry, there).workspace_id = "work"
    session.commit()
    _entity(session, "Sam Lee", [here, there])
    reminder = _remind(client, "Meet Sam Lee")
    assert [n["id"] for n in client.get(f"/reminders/{reminder}/brief").json()["notes"]] == [here]


def test_a_name_whose_notes_are_all_hidden_is_not_named(client, session):
    hidden = _note(client, session, "# Hidden\nSam Lee", 1)
    session.get(Entry, hidden).is_private = True
    session.commit()
    _entity(session, "Sam Lee", [hidden])
    assert client.get(f"/reminders/{_remind(client, 'Meet Sam Lee')}/brief").json() == {"names": [], "notes": []}


def test_a_merged_entity_is_found_by_its_survivor(client, session):
    note = _note(client, session, "# Kiln\nSam Lee", 1)
    survivor = _entity(session, "Samuel Lee", [note], aliases=["Sam Lee"])
    old = Entity(name="Sam Lee", merged_into=survivor)
    session.add(old)
    session.commit()
    brief = client.get(f"/reminders/{_remind(client, 'Meet Sam Lee')}/brief").json()
    assert brief["names"] == ["Samuel Lee"] and [n["id"] for n in brief["notes"]] == [note]


def test_a_missing_reminder_is_a_404(client):
    assert client.get("/reminders/9999/brief").status_code == 404


def test_the_fire_time_toast_offers_the_brief():
    notify = frontend_text("reminder-notify.js")
    assert "/brief" in notify
    assert 'toastAction(' in notify and '"Brief"' in notify
    assert "openSheet(" in notify and "connectionRowEl(" in notify
    #: An early alert is the moment to read up, so it asks too; the private overlay never does.
    assert "reminderBriefSheet" in notify
    #: The toast never waits on a stalled server: the brief races BRIEF_WAIT_MS, then the plain toast shows.
    asked = notify[notify.index("async function reminderBrief") :]
    assert "Promise.race(" in asked[: asked.index("function reminderBriefSheet")] and "BRIEF_WAIT_MS = 1500" in notify


def test_a_reminder_on_a_tagged_note_does_not_name_the_tag_as_a_topic(client, session):
    """L-general-102: the brief reads the reminder's words only; the target note's tag is not a topic."""
    target = _note(client, session, "# Kiln plan\n#pottery firing schedule", 3)
    other = _note(client, session, "# Glaze shelf\n#pottery blue glaze", 1)
    _entity(session, "pottery", [other])
    reminder = _remind(client, "Call the supplier", entry_id=target)
    brief = client.get(f"/reminders/{reminder}/brief").json()
    assert brief == {"names": [], "notes": []}


def test_what_is_open_with_the_person_comes_with_it(client, session):
    said = _note(client, session, "I told Sam I'd send him the glaze recipe. Sam owes me a quote.", 1)
    _note(client, session, "I told Ann I'd ring her.", 1)
    brief = client.get(f"/reminders/{_remind(client, 'Coffee with Sam')}/brief/promises").json()
    assert brief["names"] == ["Sam"]
    assert [(p["side"], p["what"], p["said"][0]["entry_id"]) for p in brief["promises"]] == [
        ("mine", "Send the glaze recipe", said),
        ("theirs", "A quote", said),
    ]


def test_the_notes_never_wait_for_the_promises_and_nobody_named_works_nothing_out(client, session, monkeypatch):
    """A slow ledger dropped the notes that used to show: the toast gives each lookup a moment and no more."""
    note = _note(client, session, "# Kiln\nI told Sam Lee I'd send the quote.", 1)
    _entity(session, "Sam Lee", [note])
    named, nobody = _remind(client, "Meet sam lee"), _remind(client, "Water the plants")

    def never(*_a, **_k):
        raise AssertionError("the whole ledger was worked out")

    with monkeypatch.context() as slow:
        slow.setattr("tessellate.ai.promises.Ledger.__init__", never)
        assert [n["id"] for n in client.get(f"/reminders/{named}/brief").json()["notes"]] == [note]
        assert client.get(f"/reminders/{nobody}/brief/promises").json() == {"names": [], "promises": []}
    assert [p["what"] for p in client.get(f"/reminders/{named}/brief/promises").json()["promises"]] == ["Send the quote"]


def test_a_private_spaces_reminder_says_nothing_of_its_promises(client, session, monkeypatch):
    _note(client, session, "I told Sam I'd send him the recipe.", 1)
    reminder = _remind(client, "Coffee with Sam")
    monkeypatch.setattr("tessellate.api.routes_reminder_brief._notice", lambda *_a: {"text": "A reminder"})
    assert client.get(f"/reminders/{reminder}/brief/promises").json() == {"names": [], "promises": []}


def test_the_toast_asks_for_both_and_keeps_whichever_came():
    notify = frontend_text("reminder-notify.js")
    ask = notify[notify.index("async function reminderBrief(") : notify.index("async function reminderBriefSheet(")]
    assert "/brief`" in ask and "/brief/promises`" in ask and "/brief/contacts`" in ask and "Promise.all(" in ask
