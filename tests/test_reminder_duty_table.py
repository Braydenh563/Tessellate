"""What earns a reminder chip (L-general-10810, L-general-10812): a duty of the owner, still ahead. A thing to do or a
thing due, theirs. Negation, asks of the app, feelings and habits about a day, other people's habits, quotes and
questions earn none. The same words are read by the chat's chip and, for a note's line, by the editor's."""

from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from tessellate.ai import composer_plan, offers, reminder_suggest, said_where
from tessellate.ai.recognise_rules import next_occurrence
from tests._clock import SUITE_NOW, pin_clock

#: A Monday, 09:00.
NOW = datetime(2026, 10, 26, 9, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


#: A duty: offered.
DUTY = """
I need to call the dentist on Friday
I have to pay the invoice by 3 November
I must renew the car insurance by 12 November
I should email Priya tomorrow
I'm going to book the venue next Monday
I've got to hand in the form on Thursday
We need to order the cake by Saturday
We have to submit the grant by 30 November
I'll ring the plumber tomorrow at 9am
I need to water the plants on Thursday
Don't forget to send the report tomorrow at 9am
Don't forget to take the bins out tonight
I mustn't forget to post the parcel on Wednesday
I can't forget to feed the cat tonight
I need to not only call Sam but also write to him on Friday
I need to pay the fine no later than Friday
must book the venue next week
need to call the bank on Thursday
todo: submit the report by 5pm
call mum on sunday about christmas plans
take the bins out tonight
pay the council tax on 1 November
renew my passport before 30 November
buy a present for Sam by Friday
book the car in for Tuesday
send the invoice to Acme on 2 November
water the tomatoes tomorrow morning
pick up the dry cleaning on Wednesday
return the library books by Friday
cancel the gym membership before 1 November
Call the school at 3pm tomorrow
Email the landlord on Monday
Print the tickets tonight
Charge the camera battery tonight
Sign the lease on Friday
Feed the neighbour's cat on Saturday
Review the budget on Friday
Plan the party on 5 November
Ask Priya about the keys tomorrow
Tell Sam about the meeting on Friday
exam on 24 november at 9am
the plumber is coming thursday between 8 and 10
Dentist on Friday at 2pm
My flight is on 3 November at 7am
The deadline is on Friday
The rent is due on 1 November
My MOT is due on 14 November
The interview is on Wednesday at 10
Bins go out every Tuesday
bins are collected every Thursday
Rent is due on the 1st of every month
Council tax is due on the 5th of each month
Pay rent on the 1st of every month
Pay rent at month end
File taxes by month end
Check the smoke alarm every month
Water the plants every week
Invoice the client every other month
every other Tuesday put the bins out
Every Friday submit the timesheet
Gym every Tuesday
Standup every weekday at 9am
Piano lesson every Wednesday at 4pm
Team meeting every Monday at 10am
Choir practice every Thursday at 7pm
Take my tablets every day at 8am
I need to take my tablets every morning at 8
Back up the laptop every Sunday
Change the bedsheets every other Sunday
Every Monday: send the weekly update
Mow the lawn every Saturday
My car payment comes out on the 3rd of every month
Put the recycling out every other Friday
Don't forget the bins every Tuesday
Plant garlic by the end of the month
Call the plumber about the boiler not heating tomorrow
Take back the shoes that don't fit on Monday
Fix the tap that won't stop dripping on Saturday
Call the bank because the card isn't working tomorrow
Renew the not-for-profit registration on 3 May
I must not miss the train on Friday
Write a card for mum on Friday
Plan a party for 3 May
Send the notes to Sam on Friday
Pay the reminder notice on Friday
Send us the signed contract by Friday
Book us a table on Saturday
Book it for Friday
Email Jo to say we are coming on Friday
Thank you cards are due on Friday
It is due on 3 March
Return the books I borrowed on Friday
Call the man who was here tomorrow
Do the taxes on Friday
Do laundry tomorrow
Have the car serviced on 3 May
Ask the vet why the dog isn't eating on Friday
Collect the parcel they couldn't deliver tomorrow
Cancel the subscription I never use before 3 May
Replace the bulb that doesn't work on Saturday
Email Sam if they haven't replied by Friday
Order the part we were waiting for on Monday
Pay the man who did the fence on Friday
Move the car on Friday
Delete the old photos on Saturday
Stop the newspaper delivery on 3 May
Set up the new router tomorrow
Draft a letter to the landlord on Friday
Write the report on Friday
Read the meter on 3 May
I need to take back the jacket that doesn't fit on Friday
I need to renew the no-claims letter by Friday
I have to see the doctor who was so helpful on Friday
Don't miss the deadline on Friday
We mustn't run out of milk, buy some tomorrow
It's due on Friday
""".strip().splitlines()

#: No duty: nothing offered.
NONE = """
Bins don't go out every Tuesday
Bins won't go out on Friday
The bins aren't collected every Tuesday
He doesn't need to come on Friday
I don't need to call the dentist on Friday
I won't call mum on Sunday
I can't make the meeting on Friday
I shouldn't email him tomorrow
No bins every Tuesday
No need to water the plants on Thursday
Never call the bank on a Friday
I never go to the gym on Monday
The dentist isn't on Friday
Rent isn't due until the 3rd of every month
We're not having standup every Monday
Stop going to the gym every Monday
Stop reminding me about the bins every Tuesday
Delete the reminder for the dentist on Friday
Cancel my reminder for tomorrow
Move the bins reminder to Thursday
Draft a plan for next week
Write me a poem about Friday
Sort my notes from Monday
Download my notes from 3 March
Tell me my reminders for next week
Show my notes from last Friday
Find the note about the meeting on Monday
Summarise what I wrote on Friday
List everything due next week
Plan my week for next Monday
Give me a plan for tomorrow
Make a list of jobs for Saturday
Search my notes for the exam on 3 November
Open the meeting note from 5 November
Every Monday is awful
Every Tuesday feels long
Mondays are the worst
Fridays are my favourite
I love walking on Sundays
I hate Mondays
Tomorrow is going to be stressful
Next week will be busy
Today feels like a good day
Sunday was lovely
I am dreading Friday
I'm so tired this morning
Trains are late every Monday
Traffic is terrible every Friday
The cat wakes me every morning
The sun rises every morning
The dog barks every night
It rains every Saturday
My sister swims every Tuesday
My boss works late every Wednesday
Sam goes swimming every Tuesday
Priya leads standup every Monday
Our neighbour mows the lawn every Saturday
Mum rings every Sunday
Dad cooks every Friday
Everyone leaves early on Fridays
The kids watch TV every evening
I drink coffee every morning
I run every morning
We used to meet every Friday
The old bus came every Sunday
The bins no longer go out every Tuesday
"Call me on Friday," she said
The sign says "bins go out every Tuesday"
He texted "pay the rent tomorrow"
Do bins go out every Tuesday
When is the rent due every month?
Should I call mum on Sunday
Is the dentist on Friday?
Gym every Tuesday?
Bins go out every Tuesday?
What is on tomorrow
I called the dentist on Friday
I needed to call the dentist last Friday
We had standup every Monday
Friday
Don't call the bank on Friday
Never book a table on a Saturday
Do not pay the invoice on Friday
I will definitely not go on Friday
I need to not call her on Friday
I can't make it on Friday
We aren't going to the party on Saturday
The post isn't collected on Saturday
Book club isn't on Friday
May I call you on Friday
Will the plumber come on Friday
Will Sam come on Friday
Have you paid the rent on Friday
Do we have football on Saturday
Do the kids have swimming on Friday
Can we meet on Friday
Should the bins go out on Friday
Is it due on 3 March
Show me the list for Friday
Give me a plan for Saturday
Remove the reminder about the bins on Friday
Snooze the dentist reminder until Friday
Read my notes from Friday
Draft a summary of the week on Friday
I should have called the bank on Friday
I had to take the car back on Friday
We went to the party on Saturday
They came every Sunday
It rains every Friday
I sent the notes to Sam on Friday
""".strip().splitlines()


#: Each line of a note: whether the editor offers a reminder for the day in it.
EDITOR_OFFERS = [
    "May 3 dentist at 9am", "May 5: exam", "May the 4th party at 7pm", "Will's birthday party on Saturday", "Do the taxes on Friday",
    "Do laundry tomorrow", "Have the car serviced on 3 May", "Return the books I borrowed on Friday", "Call the man who was here tomorrow",
    "- May 12 MOT", "Will's exam is on 3 May", "Have the boiler checked on Tuesday", "Do the school run on Friday", "March 3: rent is due",
    "Call Sam about the tap that isn't fixed on Friday",
]
EDITOR_SILENT = [
    "May I come on Friday", "Will you come on Saturday", "Do you have the form for Friday", "Have we paid for 3 May",
    "Is the party on 3 May", "Don't call them on Friday", "We had lunch on 3 May", "The dentist isn't on Friday",
    "Delete the reminder for Friday", "Can we do Saturday",
]


def _offered(session, line):
    return [o for o in offers.offers(session, line, now=NOW) if o["kind"] == "reminder"]


@pytest.mark.parametrize("line", EDITOR_OFFERS)
def test_a_dated_note_line_is_offered_in_the_editor(session, line):
    assert _offered(session, line), line


@pytest.mark.parametrize("line", EDITOR_SILENT)
def test_a_note_line_of_no_duty_is_silent_in_the_editor(session, line):
    assert _offered(session, line) == [], line


@pytest.mark.parametrize(
    "said, words",
    [("I must not miss the train on Friday", "Don't miss the train"), ("I can't forget to feed the cat tonight", "Feed the cat")],
)
def test_a_nudge_worded_as_a_refusal_reads_as_the_task(said, words):
    assert reminder_suggest.suggest(said, NOW)["text"] == words


@pytest.mark.parametrize(
    "said, now, first, repeat",
    [
        ("Parkrun every Saturday at 9am starting January", datetime(2027, 1, 10, 9), "2027-01-16", "weekly"),
        ("Gym every Monday starting January", datetime(2027, 1, 10, 9), "2027-01-11", "weekly"),
        ("Water bill is due every quarter starting January", datetime(2028, 1, 31, 9), "2028-04-01", "FREQ=MONTHLY;INTERVAL=3"),
        ("Water the plants every week starting March", datetime(2027, 1, 10, 9), "2027-03-01", "weekly"),
        ("Rent is due at month end every month", datetime(2028, 1, 31, 9), "2028-02-29", "FREQ=MONTHLY;BYMONTHDAY=31"),
    ],
)
def test_a_repeat_begins_at_its_next_turn(monkeypatch, said, now, first, repeat):
    pin_clock(monkeypatch, now)
    found = reminder_suggest.suggest(said, now)
    assert (found["due_at"].date().isoformat(), found["recurring"]) == (first, repeat)


def test_a_boards_sticky_reads_the_repeat_before_the_day(monkeypatch):
    now = datetime(2028, 1, 31, 9)
    pin_clock(monkeypatch, now)
    found = offers.date_chip("Rent is due at month end every month", now=now)["reminder"]
    assert (found["text"], found["recurring"]) == ("Rent is due", "FREQ=MONTHLY;BYMONTHDAY=31")


@pytest.mark.parametrize("said", DUTY)
def test_a_duty_is_offered(said):
    assert reminder_suggest.suggest(said, NOW) is not None, said


@pytest.mark.parametrize("said", NONE)
def test_what_is_no_duty_is_not_offered(said):
    assert reminder_suggest.suggest(said, NOW) is None, said


@pytest.mark.parametrize(
    "said, words, repeat",
    [
        ("Plant garlic by the end of each month", "Plant garlic", "FREQ=MONTHLY;BYMONTHDAY=31"),
        ("Pay rent by the end of the month every month", "Pay rent", "FREQ=MONTHLY;BYMONTHDAY=31"),
        ("Rent is due at month end every month", "Rent is due", "FREQ=MONTHLY;BYMONTHDAY=31"),
        ("Water the plants every week starting January", "Water the plants", "weekly"),
        ("Gym every Tuesday starting in January", "Gym", "weekly"),
    ],
)
def test_the_words_and_the_repeat_are_read_whole(said, words, repeat):
    found = reminder_suggest.suggest(said, NOW)
    assert found and (found["text"], found.get("recurring")) == (words, repeat)


def test_starting_a_month_starts_then():
    assert reminder_suggest.suggest("Gym every Tuesday starting January", NOW)["due_at"].date() == datetime(2027, 1, 5).date()


def test_a_month_end_meeting_is_on_no_day_it_says():
    assert reminder_suggest.suggest("Review the budget at the month end meeting", NOW) is None


@pytest.mark.parametrize(
    "start, turns",
    [
        ("2027-01-31", ["2027-02-28", "2027-03-31", "2027-04-30", "2027-05-31"]),
        ("2028-01-31", ["2028-02-29", "2028-03-31"]),
        ("2027-04-30", ["2027-05-31", "2027-06-30"]),
    ],
)
def test_the_months_last_day_stays_the_last_day(start, turns):
    at = datetime.fromisoformat(start + "T09:00")
    for turn in turns:
        at = next_occurrence("FREQ=MONTHLY;BYMONTHDAY=31", at, 31)
        assert at.date().isoformat() == turn


@pytest.mark.parametrize(
    "line",
    ["Bins go out every Tuesday?", "Is the dentist on Friday?", "- The dentist isn't on Friday", "Delete the reminder for the dentist on Friday"],
)
def test_a_note_line_that_is_asked_or_refused_offers_nothing(session, line):
    assert [o for o in offers.offers(session, line, now=NOW) if o["kind"] == "reminder"] == []


@pytest.mark.parametrize(
    "said, words, repeat",
    [
        ("Every second Friday submit the timesheet", "Submit the time sheet", "FREQ=WEEKLY;INTERVAL=2;BYDAY=FR"),
        ("Bins go out every Tuesday and rent is due on the 1st of every month", "Bins go out", "weekly"),
        ("Gym every Monday and swim every Thursday", "Gym", "weekly"),
        ("Mum's birthday is on 14 March", "Mum's birthday", "FREQ=YEARLY"),
        ("It's Sam's birthday on 3 May", "Sam's birthday", "FREQ=YEARLY"),
        ("My passport expires on 14/1", "My passport expires", None),
        ("I need to buy a birthday present for Sam by Friday", "Buy a birthday present for Sam", None),
    ],
)
def test_the_chat_offers_what_a_note_would(said, words, repeat):
    found = reminder_suggest.suggest(said, NOW)
    assert found and (found["text"], found.get("recurring") if found.get("recurring") != "none" else None) == (words, repeat)


def test_a_line_with_two_repeats_offers_each_in_the_editor(session):
    found = _offered(session, "Gym every Monday and swim every Thursday")
    assert [o["value"]["text"] for o in found] == ["Gym", "Swim"]


def test_a_birthday_in_a_note_is_offered_every_year(session):
    (found,) = _offered(session, "Mum's birthday is on 14 March")
    assert (found["value"]["text"], found["value"]["recurring"]) == ("Mum's birthday", "FREQ=YEARLY")
    assert found["label"].endswith(", every year")


def test_a_short_tail_of_days_is_listed_not_counted():
    day = date(2026, 10, 27)
    events = [SimpleNamespace(day=day, line=lambda i=i: f"- item {i}") for i in range(16)]
    assert "more" not in "\n".join(composer_plan._grouped(events, day))


@pytest.mark.parametrize("said", ["call mum on sunday", "book the car in for Tuesday"])
def test_a_reminder_said_in_chat_is_not_answered_with_not_sure(said):
    assert "Make this a reminder" in said_where.to_do(said, NOW, True)[0]["delta"]


def test_a_gone_reminder_has_no_contacts_and_no_404(client):
    answer = client.get("/reminders/9999/brief/contacts")
    assert answer.json() == {"contacts": []}


def test_a_taken_offer_gives_its_place_to_the_next(client):
    """L-general-10805: four repeating lines offered two, and taking one revealed no third."""
    content = "\n".join(f"{job} every Monday" for job in ("Water the plants", "Take the bins out", "Call the bank", "Back up the laptop"))
    first = client.post("/read/offers", json={"content": content}).json()["offers"]
    taken = [f'{o["said"]}:{o["label"]}:{o["line"]}' for o in first if o["kind"] == "reminder"][:1]
    again = client.post("/read/offers", json={"content": content, "taken": taken}).json()["offers"]
    before, after = ([o["line"] for o in found if o["kind"] == "reminder"] for found in (first, again))
    assert (len(before), len(after)) == (2, 2), (first, again)
    assert after[0] == before[1] and after[1] not in before


def test_a_reminder_restored_alone_lets_go_of_its_binned_note(client):
    """L-general-10808: restored from the bin, it stayed on a note that was still there."""
    note = client.post("/entries", json={"content": "Boiler notes"}).json()["id"]
    made = client.post("/reminders", json={"text": "Call the plumber", "due_at": "2027-03-01T09:00:00+00:00", "entry_id": note}).json()["id"]
    client.delete(f"/reminders/{made}")
    client.delete(f"/entries/{note}")
    answer = client.post(f"/reminders/{made}/restore")
    assert answer.json()["entry_id"] is None


def test_a_ticked_repeat_is_in_what_i_have_done(client):
    """L-general-10808: a ticked repeat is open again, and was left out."""
    from datetime import date

    from tessellate.ai import activity
    from tessellate.core import deps

    made = client.post("/reminders", json={"text": "Water the plants", "due_at": "2027-03-01T09:00:00+00:00", "recurring": "weekly"}).json()["id"]
    answer = client.post(f"/reminders/{made}/complete")
    assert answer.status_code == 200
    session = deps.get_db().session()
    events = activity._events(session, date(2020, 1, 1), date(2035, 1, 1), None)
    session.close()
    assert [e[3] for e in events if e[1:3] == ("done", "reminder")] == ["Water the plants"]


#: The third review's findings, both sides. A Wednesday.
REVIEW_NOW = datetime(2026, 12, 23, 10, 0)

REVIEW_SILENT = [
    "sam goes swimming every friday",
    "sam runs every morning",
    "priya works every saturday",
    "the shop opens at 9 every day, according to the website",
    "apparently the library opens at 10 every saturday",
    "the sign says the pool opens at 7 every morning",
    "i might call mum on sunday",
    "we may visit nan on friday",
    "he's going to the dentist tomorrow",
    "she is going to the airport on friday",
    "the gym is closed on sunday",
    "the office will be shut on friday",
    "forgot to call mum on sunday",
    "open tomorrow's note",
    "show friday's notes",
]

REVIEW_OFFERED = [
    "bins go out every tuesday",
    "recycling goes out every tuesday",
    "rent comes out on the 1st of every month",
    "standup every weekday at 9am",
    "call mum on sunday",
    "don't forget to call mum on sunday",
    "i might need to leave early, but i must call mum on sunday",
    "i need to close the gym account on sunday",
    "reply to the email that says to pay by friday",
    "call about tomorrow's meeting",
    "finish friday's homework tonight",
]


@pytest.mark.parametrize("said", REVIEW_SILENT)
def test_the_third_reviews_false_offers_are_gone(session, said):
    assert reminder_suggest.suggest(said, REVIEW_NOW) is None
    assert [o for o in offers.offers(session, said, now=REVIEW_NOW) if o["kind"] == "reminder"] == []


@pytest.mark.parametrize("said", REVIEW_OFFERED)
def test_what_the_third_reviews_fixes_must_keep(said):
    found = reminder_suggest.suggest(said, REVIEW_NOW)
    assert found and not found["text"].startswith("'s") and " 's" not in found["text"]


@pytest.mark.parametrize(
    "said, first, then",
    [
        ("pay rent monthly from 31 january", date(2028, 2, 29), date(2028, 3, 31)),
        ("pay gym every month starting 31 jan", date(2028, 2, 29), date(2028, 3, 31)),
        ("pay rent every month starting 30 january", date(2028, 2, 29), date(2028, 3, 30)),
        ("pay rent quarterly from 30 november", date(2028, 2, 29), date(2028, 5, 30)),
        ("pay rent monthly from 15 january", date(2028, 2, 15), date(2028, 3, 15)),
    ],
)
def test_a_repeat_keeps_the_day_it_starts_on(said, first, then):
    found = reminder_suggest.suggest(said, datetime(2028, 1, 31, 23, 10))
    assert found["due_at"].date() == first
    assert next_occurrence(found["recurring"], found["due_at"], found["due_at"].day).date() == then


def test_a_yearly_leap_day_stays_the_leap_day():
    found = reminder_suggest.suggest("pay the club yearly from 29 february", datetime(2028, 3, 1, 9, 0))
    turns = [found["due_at"]]
    for _ in range(3):
        turns.append(next_occurrence(found["recurring"], turns[-1], turns[-1].day))
    assert [t.date() for t in turns] == [date(2029, 2, 28), date(2030, 2, 28), date(2031, 2, 28), date(2032, 2, 29)]


@pytest.mark.parametrize(
    "said, last",
    [
        ("water plants every day this week", "20261227"),
        ("water plants every day this month", "20261231"),
        ("water plants daily for the rest of the week", "20261227"),
    ],
)
def test_a_repeat_for_a_stretch_ends_with_it(said, last):
    assert reminder_suggest.suggest(said, REVIEW_NOW)["recurring"] == f"FREQ=DAILY;UNTIL={last}"


@pytest.mark.parametrize("said", ["water plants every day", "review this week's notes every friday"])
def test_a_repeat_with_no_stretch_has_no_end(said):
    assert "UNTIL" not in reminder_suggest.suggest(said, REVIEW_NOW)["recurring"]


def test_a_dated_fact_does_not_end_on_is():
    assert reminder_suggest.suggest("my exam is on 24 november at 9am", REVIEW_NOW)["text"] == "My exam"


#: Fourth review: what is another person's, or already done, earns nothing in the chat or a note.
THEIRS_OR_DONE = [
    "Ana has to renew her passport on Friday", "Ana needs to call the bank on Friday", "My sister has to pay the fine on Friday",
    "Tom is going to book the hall on Friday", "Called the bank on Monday", "Already booked the hotel for 12 April",
    "Paid the rent on Monday", "I've already sent the form, due Friday",
]


@pytest.mark.parametrize("said", THEIRS_OR_DONE)
def test_another_persons_or_done_is_not_offered(session, said):
    assert reminder_suggest.suggest(said, NOW) is None
    assert _offered(session, said) == []


@pytest.mark.parametrize("said", ["The car needs to go in for its MOT on Friday", "Still need to call mum on Sunday"])
def test_a_thing_that_needs_doing_is_still_offered(session, said):
    assert _offered(session, said)


def test_the_note_and_the_chat_read_one_time(session):
    said = "Don't forget to ring Sam on Tuesday at half past three"
    (found,) = _offered(session, said)
    assert found["value"]["due_at"].startswith("2026-10-27T15:30") and "15:30" in found["label"]
    assert found["value"]["text"] == "Ring Sam"
    assert reminder_suggest.suggest(said, NOW)["due_at"] == datetime(2026, 10, 27, 15, 30)


def test_remember_to_every_other_week_is_offered_in_a_note(session):
    (found,) = _offered(session, "Remember to water the plants every other Tuesday")
    assert (found["value"]["text"], found["value"]["recurring"]) == ("Water the plants", "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU")


BIRTHDAYS = ["Mum's birthday is on 3 March", "Dad's birthday is on 29 February", "Our anniversary is on 12 June"]


@pytest.mark.parametrize("said", DUTY + BIRTHDAYS)
def test_every_offer_is_one_the_route_takes(client, session, monkeypatch, said):
    #: 29 February is read in a year that has one.
    now = datetime(2028, 1, 10, 9, 0) if "29 February" in said else NOW
    pin_clock(monkeypatch, now)
    offered = [o["value"] for o in offers.offers(session, said, now=now) if o["kind"] == "reminder"]
    chip = client.post("/reminders/suggest", json={"text": said}).json()["suggestion"]
    assert chip or offered
    for value in [*offered, *([chip] if chip else [])]:
        due = datetime.fromisoformat(value["due_at"])
        due = due if due.tzinfo else due.replace(tzinfo=timezone.utc)
        rule = value.get("recurring") or "none"
        body = {"text": value["text"], "due_at": due.isoformat(), "recurring": rule}
        made = client.post("/reminders", json=body)
        assert made.status_code in (200, 201), (said, body, made.text)
        if rule != "none":
            ticked = client.post(f"/reminders/{made.json()['id']}/complete").json()
            turn = datetime.fromisoformat(ticked["due_at"].replace("Z", "+00:00"))
            assert turn.replace(tzinfo=None) == next_occurrence(rule, due, due.day).replace(tzinfo=None), (said, rule)


def test_a_birthday_on_the_29th_of_february_comes_back_to_it():
    turns = [reminder_suggest.suggest(BIRTHDAYS[1], datetime(2028, 1, 10, 9, 0))["due_at"]]
    for _ in range(4):
        turns.append(next_occurrence("FREQ=YEARLY", turns[-1], 29))
    assert [t.date() for t in turns] == [date(2028, 2, 29), date(2029, 2, 28), date(2030, 2, 28), date(2031, 2, 28), date(2032, 2, 29)]


def test_a_note_binned_before_the_upgrade_lets_its_reminder_rest(client, session):
    from sqlalchemy import update

    from tessellate.core.database import Entry
    from tessellate.entry import reminder_events

    note = client.post("/entries", json={"content": "Boiler"}).json()["id"]
    client.post("/reminders", json={"text": "Zither", "due_at": "2030-01-01T09:00:00+00:00", "entry_id": note})
    #: As an older version left it: the note marked binned, its reminder untouched.
    session.execute(update(Entry).where(Entry.id == note).values(is_deleted=True, deleted_at=datetime(2026, 1, 1)))
    session.commit()
    listed = client.get("/reminders").text
    assert "Zither" in listed
    assert (reminder_events.rest_binned(session), reminder_events.rest_binned(session)) == (1, 0)
    listed = client.get("/reminders").text
    assert "Zither" not in listed
    restored = client.post(f"/entries/{note}/restore")
    assert restored.status_code == 200
    listed = client.get("/reminders").text
    assert "Zither" in listed
