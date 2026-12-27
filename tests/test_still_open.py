"""Still open (L-general-8507): the tasks, promises, questions and late reminders in one list, over their own routes."""

from __future__ import annotations

import re
from datetime import timedelta

import pytest

from tessellate.core.database import DerivedFact, Entry, Reminder
from tests._app_js import frontend_text
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


@pytest.fixture()
def write(session):
    def add(content: str, days_ago: float = 1, **fields) -> int:
        at = SUITE_NOW - timedelta(days=days_ago)
        entry = Entry(content=content, created_at=at, updated_at=at, **fields)
        session.add(entry)
        session.commit()
        return entry.id

    return add


@pytest.fixture()
def remind(session):
    def add(text: str, in_days: float, entry_id: int | None = None, **fields) -> int:
        reminder = Reminder(text=text, due_at=SUITE_NOW + timedelta(days=in_days), entry_id=entry_id, **fields)
        session.add(reminder)
        session.commit()
        return reminder.id

    return add


def _ask(session, entry_id: int, text: str) -> int:
    fact = DerivedFact(entry_id=entry_id, kind="question", text=text, span_start=0, span_end=len(text), confidence=0.9, model="rules")
    session.add(fact)
    session.commit()
    return fact.id


def _read(client, **params) -> dict:
    reply = client.get("/still-open", params=params)
    assert reply.status_code == 200, reply.text
    return reply.json()


def _whats(reply: dict, group: str) -> list[tuple[str, str]]:
    return [(row["kind"], row["what"]) for row in reply["groups"][group]]


def test_every_kind_stands_in_its_group_and_says_where_it_is_from(client, session, write, remind):
    task = write("# Shed\n\n- [ ] Buy screws\n- [x] Buy nails")
    write("I told Lena I'd send her the photos.")
    write("Waiting on Tom for the budget.")
    asked = write("Is the boiler under guarantee?")
    _ask(session, asked, "Is the boiler under guarantee?")
    remind("Ring the bank", -2)
    remind("Water the plants", 2)
    reply = _read(client)
    assert sorted(_whats(reply, "mine")) == [("promise", "Send the photos"), ("reminder", "Ring the bank"), ("task", "Buy screws")]
    assert [row["person"] for row in reply["groups"]["theirs"]] == ["Tom"]
    assert _whats(reply, "asked") == [("question", "Is the boiler under guarantee?")]
    assert reply["groups"]["later"] == []
    assert reply["kinds"] == {"task": 1, "promise": 2, "question": 1, "reminder": 1}
    shed = next(row for row in reply["groups"]["mine"] if row["kind"] == "task")
    assert (shed["entry_id"], shed["note_title"], shed["line"]) == (task, "Shed", 2)
    assert reply["groups"]["mine"][0]["what"] == "Ring the bank" and reply["late"] == 1


def test_a_promise_written_as_a_box_is_one_row(client, write):
    write("- [ ] Send Lena the photos, I told Lena I'd send her the photos")
    reply = _read(client)
    assert sum(reply["totals"].values()) == 1


def test_a_boxed_promise_set_aside_and_parked_does_not_come_back_as_a_task(client, write):
    write("- [ ] Send Lena the photos, I told Lena I'd send her the photos")
    row = _read(client)["groups"]["mine"][0]
    box = row["box"]
    client.post(f"/promises/{row['id']}", json={"state": "dropped"})
    assert sum(_read(client)["totals"].values()) == 1, "set aside alone, it is still a task"
    client.post(f"/note-tasks/{box['entry_id']}/someday", json={"line": box["line"], "text": box["what"], "someday": True})
    assert sum(_read(client)["totals"].values()) == 0


