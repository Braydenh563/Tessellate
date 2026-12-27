"""What earns a reminder chip (L-general-10810, L-general-10812): a duty of the owner, still ahead. A thing to do or a
thing due, theirs. Negation, asks of the app, feelings and habits about a day, other people's habits, quotes and
questions earn none. The same words are read by the chat's chip and, for a note's line, by the editor's."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import offers, reminder_suggest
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
""".strip().splitlines()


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
