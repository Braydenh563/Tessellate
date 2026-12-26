"""One tick marks a job done everywhere, and undo opens it everywhere (L-general-8403)."""

from datetime import timedelta

import pytest

from tessellate.ai import done_jobs, one_tick, promises
from tessellate.core.database import Entry, Reminder
from tests._clock import SUITE_NOW, pin_clock
from tests.test_composer_route_688 import _ask

WRITTEN = SUITE_NOW.replace(tzinfo=None)
SAID = "I told Lena I'd buy her a present."
BOX = "- [ ] Buy Lena a present"
PLAN = "I want to repaint the shed door."


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _told(session, note, content):
    """What an answer is handed of `content`, a note's words."""
    return done_jobs.said(content, done_jobs.Marked(session).quotes(note, content))


@pytest.fixture
def notes(session):
    def add(content, days_ago=2):
        entry = Entry(content=content, created_at=WRITTEN - timedelta(days=days_ago))
        session.add(entry)
        session.commit()
        return entry.id

    return add


@pytest.fixture
def remind(session):
    def add(text, entry_id=None, **more):
        reminder = Reminder(text=text, entry_id=entry_id, due_at=WRITTEN + timedelta(days=1), **more)
        session.add(reminder)
        session.commit()
        return reminder.id

    return add


def _promise(client, state):
    return [p for p in client.get(f"/promises?state={state}").json()["mine"]]


def _done(session, reminder_id):
    session.expire_all()
    return session.get(Reminder, reminder_id).done


def test_the_reminder_ticked_settles_the_promise_and_reopened_opens_it(client, session, notes, remind):
    note = notes(SAID)
    (row,) = _promise(client, "open")
    made = remind("Buy her a present", note)
    client.post(f"/reminders/{made}/complete")
    assert _promise(client, "open") == [] and _promise(client, "settled")[0]["id"] == row["id"]
    client.put(f"/reminders/{made}", json={"done": False})
    assert _promise(client, "open")[0]["id"] == row["id"]


def test_the_promise_ticked_takes_its_reminder_and_undo_brings_both_back(client, session, notes, remind):
    made = remind("Buy her a present", notes(SAID))
    row = _promise(client, "open")[0]["id"]
    client.post(f"/promises/{row}", json={"state": "done"})
    assert _done(session, made)
    client.post(f"/promises/{row}", json={"state": "clear"})
    assert not _done(session, made) and _promise(client, "open")


def test_a_plan_marked_done_from_an_insight_is_done_in_the_promise_and_the_reminder(client, session, notes, remind):
    note = notes(SAID, 60)
    made = remind("Buy her a present", note)
    body = {"rule": "drift", "text": "x", "note_ids": [note], "slots": {"plan": "buy her a present"}}
    answered = client.post("/insights/done", json=body)
    assert answered.status_code == 201
    assert _done(session, made) and _promise(client, "settled")


def test_another_job_on_the_same_note_stays_open(client, session, notes, remind):
    note = notes("I told Tom I'd call him about the budget.\nI told Tom I'd send him the boiler photos.")
    call, send = remind("Call him about the budget", note), remind("Send him the boiler photos", note)
    client.post(f"/reminders/{call}/complete")
    assert not _done(session, send) and [p["what"] for p in _promise(client, "open")] == ["Send the boiler photos"]


def test_asking_for_what_is_owed_is_not_getting_it(client, session, notes, remind):
    note = notes("Tom owes me the budget.")
    client.post(f"/reminders/{remind('Ask Tom for the budget', note)}/complete")
    owed = client.get("/promises?state=open").json()
    assert owed["theirs"]


def test_a_repeating_reminder_never_ends_the_job(client, notes, remind):
    made = remind("Buy her a present", notes(SAID), recurring="weekly")
    client.post(f"/reminders/{made}/complete")
    assert _promise(client, "open")


def test_a_plan_done_is_no_longer_an_insight_and_comes_back_on_undo(client, session, notes):
    note = notes(PLAN, 60)
    plans = lambda: [p for p in client.get("/insights/patterns").json()["patterns"] if p["rule"] == "drift"]  # noqa: E731
    (row,) = plans()
    one_tick.mark(session, note, PLAN)
    assert plans() == []
    one_tick.mark(session, note, PLAN, False)
    assert plans()
    client.post("/insights/done", json=row)
    assert plans() == [] and "(done)" in _told(session, note, PLAN)
    client.post("/insights/done", json={**row, "undo": True})
    assert plans(), "undo brings the plan back"


