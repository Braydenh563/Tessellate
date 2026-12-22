"""Dates, plans and reminders asked with no model (audit 1222: b1, c1, a1, b2, a2). Fixed clock: Tuesday 22 December 2026, 10:00."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.ai import composer_happened, insights, supersede, recognise_questions
from tessellate.core.database import Document, Reminder
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_chips_1110 import _then, _turn

NOW = dt.datetime(2026, 12, 22, 10, 0, 0)
D = dt.datetime


@pytest.fixture
def book(client, session, monkeypatch):
    """`book(notes, reminders)` seeds, and gives back an asker of one question or a chat of several."""
    pin_clock(monkeypatch, NOW)

    def build(notes=(), reminders=()):
        for note in notes:
            text, when = note if isinstance(note, tuple) else (note, D(2026, 12, 15, 9))
            entry = manager.create_entry(session, text, "Personal")
            entry.created_at = entry.updated_at = when
        for text, due in reminders:
            session.add(Reminder(text=text, due_at=due, created_at=D(2026, 12, 10, 9)))
        session.commit()

        def go(*questions: str) -> str:
            history: list = []
            for question in questions:
                got = _turn(client, question, history)
                history = _then(history, question, got)
            return got["text"]

        return go

    return build


TOMORROW = (("Call the bank", D(2026, 12, 23, 9)), ("Stand-up", D(2026, 12, 23, 10)), ("Gym", D(2026, 12, 23, 18)))


@pytest.mark.parametrize("ask", ["What's on tomorrow morning?", "what's on Wednesday morning?", "what do I have on tomorrow morning", "what's due tomorrow morning"])
def test_a_morning_lists_that_morning(book, ask):
    said = book(reminders=TOMORROW)(ask)
    assert "Call the bank" in said and "Stand-up" in said and "Gym" not in said and "Nothing" not in said
    assert "morning" in said


@pytest.mark.parametrize(("ask", "part"), [("what's on tomorrow evening?", "evening"), ("what's on tomorrow night?", "night")])
def test_an_evening_lists_that_evening(book, ask, part):
    said = book(reminders=TOMORROW)(ask)
    assert "Gym" in said and "Stand-up" not in said and part in said


def test_an_empty_part_names_what_the_day_does_hold(book):
    said = book(reminders=TOMORROW)("what's on tomorrow afternoon?")
    assert "Nothing is planned for tomorrow afternoon" in said
    assert "Call the bank" in said and "9am" in said


def test_a_day_line_with_no_time_is_never_lost(book):
    said = book(notes=["# Skip\n\nThe skip arrives on 23 December."])("what's on tomorrow morning?")
    assert "skip arrives" in said and "no time" in said.lower()


def test_a_part_of_an_empty_day_is_said_as_that(book):
    assert "Nothing is planned for tomorrow morning" in book(notes=["# Garden\n\nPrune the roses."])("what's on tomorrow morning?")


def test_a_day_is_listed_by_the_clock_not_the_alphabet(book):
    said = book(reminders=TOMORROW)("what's on tomorrow?")
    assert said.index("Call the bank") < said.index("Stand-up") < said.index("Gym")


def test_am_i_free_reads_a_reminders_own_time(book):
    go = book(reminders=TOMORROW[2:])
    assert go("am I free tomorrow morning").startswith("Yes, nothing is dated tomorrow morning")
    assert go("am I free tomorrow evening").startswith("No.")


BESIDE = ["Boiler: serviced by Pimlico. Pressure should sit at 1.5 bar.", "Houseplants: the fern likes the east window and less water in winter.", "# Porto trip\n\nHire a car in Porto for the Douro day."]
CHORES = (("Boiler service: mention the pressure", D(2027, 1, 12, 9)), ("Water the houseplants", D(2026, 12, 23, 9)), ("Renew car insurance", D(2027, 1, 20, 9)))


@pytest.mark.parametrize(("ask", "want"), [("what pressure should the boiler be at?", "1.5 bar"), ("what do the houseplants need?", "east window"), ("do I need a car?", "Porto")])
def test_a_fact_is_answered_by_the_note_not_the_reminder(book, ask, want):
    said = book(BESIDE, CHORES)(ask)
    assert want in said and "insurance" not in said and "mention the pressure" not in said


def test_a_reminder_still_answers_when(book):
    assert "12 January" in book(BESIDE, CHORES)("when is the boiler service")


TRIP = (("Fly to Lisbon", D(2027, 1, 9, 7, 30)), ("Book the Alfa Pendular", D(2026, 12, 28, 10)), ("Call the plumber", D(2026, 12, 23, 11)))


@pytest.mark.parametrize(("ask", "want"), [
    ("when do I fly to Lisbon?", "9 January"), ("when should I book the Alfa Pendular?", "28 December"),
    ("when should I call the plumber?", "11am"), ("what time do I call the plumber?", "11am"),
])
def test_when_gives_the_reminders_day_and_time(book, ask, want):
    said = book(["# Lisbon\n\nPlan for Lisbon: trams and pastries."], TRIP)(ask)
    assert want in said and "you wrote" not in said.lower() and "reminder" in said.lower()


EMAIL = ("Send the launch email to the team for review", D(2026, 12, 22, 15))


def test_a_countdown_is_to_the_event_not_a_chore_that_names_it(book):
    said = book(["# Launch plan\n\nHarbor launch checklist."], [EMAIL, ("Harbor launch", D(2026, 12, 30, 9))])("how many days to the launch?")
    assert "30 December" in said and "email" not in said


def test_a_countdown_with_only_the_chore_says_no_day(book):
    said = book(["# Garden\n\nPrune."], [EMAIL])("how many days to the launch?")
    assert "no day for" in said and "launch email" in said


def test_two_events_of_one_name_are_both_named(book):
    said = book(reminders=[("Harbor launch", D(2026, 12, 30, 9)), ("Website launch", D(2027, 1, 15, 9))])("how many days to the launch?")
    assert "30 December" in said and "Website launch" in said


MONDAY = D(2026, 12, 21, 9)
REPORTS = [("Priya sends the sales report by Friday.", MONDAY), ("Harbor status report by Friday.", MONDAY), ("Reports: weekly template lives in the drive.", MONDAY)]


@pytest.mark.parametrize("ask", ["what reports are due Friday", "what is due Friday"])
def test_what_is_due_on_a_weekday_is_the_weekday_after_the_note(book, ask):
    said = book(REPORTS)(ask)
    assert "sales report" in said and "status report" in said and "25 December to 25 December" not in said


PASSPORT = "# Passport\n\nPassport expires on 14 March 2027."


@pytest.mark.parametrize(("ask", "day"), [
    ("remind me a month before", "14 February 2027"), ("remind me a month beforehand", "14 February 2027"), ("remind me two weeks before that", "28 February 2027"),
    ("remind me the day before", "13 March 2027"), ("remind me about it a week before", "7 March 2027"), ("remind me about the passport a month before", "14 February 2027"),
])
def test_remind_me_before_counts_from_the_day_just_said(book, ask, day):
    said = book([PASSPORT])("when does my passport expire", ask)
    assert day in said and "passport" in said.lower() and "the the" not in said


@pytest.mark.parametrize("ask", ["remind me about the chemistry exam a month before", "remind me a month before the chemistry exam"])
def test_remind_me_a_month_before_a_dated_thing(book, ask):
    assert "20 March" in book(["# Uni\n\nChemistry exam on 20 April 2027."])(ask)


def test_a_month_before_the_31st_is_a_day_that_exists():
    assert recognise_questions.day_apart("a month before", D(2027, 3, 31, 9)) == D(2027, 2, 28, 9)


@pytest.mark.parametrize("document", [False, True])
def test_what_did_i_write_counts_every_note_not_the_list(book, session, document):
    if document:
        session.add(Document(title="Launch brief", content="The brief.", created_at=D(2026, 12, 22, 9), updated_at=D(2026, 12, 22, 9)))
        session.commit()
    said = book([(f"Thing number {n} about the shed and its shelf {n}.", D(2026, 12, 22, 8)) for n in range(55)])("what did I write today")
    assert "55 notes" in said and "40" not in said
    assert ("one document" in said) == document
    assert f"And {48 if document else 47} more." in said


@pytest.mark.parametrize("ask", [
    "what happens on 14 March 2027", "what happens on 14 March", "what will happen on 14 March 2027", "what's happening on 2027-03-14", "what is on 14/03/2027",
    "what happens in March 2027",
])
def test_a_day_with_a_year_is_read_from_the_notes(book, ask):
    said = book([PASSPORT, "# Garden\n\nPrune the roses."], [("Dentist", D(2027, 3, 14, 9))])(ask)
    assert "Passport expires" in said and "Dentist" in said and "general knowledge" not in said


@pytest.mark.parametrize("ask", ["what happens on 15 March 2027", "what happens on Friday"])
def test_a_day_with_nothing_on_it_is_not_general_knowledge(book, ask):
    assert "Nothing is planned" in book([PASSPORT])(ask)


@pytest.mark.parametrize("ask", ["what happens in the garden on 14 March 2027", "when is 14 March 2027"])
def test_a_subject_on_a_coming_day_is_not_general_knowledge(book, ask):
    assert "general knowledge" not in book([PASSPORT])(ask)


@pytest.mark.parametrize(("line", "plan"), [
    ("Every paragraph has to earn its place.", ""), ("The blade should sit at 15 degrees.", ""), ("In autumn, the hedge needs to rest until spring.", ""),
    ("I really should renew the car insurance.", "renew the car insurance"), ("Still need to renew the car insurance.", "renew the car insurance"),
    ("Booked the flights, and I want to visit Kyoto.", "visit Kyoto"), ("- want to visit Kyoto", "visit Kyoto"),
])
def test_only_the_writers_own_plan_is_a_plan(line, plan):
    found = insights.drift([{"id": 1, "content": line, "created_at": "2026-10-15"}], NOW.date())
    assert [f"your plan to {plan}" in i.text for i in found] == ([True] if plan else [])


@pytest.mark.parametrize(("line", "tells"), [
    ("Rent 1,450 due on the 1st.", False), ("Electricity bill 86.20 in November.", False), ("Anarres vs Urras.", False), ("Rated 5 of 5 by Marcus.", False),
    ("Talk to Marcus about the prototype.", False), ("Meeting notes with Dana Petrova.", False),
    ("Rent goes up to $1,950 in January.", True), ("Slept 5 hours.", True), ("Marcus wants the prototype by May.", True), ("The launch moves to 15 January.", True), ("Flights cost $900 return.", True),
])
def test_what_happened_is_a_subject_and_its_verb(line, tells):
    notes = [{"created_at": "2026-12-21T09:00", "content": line}, {"created_at": "2026-12-20T09:00", "content": "Dana asked for a plan."}]
    said = composer_happened.happened(notes, [], "this week")
    assert (said.startswith("This week: ") and "; Dana asked for a plan." in said) if tells else said == ""


@pytest.mark.parametrize("ask", ["how often should I feed the starter", "how often do I need to feed the starter", "how often must the starter be fed", "how often does the starter need feeding"])
def test_how_often_should_i_is_the_stated_rate(book, ask):
    go = book(["Feed the starter every 12 hours when it lives on the counter.", ("Starter feed: smelled sour, fed twice.", D(2026, 12, 15, 9))])
    said = go(ask)
    assert said.startswith("Every 12 hours: Feed the starter every 12 hours"), said
    assert "titled or tagged" not in said and "None of these" not in said


def test_how_often_offers_another_things_rate_as_that(book):
    go = book(["Fiddle leaf fig: water every ten days, less in winter.", "# Garden plan\nTomatoes by the fence, beans on the north side."])
    said = go("how often should I water the garden")
    assert said.startswith("None of your notes say how often to water the garden. The nearest: Fiddle leaf fig"), said
    assert go("how often should I water the fiddle leaf").startswith("Every ten days: ")


def test_a_bin_day_is_every_week_and_a_results_day_is_once(book):
    go = book([("# House admin\nBin day is Thursday. Recycling every other week.", D(2026, 12, 3, 9)), ("Results day is Thursday.", D(2026, 12, 2, 9))])
    assert go("when is bin day").startswith("Bin day is Thursday, ")
    assert go("when is results day").startswith("Results day was Thursday 3 December")
    assert "Bin day is Thursday" in go("what's on Thursday")


def test_a_notes_own_day_is_not_the_events(book):
    go = book([("Launch party plans are coming along with Dana", D(2026, 11, 14, 9))])
    said = go("is the launch on friday")
    assert "2027" not in said and not said.startswith("No, not"), said


@pytest.mark.parametrize(("ask", "said"), [("is 14 March 2027 a Sunday", "Yes. That is Sunday 14 March 2027."), ("is 14 March 2027 a Monday", "No. That is Sunday 14 March 2027."), ("when is 14 March 2027", "That is Sunday 14 March 2027.")])
def test_a_dates_weekday_is_the_calendars(book, ask, said):
    assert book(["The launch budget is 900."])(ask) == said


@pytest.mark.parametrize("ask", ["what's due for the car", "which car reminders are due on Friday"])
def test_what_is_due_for_a_thing_is_its_reminders(book, ask):
    said = book(["Milk is in the fridge."], [("Renew car insurance", D(2026, 12, 25, 9)), ("Send the sales report", D(2026, 12, 25, 9))])(ask)
    assert "Renew car insurance" in said and "sales report" not in said, said


@pytest.mark.parametrize(("ranked", "said"), [
    ([("Travel", 7), ("Work", 6), ("Home", 6)], ["Travel"]), ([("Travel", 6), ("Work", 6), ("Home", 6)], []),
    ([("Travel", 7), ("Work", 6), ("Home", 5)], ["Travel", "Work"]), ([("Travel", 6), ("Work", 6)], ["Travel", "Work"]), ([("Travel", 6)], ["Travel"]),
])
def test_most_went_under_names_no_tie_as_a_place(ranked, said):
    assert [name for name, _n in composer_happened.most_filed(ranked)] == said


@pytest.mark.parametrize("older", [{"content": "# Harbor: the last four weeks\nBeta, then launch."}, {"content": "Harbor: the last four weeks", "kind": "board"}])
def test_a_title_is_no_fact_a_later_note_replaced(older):
    notes = [{**older, "id": 1, "created_at": "2026-12-01"}, {"id": 2, "content": "Harbor: a redesign of the booking flow", "created_at": "2026-12-20"}]
    assert supersede.current("what is Harbor", notes)[1] == []
    assert supersede.current("what is Harbor", [{**notes[0], "content": "Harbor: a new logo", "kind": ""}, notes[1]])[1]
