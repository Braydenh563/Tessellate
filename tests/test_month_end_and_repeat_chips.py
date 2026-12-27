"""'By month end', and the reminder chips for a line that repeats or has a deadline (L-general-10050, L-chat-10050, L-general-10053).

One reader: the chat's chip, the note editor's chip and the reminder box read the same words the same way."""

from datetime import date, datetime, timedelta, timezone

import pytest

from tessellate.ai import offers, recognise, reminder_parser, reminder_suggest
from tessellate.entry import timewords

NOW = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "said, day",
    [
        ("File taxes by month end", date(2026, 12, 31)),
        ("Pay rent at month end", date(2026, 12, 31)),
        ("Send the accounts before month-end", date(2026, 12, 31)),
        ("Close the books by the month's end", date(2026, 12, 31)),
        ("Renew it by year end", date(2026, 12, 31)),
        ("Invoice due at EOM", date(2026, 12, 31)),
    ],
)
def test_month_end_is_read_by_both_readers(said, day):
    read = reminder_parser.read_by_rule(said, NOW)
    assert read and read["due_at"].date() == day
    assert [m.at for m in timewords.find(said, NOW)] == [day]


def test_a_month_end_report_is_a_thing_not_a_day():
    assert not [s for s in recognise.recognise("Read the month end report", now=NOW) if s.kind == "date"]


@pytest.mark.parametrize(
    "said, words, due, repeat",
    [
        ("Bins go out every Tuesday", "Bins go out", date(2026, 12, 15), "weekly"),
        ("Standup every weekday at 9am", "Standup", date(2026, 12, 11), "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
        ("Plant garlic by the end of the month", "Plant garlic", date(2026, 12, 31), "none"),
        ("Plant garlic by month end", "Plant garlic", date(2026, 12, 31), "none"),
    ],
)
def test_the_chat_offers_it(said, words, due, repeat):
    found = reminder_suggest.suggest(said, NOW)
    assert found and (found["text"], found["due_at"].date(), found.get("recurring", "none")) == (words, due, repeat)


@pytest.mark.parametrize(
    "said",
    [
        "I drink coffee every morning",
        "The old bus came every Sunday",
        "Sam goes swimming every Tuesday",
        "The sun rises every morning",
        "I love walking on Sundays",
        "We used to meet every Friday",
        "The bins no longer go out every Tuesday",
        "Do bins go out every Tuesday",
        "Prices rose by the end of the month",
        "He finished it by Friday",
        "Read the month end report",
    ],
)
def test_a_habit_a_question_or_what_is_over_is_not_offered(said):
    assert reminder_suggest.suggest(said, NOW) is None


@pytest.mark.parametrize(
    "line, words, due, repeat",
    [
        ("bins go out every Tuesday", "Bins go out", "2026-12-15", "weekly"),
        ("Standup every weekday at 9am", "Standup", "2026-12-11", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
        ("Pay rent on the 1st of every month", "Pay rent", "2027-01-01", "monthly"),
    ],
)
def test_the_note_editor_offers_a_repeat(session, line, words, due, repeat):
    found = [o for o in offers.offers(session, line, now=NOW) if o["kind"] == "reminder"]
    assert len(found) == 1
    value = found[0]["value"]
    assert (value["text"], value["due_at"][:10], value["recurring"]) == (words, due, repeat)
    assert "every" in found[0]["label"].lower() or "weekday" in found[0]["label"].lower()


def test_the_chats_suggestion_says_that_it_repeats(client):
    """The chip read "Bins go out, in 2 days": nothing told a weekly one from a single one before the press."""
    say = lambda text: client.post("/reminders/suggest", json={"text": text}).json()["suggestion"]  # noqa: E731
    assert say("Bins go out every Tuesday")["repeat_words"] == "weekly"
    assert say("Standup every weekday at 9am")["repeat_words"] == "every weekday"
    assert say("Plant garlic by month end")["repeat_words"] is None


def test_setting_one_days_repeat_keeps_the_other_days_offer(client):
    text = "Gym every Tuesday\nGym every Friday"
    offers = lambda body: [o for o in client.post("/read/offers", json=body).json()["offers"] if o["kind"] == "reminder"]  # noqa: E731
    note = client.post("/entries", json={"content": text}).json()["id"]
    first, second = offers({"content": text, "entry_id": note})
    client.post("/reminders", json={**first["value"], "entry_id": note})
    assert [o["label"] for o in offers({"content": text, "entry_id": note})] == [second["label"]]


@pytest.mark.parametrize("line", ["Check the smoke alarm every month", "Water the plants every week", "Invoice the client every other month", "Bins go out every Tuesday"])
def test_a_repeat_already_set_is_not_offered_again_later_or_once_moved(client, session, line):
    note = client.post("/entries", json={"content": line}).json()["id"]
    [first] = [o for o in offers.offers(session, line, now=NOW, entry_id=note) if o["kind"] == "reminder"]
    made = client.post("/reminders", json={**first["value"], "due_at": "2031-01-01T09:00:00+00:00", "entry_id": note})
    assert made.status_code == 201 or made.status_code == 200
    later = NOW + timedelta(days=9)
    assert [o for o in offers.offers(session, line, now=later, entry_id=note) if o["kind"] == "reminder"] == []


@pytest.mark.parametrize("said", ["Priya leads standup every Monday", "Our neighbour mows the lawn every Saturday"])
def test_another_persons_habit_is_not_offered(said):
    assert reminder_suggest.suggest(said, NOW) is None


def test_a_note_offer_reads_the_persons_zone_across_the_clock_change(client, monkeypatch):
    """A fixed offset set 10:00 London for a day after the clocks went forward."""
    from tessellate.api import routes_read
    from tessellate.core import deps

    deps.get_config().set_preference("timezone", "Europe/London")
    monkeypatch.setattr(routes_read, "utcnow", lambda: datetime(2027, 3, 27, 12, 0, tzinfo=timezone.utc))
    found = client.post("/read/offers", json={"content": "every other Tuesday put the bins out"}).json()["offers"]
    [offer] = [o for o in found if o["kind"] == "reminder"]
    assert offer["value"]["due_at"] == "2027-03-30T09:00+01:00"


def test_a_note_offer_carries_the_line_it_was_read_from(session):
    [offer] = [o for o in offers.offers(session, "Notes\n- Call mum tomorrow\nBye", now=NOW) if o["kind"] == "reminder"]
    assert offer["line"] == "- Call mum tomorrow"
