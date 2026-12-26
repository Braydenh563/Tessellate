"""The figure itself, as `ai/kept_numbers.py` reads it: its sign, a change and a range, the way a sum of money is
written, a limit, and a date in figures. Each line here was once kept as a number the person never wrote."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import kept_numbers as kn
from tessellate.ai import recognise
from tests.test_kept_numbers import NOW, notes, one


def read(line: str) -> list[tuple[float, ...]]:
    return [tuple(round(v, 2) for v in f.values) for f in kn.readings_in(line, NOW.date())]


@pytest.mark.parametrize(("line", "value"), [
    ("Freezer temperature −18°C", -18), ("Freezer temperature -18°C", -18), ("Freezer -18.5 °C", -18.5), ("Freezer −18C", -18), ("Freezer temperature −18", -18),
    ("Freezer temperature: -18", -18), ("Freezer temperature –18°C", -18), ("Outside temp 5°C", 5), ("Bank balance −£40", -40), ("Weight - 82kg", 82), ("Weight-82kg", 82),
    # A change says its new value.
    ("Weight 84kg -> 82kg", 82), ("Weight 84kg→82kg", 82), ("Weight 84 -> 82kg", 82), ("Weight 84kg -> 83kg -> 82kg", 82), ("Weight 84kg => 82kg", 82), ("Weight 84kg > 82kg", 82),
    ("Boiler pressure 0.7 → 1.2 after topping up", 1.2), ("Weight 12st 4lb -> 12st 2lb", 77.11), ("Weight 84kg, now 82kg", 82), ("Weight was 84kg, now down to 82kg", 82), ("Slept 6h 30m -> 7h 10m", 25800), ("Ran 5k 31:20 -> 30:10", 1810),
    # A sum of money, however its thousands and pence are marked.
    ("Savings €1.200,50", 1200.5), ("Savings £1,200.50", 1200.5), ("Savings €12,50", 12.5), ("Savings €1.200.000", 1_200_000), ("Savings £3m", 3_000_000), ("Savings $3M", 3_000_000),
    ("Savings £3 million", 3_000_000), ("Savings £1.2bn", 1_200_000_000), ("Savings £3k", 3000), ("Savings €1 200", 1200), ("Diesel £1.459", 1.46), ("Weight 1.200,5kg", 1200.5),
    # The same weight said twice.
    ("Weight 82kg/180lb", 82), ("Weight 82kg (180lb)", 82), ("_Weight_ 82kg", 82),
])
def test_a_figure_is_read_as_it_was_meant(line, value):
    assert read(line) == [(value,)]


@pytest.mark.parametrize(("line", "values"), [("Mood 7/10 -> 8/10", (8, 10)), ("Mood 7 -> 8/10", (8, 10)), ("BP 140/90 -> 130/80", (130, 80))])
def test_a_pair_that_changed_is_its_new_one(line, values):
    assert read(line) == [values]


@pytest.mark.parametrize("line", [
    # How far it moved, not where it is.
    "Weight -0.4kg this week", "Weight −0.4kg this week", "Weight +0.4kg", "Weight: -0.4kg", "Golf score -3", "Savings -£200", "Savings +£200", "Parkrun -0:30",
    # A dash that may be a minus.
    "Freezer - 18°C", "Freezer – 18°C",
    # A range is no one value.
    "Weight 82-86kg", "Weight 82–86kg", "Weight 82kg-86kg", "Weight 82 - 86 kg", "Weight 81.5-82kg", "Weight 82kg to 84kg", "Sleep 6-7 hours", "Slept 6–7h", "Sleep 6 to 7 hours", "Mood 7-8/10",
    "Mood 7/10 - 8/10", "BP 130/80-140/90", "Weight 82kg or 83kg", "Weight 82kg / 83kg", "Savings £3 m", "Weight 12st 4lb - 12st 8lb", "Weight 82-86kg, 84kg I think",
    # A limit.
    "Weight <82kg", "Weight < 82kg", "Weight >82kg", "Weight ≤82kg", "BP <140/90", "Blood sugar >= 7.8",
    # A price in thousandths, or thousands.
    "Savings €1.200",
    # The old value.
    "Weight was 90kg when I started", "Weight 90kg at the start", "Weight was 90kg back then", "Weight used to be 90kg", "Weight 90kg to begin with",
    # Which day is not said: the third of December or the twelfth of March.
    "Weight 82kg on 12/03", "Weight 82kg (3/12)",
])
def test_a_figure_that_is_no_reading(line):
    assert read(line) == []


@pytest.mark.parametrize(("line", "value"), [
    ("Weight 82kg - feeling good", 82), ("Weight 82kg - BP 130/80 after", 82), ("Week 3 - weight 82kg", 82), ("Weight was 82kg when I woke", 82), ("Boiler pressure 1.2 when cold", 1.2),
    ("Weight ~82kg", 82), ("Weight 82kg - 2 coffees", 82), ("Ran 5k - 31:20", 1880), ("Weight 82kg at the start of the week", 82),
])
def test_a_mark_beside_a_reading_leaves_it(line, value):
    assert (value,) in read(line)


def test_the_coldest_is_the_lowest():
    s = one("Freezer temperature −18°C", "Freezer temperature -15C", "Freezer temperature −21°C")
    found = kn.facts(s)
    assert (s.shown(found["low"]), s.shown(found["high"])) == ("−21°C", "-15C")
    assert s.say((-18.0,)) == "-18°C" and kn.line_for(s, "-19") == "Freezer temperature -19°C"


def test_a_change_is_shown_by_its_new_value_and_its_whole_line():
    s = one("Weight 85kg", "Weight 84kg → 82kg", "Weight 81kg")
    assert [r.said for r in s.readings] == ["85kg", "82kg", "81kg"]
    assert s.readings[1].words == "Weight 84kg → 82kg"


@pytest.mark.parametrize(("line", "day"), [
    ("Weight 82kg on 25/11", date(2026, 11, 25)), ("Weight 82kg (25/11)", date(2026, 11, 25)), ("Weight 82kg 25/11/2026", date(2026, 11, 25)), ("25/11: weight 82kg", date(2026, 11, 25)),
    ("Weight 82 kg, 25/11", date(2026, 11, 25)), ("Weight 82kg as of 25/11/2026", date(2026, 11, 25)),
    ("Weight 82kg as of 3 December", date(2026, 12, 3)), ("Weight approx 82kg", NOW.date()), ("Weight 82kg on 12/12", date(2026, 12, 12)), ("Mood 7/10", NOW.date()), ("Weight 82kg on 2026-12-03", date(2026, 12, 3)),
])
def test_a_day_in_figures_dates_the_reading(line, day):
    (found,) = kn.readings_in(line, NOW.date())
    assert found.tokens in (("weight",), ("mood",))
    assert (NOW.date() - day).days == found.back


def test_a_day_in_figures_follows_the_order_the_person_set(monkeypatch):
    monkeypatch.setitem(recognise._DATE_ORDER, "setting", "day")
    lines = notes("Weight 84kg", "Weight 83kg", "Weight 82kg on 12/03")
    assert kn.read(lines)[0].readings[0].at.date() == date(2026, 3, 12)
    monkeypatch.setitem(recognise._DATE_ORDER, "setting", "month")
    assert kn.read(lines)[0].readings[0].at.date() == date(2026, 12, 3)


def test_money_is_read_the_same_by_every_reader():
    got = [(v, u) for _, v, u, _ in recognise.measures("€1.200,50 and £3m, €12,50, £1,200 then £2.5 million, $5m, £4, £20 M&S")]
    assert got == [(1200.5, "€"), (3_000_000, "£"), (12.5, "€"), (1200, "£"), (2_500_000, "£"), (5_000_000, "$"), (4, "£"), (20, "£")]


def test_a_note_with_a_long_line_of_figures_is_read_in_no_time():
    line = "Weight " + " - ".join(["82"] * 2000) + "kg"
    assert read(line) == []
