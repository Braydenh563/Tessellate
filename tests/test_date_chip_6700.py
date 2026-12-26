"""The card's date chip says the date ahead (L-general-6700): a month with its year is read, one day said twice is
said once, and a date in another year says which."""

from __future__ import annotations

import shutil
from datetime import datetime

import pytest

from tessellate.entry import redate, timewords
from tests._js_run import function, run

NOW = datetime(2026, 12, 26, 10, 0)


def _read(text: str) -> list[tuple[str, str, str]]:
    return [(m.phrase, f"{m.at}"[:10], m.precision) for m in timewords.find(text, NOW)]


@pytest.mark.parametrize(
    "text, at, precision",
    [
        ("Next service due December 2027.", "2027-12-01", "month"),
        ("Passport expires March 2031.", "2031-03-01", "month"),
        ("Lease from Sept. 2027", "2027-09-01", "month"),
        ("Warranty until 2029.", "2029-01-01", "year"),
        ("The domain expires 2028", "2028-01-01", "year"),
    ],
)
def test_a_month_or_year_ahead_is_read(text, at, precision):
    assert [(d, p) for _, d, p in _read(text)] == [(at, precision)]


@pytest.mark.parametrize("text", ["We may 3000 times", "Read until 2000 words", "Room 2027 is free", "Version 2027.1 is out"])
def test_a_bare_number_is_no_date(text):
    assert _read(text) == []


def test_a_day_with_its_year_is_still_that_day():
    assert _read("Renew by 4 December 2027") == [("4 December 2027", "2027-12-04", "day")]


def test_the_phrase_stops_before_the_full_stop():
    assert _read("Next check-up is 9 June.")[0][0] == "9 June"


def test_notes_already_saved_are_read_again():
    assert redate.VERSION >= 6


STANDS = """
class D extends Date { constructor(...a) { super(...(a.length ? a : ["2026-12-26T10:00:00"])); } }
globalThis.Date = D;
const clockOptions = Object.assign(() => ({}), { day: (d, o) => d.toLocaleDateString("en-GB", o) });
const chip = (text) => ({ text, setAttribute() {} });
"""


def _chip(dates: list[dict]) -> str:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    source = function("entry-card.js", "entryMentionedDatesChip")
    return run(source, STANDS, f"return entryMentionedDatesChip({{ dates: {dates!r} }}).text;").replace("ph:calendar-blank ", "")


def _on(at: str, precision: str = "day") -> dict:
    return {"at": at, "precision": precision, "phrase": "said"}


def test_one_day_said_twice_is_said_once():
    assert _chip([_on("2027-06-01", "month"), _on("2027-06-09")]) == "Mentions 9 Jun 2027"
    assert _chip([_on("2027-06-09"), _on("2027-06-09")]) == "Mentions 9 Jun 2027"
    assert _chip([_on("2027-06-01", "month"), _on("2027-07-09")]) == "Mentions Jun 2027, 9 Jul 2027"


def test_the_year_is_said_only_when_it_is_another_one():
    assert _chip([_on("2026-12-26"), _on("2027-12-01", "month")]) == "Mentions 26 Dec, Dec 2027"
