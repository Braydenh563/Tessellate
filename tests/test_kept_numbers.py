"""Numbers you keep (`ai/kept_numbers.py`): a number a person writes down again and again is read out of ordinary notes
as one series, with no model. Precision first: a wrong series is worse than a missing one, so most cases here are
lines that must *not* be read."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import kept_numbers as kn
from tests._clock import cpu_time

NOW = datetime(2026, 12, 21, 20, 0)


def notes(*lines: str, every: int = 2) -> list[dict]:
    """One note a line, oldest first, `every` days apart, the last one today."""
    first = NOW - timedelta(days=every * (len(lines) - 1))
    return [{"id": i + 1, "content": text, "created_at": first + timedelta(days=every * i)} for i, text in enumerate(lines)]


def one(*lines: str) -> kn.Series:
    found = kn.read(notes(*lines))
    assert len(found) == 1, [s.label for s in found]
    return found[0]


def said(series: kn.Series) -> list[str]:
    return [r.said for r in series.readings]


# --- what is a series ------------------------------------------------------------------


def test_blood_pressure_is_one_series_however_it_is_written():
    s = one("Dad BP 148/92 before tablets", "Dad's BP 142/88", "Dad BP: 139/86, he says the new tablet makes him cough", "Dad's blood pressure was 136/84 this morning.")
    assert s.label == "Dad BP" and said(s) == ["148/92", "142/88", "139/86", "136/84"]
    assert [r.values for r in s.readings][0] == (148.0, 92.0)
    assert [r.note_id for r in s.readings] == [1, 2, 3, 4]


def test_two_people_are_two_series():
    found = kn.read(notes("Dad BP 148/92", "BP 120/80", "Dad BP 142/88", "BP 118/78", "Dad BP 139/86", "BP 121/79"))
    assert sorted(s.label for s in found) == ["BP", "Dad BP"]
    assert all(len(s.readings) == 3 for s in found)


def test_a_bare_number_after_its_name():
    s = one("Bled all the radiators. Ben's room was full of air. Boiler pressure back to 1.2 after topping up.",
            "Boiler pressure 0.9 again, topped up. Is there a leak?", "Boiler pressure 0.8. Dave says likely the valve, £95.",
            "Boiler pressure 0.7 this morning. Top up done, holding at 1.1.")
    assert s.label == "Boiler pressure" and [r.values[0] for r in s.readings] == [1.2, 0.9, 0.8, 0.7]


def test_a_run_is_named_by_its_distance_and_not_its_place():
    s = one("Ran 5k at Roundhay, 33:10. Knee fine.", "Ran 5k 32:40, cold, wet", "Ran 5k 31:55! Roundhay again.", "5k run in 31:20", "Ran 5km in the new shoes, 32:05")
    assert s.label == "5k" and [r.values[0] for r in s.readings] == [1990, 1960, 1915, 1880, 1925]
    assert s.say(s.readings[0].values) == "33:10"


def test_a_ten_k_is_not_a_five_k():
    found = kn.read(notes("Ran 5k 32:40", "Ran 10k 66:10", "Ran 5k 31:55", "Ran 10k 65:02", "Ran 5k 31:20", "Ran 10k 64:40"))
    assert sorted(s.label for s in found) == ["10k", "5k"]


def test_hours_slept_in_every_spelling():
    s = one("Slept 7 hours. No phone helps.", "Slept 5 hours, wine.", "Slept 7.5 hours", "Slept 6h 30m", "Slept badly, 4 hours")
    assert s.label == "Sleep" and [r.values[0] / 3600 for r in s.readings] == [7, 5, 7.5, 6.5, 4]


def test_a_weight_in_two_units_is_one_series_said_in_the_usual_one():
    s = one("Weight 82.4kg", "Weighed 82.1 kg this morning", "Weight 180 lb", "Weight 81.2")
    assert s.label == "Weight" and s.unit == "kg"
    assert round(s.readings[2].values[0], 1) == 81.6 and s.readings[3].values[0] == 81.2


@pytest.mark.parametrize("lines,label", [
    (("Pain 4/10", "Pain 6/10 after the walk", "Pain 3/10"), "Pain"),
    (("Battery 82%", "Battery 79%", "Battery 71%"), "Battery"),
    (("Walked 8,412 steps", "Walked 6,020 steps", "Walked 10,300 steps"), "Walked"),
    (("8,412 steps", "6,020 steps today", "10,300 steps"), "Steps"),
    (("Petrol £62.40", "Petrol £58", "Petrol £61.10"), "Petrol"),
    (("Resting heart rate 58 bpm", "Resting heart rate 61", "Resting heart rate 57 bpm"), "Resting heart rate"),
    (("- Weight: 82.4kg\n- BP: fine", "- Weight: 82.0kg", "- Weight: 81.7kg"), "Weight"),
    (("Gas meter reading 4512", "Gas meter reading 4630", "Gas meter 4718"), "Gas meter"),
    (("Did 25 press ups", "Did 30 press ups", "28 press ups before breakfast"), "Press ups"),
    (("HbA1c 48", "HbA1c 46", "HbA1c: 44"), "HbA1c"),
    (("Screen time 3h 12m", "Screen time 2h 40m", "Screen time 4 hours"), "Screen time"),
    (("Temp 38.2C at 9pm", "Temp 38.6C", "Temp 37.9C"), "Temp"),
    (("On Monday BP 130/80", "BP on Tuesday 128/79", "Yesterday's BP 131/82"), "BP"),
])
def test_other_numbers_people_keep(lines, label):
    assert one(*lines).label == label


# --- what is not -------------------------------------------------------------------------


@pytest.mark.parametrize("line", [
    "Dentist 10:40", "Bus at 8:15", "Chapter {n}", "Year {n} parents evening went ok", "Week {n} of the plan", "Room {n}",
    "Meeting {n} January", "Call Aisha 0113 496 082{n}", "Bin day moved to {n} December", "Flat {n}, Mill Lane", "Boiler should sit at 1.{n}",
    "Aim for {n} glasses of water", "Is the boiler pressure 1.{n}?", "Next clinic 1{n} January 10:40", "- [ ] buy {n} eggs", "| Weight | 8{n} |",
    "> Weight 8{n}kg", "Lesson {n}: fractions", "Version 1.{n} is out", "In 201{n} we moved", "Order 4215{n}", "Shoes size {n}",
    "Rang the surgery about the results of the {n} tests", "Dinner 7:3{n}", "Password plot{n}", "{n} things to do today", "Long day at work, {n} calls to make", "Woke at {n}", "Paid £{n}0", "Dentist in {n} days", "Bake {n}0 minutes", "Decision {n}", "You have {n} notes",
])
def test_a_repeated_line_that_is_not_a_reading(line):
    found = kn.read(notes(*(line.replace("{n}", str(n)) for n in (2, 3, 5, 7))))
    assert not found, [(s.label, said(s)) for s in found]


def _read_as(line: str) -> list[tuple[str, str]]:
    return [(" ".join(f.tokens), f.said) for f in kn.readings_in(line, NOW.date())]


@pytest.mark.parametrize("line", [
    # A goal, a plan or a try, wherever its word stands.
    "5k target 25:00", "5k goal: 25:00", "5k plan: 24:00", "5k 25:00 is the goal", "Tried for 5k 25:00 but managed 27:10", "Hoping to run 5k in 25:00",
    "Goal for the 5k, 25:00", "5k, goal 25:00", "Weight 75kg would be nice", "Weight 75kg by June", "Weight 75kg by Christmas", "Weight 75kg if I stop the wine",
    # A change, not a value.
    "Weight up 2kg", "Weight down by about 1.5kg", "Weight gain 2kg", "Lost 2kg weight", "Weight 2kg down", "Weight 2kg down on last week", "Boiler pressure up 0.2",
    "5k 30 seconds faster", "Weight up from 81kg to 82kg", "Boiler pressure from 0.8 to 1.2", "Slept 2 hours less than usual",
    # A denial.
    "Boiler pressure not 0.8", "Boiler pressure wasn't 1.2 today", "Boiler pressure isn\u2019t 1.2", "Weight never 82kg", "Boiler pressure not quite 0.8",
    # Another time's number, with no day to give it.
    "BP last year was 150/95", "Last year, BP was 150/95", "BP 150/95 last year", "Weight in March 84kg", "Weight 80kg next month",
    # Someone else's words.
    '"Ran 5k 24:10," said Tom', "Tom: \u201cRan 5k in 24:10\u201d",
    # A figure in a list of days, not a value.
    "Rent day 3",
])
def test_words_that_make_a_figure_no_reading(line):
    assert _read_as(line) == []


@pytest.mark.parametrize(("line", "said"), [
    # The same words where they change nothing.
    ("Weight up to 82kg", "82kg"), ("Boiler pressure back up to 1.2", "1.2"), ("Boiler pressure 0.8 down from 1.2", "0.8"), ("Boiler pressure 0.8, down again", "0.8"),
    ("Boiler pressure not great, 0.8", "0.8"), ("Slept 8 hours, not enough", "8 hours"), ("Dad BP 130/80 before breakfast", "130/80"),
    ("Ran 5k in 31:20 with Tom", "31:20"), ("Slept 7 hours last night", "7 hours"), ("Weight 82kg this week", "82kg"), ("Weight 82kg as planned", "82kg"),
    ("Boiler pressure 0.8 needs topping up", "0.8"),
    # A figure read whole or not at all.
    ("Weight 82,4kg", "82,4kg"), ("Weight 82,4", "82,4"), ("Weight 12st 4lb", "12st 4lb"), ("Weight 12 stone 4", "12 stone 4"), ("Height 5ft 11in", "5ft 11in"), ("Slept 7 hours and 20 minutes", "7 hours and 20 minutes"),
    ("Bank balance -£40", "-£40"), ("Bank balance £1,240", "£1,240"), ("Steps 8,412", "8,412"),
    # What follows a figure and says nothing of it.
    ("Boiler pressure 0.8 \U0001f62c", "0.8"), ("Boiler pressure 0.8 #house", "0.8"), ('Boiler pressure 0.8 "again"', "0.8"), ("Boiler pressure 0.8 \U0001f62c again #house #boiler", "0.8"),
    ("Weight 82 \U0001f389", "82"),
])
def test_a_reading_is_still_read(line, said):
    assert [s for _, s in _read_as(line)] == [said]


def test_words_said_of_a_figure_are_not_its_name():
    assert _read_as("Boiler pressure not great, 0.8") == [("boiler pressure", "0.8")]
    assert _read_as("Ran 5k as planned, 31:20")[-1] == ("5k", "31:20")


def test_a_counted_thing_is_said_with_a_space():
    s = one("3 coffees", "2 coffees", "4 coffees")
    assert s.shown(s.readings[0]) == "3 coffees"


def test_a_figure_in_two_parts_is_one_value():
    s = one("Weight 12st 4lb", "Weight 12st 1lb", "Weight 11st 13lb")
    assert [round(r.values[0], 1) for r in s.readings] == [78.0, 76.7, 75.7]
    assert s.say(s.readings[0].values) == "12st 4lb"
    assert kn.line_for(s, "11st 12lb") == "Weight 11st 12lb"
    assert one("Bank balance £40", "Bank balance -£12", "Bank balance £5").say((-12.5,)) == "-£12.50"
    assert [r.values[0] for r in one("Weight 82,4kg", "Weight 82kg", "Weight 81,9kg").readings] == [82.4, 82.0, 81.9]


@pytest.mark.parametrize(("line", "back"), [
    #: Written on Monday 21 December 2026.
    ("BP 130/80, yesterday", 1), ("Yesterday - BP 130/80", 1), ("BP 130/80 (yesterday)", 1), ("Weight on 3 December 82kg", 18), ("3 Dec: weight 82kg", 18),
    ("Weight 82kg two days ago", 2), ("Blood sugar 5.6 after lunch yesterday", 1), ("Weight 82kg", 0), ("Weight 82kg today", 0), ("Slept 7 hours last night", 0),
    # A day it is only set beside.
    ("Weight 82kg, down on last Monday", 0), ("Weight 82kg, same as Monday", 0), ("Weight 82.4kg since Monday", 0), ("Rent £950 until June", 0),
])
def test_the_day_a_clause_names(line, back):
    assert [f.back for f in kn.readings_in(line, NOW.date())] == [back]


def test_a_reading_belongs_to_the_day_it_names():
    s = one("BP 130/80", "BP yesterday 128/79", "Monday's BP was 126/78")
    #: Written on 17, 19 and 21 December 2026 (a Monday).
    assert [(r.said, r.at.day) for r in s.readings] == [("130/80", 17), ("128/79", 18), ("126/78", 21)]
    week = kn.read(notes("- Weight Friday 82.4kg\n- Weight Saturday 82.1kg\n- Weight Sunday 81.9kg", "Weight 82.6kg", "Weight 81.8kg", every=7))
    assert [r.said for r in week[0].readings] == ["82.4kg", "82.1kg", "81.9kg", "82.6kg", "81.8kg"]


def test_code_and_front_matter_are_not_read():
    assert not kn.read(notes(*(f"```\nweight 8{n}\n```" for n in (1, 2, 3))))
    assert not kn.read(notes(*(f"---\nweight: 8{n}\n---\nHello" for n in (1, 2, 3))))


def test_three_notes_on_two_days_with_two_values_or_nothing():
    assert not kn.read(notes("Weight 82kg", "Weight 81kg"))
    assert not kn.read(notes("Weight 82kg", "Weight 81kg", "Weight 80kg", every=0))
    assert not kn.read(notes("Weight 82kg", "Weight 82kg", "Weight 82kg"))
    assert not kn.read(notes("Weight 82kg\nWeight 81kg\nWeight 80kg", "Hello 5"))


def test_nells_month_gives_her_four_numbers_and_nothing_else():
    month = ["Boiler man came (Dave, 07700 900431). Replaced the vessel, £140 cash. Said the pressure should sit at 1.2.", "Dad BP 148/92 before tablets",
             "Ran 5k at Roundhay, 33:10. Knee fine.", "Dad BP 142/88", "Slept 7 hours. No phone in the bedroom helps.", "Ran 5k 32:40, cold, wet",
             "Car: MOT passed, 3mm left. £54.85", "Dad BP 139/86, new tablet", "Boiler pressure back to 1.2 after topping up.", "Slept 5 hours, wine.",
             "Kitchen budget: 6,900 Martin + 850 oven", "Dad's bloods back: potassium 4.9. Next clinic 12 January 10:40, Leeds General", "Ran 5k 31:20.",
             "Boiler pressure 0.9 again, topped up.", "Mince pies: 200C 18 minutes, makes 24.", "Slept 8 hours!", "Boiler pressure 0.7 this morning."]
    assert sorted(s.label for s in kn.read(notes(*month, every=1))) == ["5k", "Boiler pressure", "Dad BP", "Sleep"]


# --- what is said about one ----------------------------------------------------------------


def test_the_facts_of_a_series():
    s = one("Boiler pressure 1.2", "Boiler pressure 0.9", "Boiler pressure 0.8", "Boiler pressure 0.7")
    facts = kn.facts(s)
    assert (facts["count"], facts["low"].said, facts["high"].said, facts["latest"].said) == (4, "0.7", "1.2", "0.7")
    assert kn.record(s) == "lowest"
    assert kn.record(one("Boiler pressure 1.2", "Boiler pressure 0.7", "Boiler pressure 0.8", "Boiler pressure 0.7")) == ""  # equalled, not beaten
    assert kn.record(one("Ran 5k 32:40", "Ran 5k 32:10", "Ran 5k 31:55", "Ran 5k 31:20")) == "fastest"
    assert kn.record(one("Slept 7 hours", "Slept 6 hours", "Slept 7.5 hours", "Slept 8 hours")) == "longest"
    assert kn.record(one("Weight 82kg", "Weight 81kg", "Weight 80kg")) == ""  # three readings are too few to call a record


def test_the_line_a_new_reading_is_written_as_reads_back_into_the_series():
    cases = [("Dad BP 148/92", "Dad BP 142/88", "Dad BP 139/86", "131/80", "Dad BP 131/80"),
             ("Ran 5k 32:40", "Ran 5k 32:10", "Ran 5k 31:55", "31:20", "Ran 5k 31:20"),
             ("Slept 7 hours", "Slept 6 hours", "Slept 8 hours", "7.5", "Slept 7.5 hours"),
             ("Boiler pressure 1.2", "Boiler pressure 0.9", "Boiler pressure 0.8", "1.1", "Boiler pressure 1.1"),
             ("Petrol £62.40", "Petrol £58", "Petrol £61", "60", "Petrol £60")]
    for *lines, typed, want in cases:
        s = one(*lines)
        assert kn.line_for(s, typed) == want
        assert len(one(*lines, want).readings) == 4
    assert kn.line_for(one("Dad BP 148/92", "Dad BP 142/88", "Dad BP 139/86"), "fine") is None
    assert kn.line_for(one("Dad BP 148/92", "Dad BP 142/88", "Dad BP 139/86"), "131") is None


def test_the_readings_as_a_list_to_copy():
    text = kn.as_list(one("Dad BP 148/92", "Dad BP 142/88", "Dad BP 139/86"), NOW.date())
    assert text.splitlines() == ["Dad BP", "17 December: 148/92", "19 December: 142/88", "21 December: 139/86"]


def test_three_thousand_notes_are_read_in_a_moment():
    many = [{"id": i, "content": f"A long day at work, {i % 50} things to do and the shop at 5. " * 4 + f"\nWeight {80 + i % 5}.{i % 9}kg", "created_at": NOW - timedelta(hours=i)} for i in range(3000)]
    kn.read(many)
    with cpu_time() as cpu:
        assert len(kn.read(many)) == 1
    assert cpu.took < 0.5, cpu.why  # read once, then from the memo
