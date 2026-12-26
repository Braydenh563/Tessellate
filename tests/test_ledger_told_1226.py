"""Sums, conversions and code asked for inside a story: the figures are picked out of the telling, and nothing is guessed."""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import composer_general

TODAY = datetime.date(2026, 12, 26)


def said(ask: str) -> str:
    made = composer_general.answer(ask, TODAY)
    return made.text if made else ""


@pytest.mark.parametrize("ask, must", [
    ("so i get paid 14.20 an hour, did 37.5 hours last week plus 6 hours overtime at time and a half. whats that before tax", r"660\.30"),
    ("I'm on £12 an hour. Worked 40 hours and then 5 more on Sunday at double time. How much should I be getting?", r"600"),
    ("my daughter is saving for a bike that costs $245. she has $80 already and gets $15 a week. how many weeks till she can get it?", r"\b11 weeks"),
    ("We want a holiday that costs £900. I've got £150 put by and can add £50 a month. How long until we get there?", r"\b15 months"),
    ("train leaves at 14:48 and I arrive 17:23, but it sits at a station for 12 minutes on the way. how long am i actually moving?", r"2 hours 23 minutes"),
    ("We're painting the spare room. Its 4m by 3m, walls 2.4m high, one door about 1.6 square metres and a window 1.4 square metres. Two coats, and the tin says 12 square metres per litre. How many litres do we need?", r"5\.1 litres"),
    ("car does 46 miles per gallon (uk), petrol is £1.45 a litre, and its 230 miles to my sisters. roughly what will it cost there and back", r"£65\.92"),
    ("how many seconds in a leap year", r"31,622,400"),
    ("call is at 3pm London time on 14 January, what time is that for someone in Sydney?", r"2(?::00)? ?am.*15 January"),
    ("my new treadmill only shows km/h and I usually run a 9 minute mile. what speed should I set?", r"10\.7 km/h"),
    ("I need to get dinner on the table at 6:30. The chicken takes 1 hr 20 plus 15 mins resting, potatoes need 50 minutes. when do i start everything", r"(?s)chicken.*4:55.*potatoes.*5:40"),
])
def test_the_figures_are_found_in_the_telling(ask, must):
    assert re.search(must, said(ask), re.I), said(ask)


@pytest.mark.parametrize("ask", [
    "when did tom sprain his ankle",
    "what is dad's blood pressure",
    "what do I know about golf holes",
    "I paid the plumber £60 on Tuesday.",
])
def test_their_own_stays_with_the_notes(ask):
    assert not said(ask), said(ask)


@pytest.mark.parametrize("ask, must", [
    ("excel formula to add up column C only where column A says \"Paid\"", r'SUMIF\(A:A, ?"Paid", ?C:C\)'),
    ("sql question. table orders(id, customer_id, total, created_at). I want the top 5 customers by total spend in 2025",
     r"(?s)SUM\(total\).*2025-01-01.*2026-01-01.*GROUP BY customer_id.*LIMIT 5"),
    ("Could you write me a small python script that renames every .jpeg in a folder to .jpg? I'd like it to show me what it would do first before changing anything, as these are my holiday photos and I'm a bit nervous.",
     r"(?is)glob.*jpeg.*(dry_run|DO_IT|apply)"),
    ("my javascript does [10, 1, 5, 100].sort() and gives [1, 10, 100, 5]??? why and how do i fix it", r"\(a, b\) => a - b"),
    ("boiling point of water at the top of everest roughly", r"\b7[01] ?°C"),
    ("how many bones does an adult have", r"\b206\b"),
    ("Which planet has the most moons at the moment, as far as you know?", r"Saturn"),
    ("how does a heat pump heat a house if its freezing outside", r"(?i)heat pump.*|refrigerant"),
    ("cooked rice left out on the side all night, ok to eat?", r"(?i)throw|bin it|don't eat"),
    ("keep getting overdrawn by the end of the month, how do i actually stick to a budget", r"(?i)payday"),
    ("how much is a flight to lisbon next friday", r"(?i)can't|no live|price"),
    ("can you ring the dentist and cancel my 10am", r"(?i)can't (?:make|ring|call)"),
])
def test_code_facts_and_limits(ask, must):
    assert re.search(must, said(ask)), said(ask)
