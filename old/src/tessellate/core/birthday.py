"""A birthday as a date (L-general-4686): "YYYY-MM-DD", or "--MM-DD" when the year is not known.

Pure, so the contact page, the calendar and the .vcf reader share one reading of it. The year 1604 is the
address books' "no year" (Apple writes it, and a date picker cannot leave the year out)."""

from __future__ import annotations

import re
from datetime import date

NO_YEAR = 1604
_MONTHS = {name: i for i, name in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_ISO = re.compile(r"(\d{4})-?(\d\d)-?(\d\d)(?:T.*)?")
_NO_YEAR_ISO = re.compile(r"--(\d\d)-?(\d\d)")
_MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_DAY_FIRST = re.compile(rf"(\d{{1,2}})(?:st|nd|rd|th)?(?:\s+of)?\s+{_MONTH}(?:,?\s+(\d{{4}}))?", re.I)
_MONTH_FIRST = re.compile(rf"{_MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?", re.I)
#: The free-field names a birthday was typed under before it had a field of its own.
LABELS = frozenset({"birthday", "birth day", "birth date", "birthdate", "date of birth", "born", "dob", "bday"})


def _made(year: int | None, month: int, day: int) -> str:
    known = year if year and year != NO_YEAR else None
    try:
        date(known or 2000, month, day)  # 2000 is a leap year: 29 February is a birthday
    except ValueError:
        return ""
    return f"{known:04d}-{month:02d}-{day:02d}" if known else f"--{month:02d}-{day:02d}"


def parse(said: object) -> str:
    """`said` as a stored birthday, or "" when it is not one. Figures alone in another order ("3/4") are not
    guessed at."""
    text = " ".join(str(said or "").split())
    if found := _ISO.fullmatch(text):
        return _made(int(found[1]), int(found[2]), int(found[3]))
    if found := _NO_YEAR_ISO.fullmatch(text):
        return _made(None, int(found[1]), int(found[2]))
    if found := _DAY_FIRST.fullmatch(text):
        return _made(int(found[3] or 0), _MONTHS[found[2][:3].lower()], int(found[1]))
    if found := _MONTH_FIRST.fullmatch(text):
        return _made(int(found[3] or 0), _MONTHS[found[1][:3].lower()], int(found[2]))
    return ""


def of(stored: str, fields: list) -> str:
    """The contact's birthday: the field, else a free field named for one, so nothing is typed again."""
    if stored:
        return stored
    for row in fields:
        if str(row.get("label", "")).strip().casefold() in LABELS and (found := parse(row.get("value"))):
            return found
    return ""


def falls(birthday: str, start: date, end: date) -> list[tuple[date, int | None]]:
    """`(day, age turned)` for each year's birthday in [start, end]: 29 February on 28 in a short year."""
    if not birthday:
        return []
    month, day = int(birthday[-5:-3]), int(birthday[-2:])
    born = None if birthday.startswith("--") else int(birthday[:4])
    days = []
    for year in range(start.year, end.year + 1):
        try:
            at = date(year, month, day)
        except ValueError:
            at = date(year, 2, 28)
        if start <= at <= end and (born is None or year >= born):
            days.append((at, None if born is None or year == born else year - born))
    return days