@pytest.mark.parametrize("asked", ["what do I know about Lena?", "do I still need to buy Lena a present?", "what do I still need to do?"])
def test_every_answer_says_it_is_done(client, session, notes, monkeypatch, asked):
    note = notes(f"Lena's birthday is on 4 March. {SAID}")
    row = _promise(client, "open")[0]["id"]
    client.post(f"/promises/{row}", json={"state": "done"})
    text = _ask(client, asked)["text"]
    assert "present" not in text or "done" in text.lower() or text.lower().startswith("yes"), text
    assert "still" not in text.lower() or "present" not in text, text
    assert note


def test_the_words_of_a_job_are_found_in_other_words():
    assert done_jobs.same_job("I still need to buy a present for Lena", "Buy Lena a present")
    assert not done_jobs.same_job("Call Tom about the budget", "Call Tom about the boiler")
    assert not done_jobs.same_job("", "Buy milk") and not done_jobs.same_job("Milk", "Buy milk")


def test_the_model_reads_the_job_as_done(client, session, notes):
    note = notes(f"Lena's birthday is on 4 March. {SAID} She likes tulips.")
    promise = promises.ledger(session).promises[0]
    promises.set_state(session, promise, "done")
    session.commit()
    said = _told(session, note, f"Lena's birthday is on 4 March. {SAID} She likes tulips.")
    assert said == "Lena's birthday is on 4 March. I told Lena I'd buy her a present (done). She likes tulips."


def test_a_ticked_box_says_so_itself(session, notes):
    note = notes(BOX.replace("[ ]", "[x]"))
    assert "(done)" not in _told(session, note, BOX.replace("[ ]", "[x]"))


def _box(client, note):
    return client.get(f"/entries/{note}").json()["content"].splitlines()[-1]


def test_the_box_for_a_promise_in_another_note_is_the_same_job(client, session, notes, remind):
    """Ticked from either end, and a box in like but not the same words is left alone."""
    said, listed = notes(SAID), notes("# Weekend jobs\n\n- [ ] Buy Lena a present bag\n- [ ] Buy Lena a present")
    made = remind("Buy Lena a present", said)
    client.post(f"/reminders/{made}/complete")
    assert _promise(client, "settled") and _box(client, listed) == "- [x] Buy Lena a present"
    client.put(f"/reminders/{made}", json={"done": False})
    assert _promise(client, "open") and _box(client, listed) == "- [ ] Buy Lena a present"
    ticked = client.post(f"/note-tasks/{listed}/tick", json={"line": 3, "text": "Buy Lena a present", "done": True})
    assert ticked.status_code == 200, ticked.text
    assert _promise(client, "settled") and _done(session, made)
    text = client.get(f"/entries/{listed}").json()["content"]
    assert "- [ ] Buy Lena a present bag" in text


def test_undo_from_a_box_opens_the_promise_and_the_reminder(client, session, notes, remind):
    note = notes("- [ ] Buy Lena a present")
    said = notes(SAID)
    made = remind("Buy Lena a present", said)
    for done in (True, False):
        client.post(f"/note-tasks/{note}/tick", json={"line": 0, "text": "Buy Lena a present", "done": done})
        assert _done(session, made) is done and bool(_promise(client, "settled")) is done


def test_undo_of_done_brings_back_the_fact_it_was_confirmed_as(client, session, notes):
    notes(PLAN, 60)
    plans = lambda: [p for p in client.get("/insights/patterns").json()["patterns"] if p["rule"] == "drift"]  # noqa: E731
    client.post("/insights/confirm", json=plans()[0])
    (row,) = plans()
    assert row["confirmed_id"]
    client.post("/insights/done", json=row)
    assert plans() == []
    client.post("/insights/done", json={**row, "undo": True})
    assert plans()[0]["confirmed_id"] == row["confirmed_id"]


def test_undo_opens_it_though_a_box_in_like_words_was_read_as_it_too(client, notes, remind):
    """Closed, the promise lets go of the sentences after its end; their marks kept it done after the undo."""
    made = remind("Buy Lena a present", notes(SAID))
    listed = notes("# Weekend jobs\n\n- [ ] Buy Lena a present\n- [ ] Buy Lena a present bag", 1)
    for _ in range(2):
        client.post(f"/reminders/{made}/complete")
        assert _promise(client, "settled") and _box(client, listed) == "- [ ] Buy Lena a present bag"
        client.put(f"/reminders/{made}", json={"done": False})
        assert _promise(client, "open") and not _promise(client, "settled")


def test_a_box_ticked_leaves_the_other_box_of_its_note(client, notes):
    notes(SAID)
    listed = notes("- [ ] Buy Lena a present\n- [ ] Buy Lena a present bag", 1)
    client.post(f"/note-tasks/{listed}/tick", json={"line": 1, "text": "Buy Lena a present bag", "done": True})
    text = client.get(f"/entries/{listed}").json()["content"]
    assert text == "- [ ] Buy Lena a present\n- [x] Buy Lena a present bag"