def test_put_off_waits_in_later_and_comes_back_late_as_one_row(client, session, write, remind):
    note = write("# Shed\n\n- [ ] Buy screws")
    made = remind("Buy screws", 3, note)
    reply = _read(client)
    assert reply["groups"]["mine"] == [] and reply["groups"]["later"][0]["reminder_id"] == made
    assert reply["kinds"]["task"] == 0, "a thing put off is not counted as waiting"
    session.get(Reminder, made).due_at = SUITE_NOW - timedelta(days=1)
    session.commit()
    reply = _read(client)
    assert _whats(reply, "mine") == [("task", "Buy screws")] and reply["groups"]["mine"][0]["late"]


@pytest.mark.parametrize("content", ["I told Lena I'd send her the photos.", "Waiting on Tom for the budget."])
def test_a_promise_is_put_off_under_the_words_the_row_gives(client, write, remind, content):
    note = write(content)
    reply = _read(client)
    row = (reply["groups"]["mine"] + reply["groups"]["theirs"])[0]
    remind(row["remind_as"], 3, note)
    assert _read(client)["totals"] == {"mine": 0, "theirs": 0, "asked": 0, "later": 1}


def test_what_is_private_parked_or_binned_stays_out(client, write, remind):
    private = write("- [ ] A private thing", is_private=True)
    remind("Ring about the private thing", -1, private)
    write("- [ ] A binned thing", is_deleted=True)
    assert sum(_read(client)["totals"].values()) == 0


def test_one_kind_keeps_the_counts_of_all(client, write, remind):
    write("- [ ] Buy screws")
    remind("Ring the bank", -2)
    reply = _read(client, kind="reminder")
    assert _whats(reply, "mine") == [("reminder", "Ring the bank")]
    assert reply["kinds"]["task"] == 1


def test_a_long_group_is_cut_and_its_total_is_not(client, write):
    write("\n".join(f"- [ ] Thing number {i}" for i in range(8)))
    reply = _read(client, limit=3)
    assert len(reply["groups"]["mine"]) == 3 and reply["totals"]["mine"] == 8


BOXED = "- [ ] Send Lena the photos, I told Lena I'd send her the photos"


def test_a_reminder_made_for_a_promises_box_is_the_promises_own(client, write, remind):
    note = write(BOXED)
    row = _read(client)["groups"]["mine"][0]
    reminder = remind(row["box"]["what"], -3, note)
    reply = _read(client)
    assert [(r["kind"], r["reminder_id"]) for rows in reply["groups"].values() for r in rows] == [("promise", reminder)]


def test_a_ticked_promise_says_which_reminders_its_box_took(client, session, write, remind):
    note = write(BOXED)
    row = _read(client)["groups"]["mine"][0]
    once = remind(row["box"]["what"], 3, note)
    ticked = client.post(f"/promises/{row['id']}", json={"state": "done"}).json()
    assert [(moved["id"], moved["before"]) for moved in ticked["reminders"]] == [(once, {"done": False})]
    session.expire_all()
    assert session.get(Reminder, once).done is True


def test_a_question_in_an_archived_note_is_not_open_here(client, session, write):
    _ask(session, write("Where is the key?", archived_at=SUITE_NOW), "Where is the key?")
    _ask(session, write("Where is the lock?"), "Where is the lock?")
    assert _whats(_read(client), "asked") == [("question", "Where is the lock?")]


def _fn(source: str, name: str) -> str:
    return re.search(rf"^( *)(?:async )?function {name}\(.*?^\1\}}", source, re.S | re.M).group(0)


def test_the_tabs_count_follows_a_write_from_anywhere():
    """L-ui-modernisation-12453: Done pressed in the bell left the tab's number as it was. A write anywhere reads it again,
    once: a read the list made for its own act answers for that write."""
    source = frontend_text("still-open.js")
    heard = source[source.index('addEventListener("notebook-written"') :]
    assert "view.behind = true" in heard[:200] and "follow()" in heard[:300]
    follow = _fn(source, "follow")
    assert "!view.behind" in follow and "count()" in follow and "load()" in follow
    for name in ("load", "count"):
        assert "view.behind = false" in _fn(source, name), name
