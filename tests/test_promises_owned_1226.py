"""A meeting's action item with somebody's name on it is a promise they made; a first name is enough for a reminder's brief."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.ai import promises
from tessellate.core.database import Entity, EntityMention, Entry
from tests._clock import SUITE_NOW, pin_clock

HEAD = "---\ntype: Meeting\ndate: 2026-07-30 10:00\nattendees: [Priya, Tomas]\n---\n# Harbour sync\n\n## Action items\n"


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


@pytest.fixture()
def write(session):
    def add(days_ago: float, content: str) -> int:
        entry = Entry(content=content, created_at=SUITE_NOW - timedelta(days=days_ago))
        session.add(entry)
        session.commit()
        return entry.id

    return add


def _read(session, state="open"):
    ledger = promises.Ledger(session)
    return [(p.side, ledger.people.name(p.person), p.what, p.due.isoformat() if p.due else None) for p in ledger.of(state)]


@pytest.mark.parametrize(
    ("line", "what", "due"),
    [
        ("Send the deposit form @Priya by 2026-08-07", "Send the deposit form", "2026-08-07"),
        ("Send the deposit form by 2026-08-07 @Priya !high", "Send the deposit form", "2026-08-07"),
        ("@Priya to send the deposit form", "Send the deposit form", None),
        ("Running order (@Priya)", "Running order", None),
        ("Send the deposit form [[@Priya]]", "Send the deposit form", None),
    ],
)
def test_an_owned_action_item_is_owed_by_its_owner(session, write, line, what, due):
    write(2, f"{HEAD}- [ ] {line}\n")
    assert _read(session) == [("theirs", "Priya", what, due)]


@pytest.mark.parametrize("line", ["Draft the running order", "Send @Priya the form", "Talk to @Priya", "Call @Priya"])
def test_an_item_that_only_names_somebody_is_not_owed_by_them(session, write, line):
    write(2, f"{HEAD}- [ ] {line}\n")
    assert [row for row in _read(session) if row[0] == "theirs"] == []


@pytest.mark.parametrize(
    "line",
    ["Pay @Priya", "Visit @Priya by Friday", "Update @Priya", "Interview @Priya", "Please pay @Priya", "Book a room and interview @Priya",
     "Send form to Sam, cc @Priya", "Send the form, cc: @Priya"],
)
def test_a_name_that_is_the_object_of_the_task_is_part_of_it(session, write, line):
    write(2, f"{HEAD}- [ ] {line}\n")
    assert [row for row in _read(session) if row[0] == "theirs"] == []


@pytest.mark.parametrize(
    ("line", "what"),
    [
        ("Priya to send the form", "Send the form"),
        ("Send the form @Priya", "Send the form"),
        ("Priya: send the form", "Send the form"),
        ("Send the update @Priya", "Send the update"),
        ("Prepare the pay review @Priya", "Prepare the pay review"),
    ],
)
def test_a_task_with_its_object_before_the_name_stays_owed_by_them(session, write, line, what):
    write(2, f"{HEAD}- [ ] {line}\n")
    assert [row[1:3] for row in _read(session) if row[0] == "theirs"] == [("Priya", what)]


def test_outside_a_meeting_a_box_with_a_name_is_the_writers_own(session, write):
    write(2, "# Errands\n\n- [ ] Send the deposit form @Priya\n")
    assert [row for row in _read(session) if row[0] == "theirs"] == []


def test_a_tick_or_a_later_note_settles_it_and_a_full_name_is_the_same_person(session, write):
    session.add(Entity(name="Priya Shah", kind="person"))
    write(3, f"{HEAD}- [x] Book the ferry @Tomas\n- [ ] Send the deposit form @Priya\n")
    assert [row[2] for row in _read(session)] == ["Send the deposit form"]
    assert [row[2] for row in _read(session, "settled")] == ["Book the ferry"]
    write(1, "Priya Shah sent the deposit form.")
    assert _read(session) == []


def test_what_i_took_on_is_not_owed_to_me(session, write, client):
    client.put("/preferences", json={"display_name": "Tomas Reyes"})
    write(2, f"{HEAD}- [ ] Book the ferry @Tomas\n- [ ] Send the deposit form @Priya\n")
    assert [row[2] for row in _read(session)] == ["Send the deposit form"]


def _brief(client, session, *names):
    note = client.post("/entries", json={"content": "# Venue\n\nThe boathouse, " + " and ".join(names)}).json()["id"]
    for name in names:
        entity = Entity(name=name, kind="person")
        session.add(entity)
        session.flush()
        session.add(EntityMention(entity_id=entity.id, entry_id=note))
    session.commit()
    client.post("/entries", json={"content": "Priya Shah said she will send the floor plan."})
    due = (SUITE_NOW + timedelta(hours=2)).isoformat()
    reminder = client.post("/reminders", json={"text": "Call Priya about the boathouse", "due_at": due}).json()["id"]
    return [client.get(f"/reminders/{reminder}/brief{part}").json() for part in ("", "/promises")]


def test_a_first_name_nobody_else_has_brings_the_brief(client, session):
    notes, open_now = _brief(client, session, "Priya Shah", "Tomas Reyes")
    assert notes["names"] == ["Priya Shah"] and [n["title"] for n in notes["notes"]] == ["Venue"]
    assert [p["what"] for p in open_now["promises"]] == ["Send the floor plan"]


def test_a_first_name_two_people_have_is_neither(client, session):
    notes, open_now = _brief(client, session, "Priya Shah", "Priya Nair")
    assert notes == {"names": [], "notes": []} and open_now["promises"] == []
