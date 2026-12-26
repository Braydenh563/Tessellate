"""A holiday or a bare weekend as a time phrase: the preposition it takes and the year a pointed one names. Moved from `recognise_windows`.
Also a note's own "yesterday" or "this morning" and the day it meant, for `realise.pin_deictic`."""

from __future__ import annotations

import re
from datetime import date, timedelta

from tessellate.core.lazyre import lazy_compile

#: The preposition a holiday or a bare weekend takes (audit 1031 C3: "nothing
#: went into your notes Christmas" had none).
HOLIDAY_PREP = {
    "christmas": "at Christmas", "xmas": "at Christmas", "easter": "at Easter", "new year": "at New Year",
    "new year's": "at New Year", "halloween": "on Halloween", "thanksgiving": "at Thanksgiving",
    "boxing day": "on Boxing Day", "valentine's day": "on Valentine's Day", "new year's day": "on New Year's Day",
    "new year's eve": "on New Year's Eve", "christmas eve": "on Christmas Eve", "christmas day": "on Christmas Day",
    "the weekend": "over the weekend", "weekend": "over the weekend",
}


def holiday_said(low: str) -> str:
    return HOLIDAY_PREP.get(low.removeprefix("on ").removeprefix("at ").removeprefix("for ").strip(), "")


#: The days kept on one fixed month and day, under every name they are typed by. The one table: the reader, the
#: pattern that finds them in a sentence and a repeat's "except christmas" all come from it.
_FIXED_DAYS = {
    (1, 1): ("new year's day", "new years day", "new year day", "new year"),
    (2, 14): ("valentine's day", "valentines day"),
    (4, 1): ("april fools' day", "april fools day", "april fool's day"),
    (10, 31): ("halloween", "hallowe'en"),
    (11, 5): ("guy fawkes night", "guy fawkes"),
    (12, 24): ("christmas eve", "xmas eve"),
    (12, 25): ("christmas day", "christmas", "xmas day", "xmas"),
    (12, 31): ("new year's eve", "new years eve"),
}
HOLIDAYS = {name: day for day, names in _FIXED_DAYS.items() for name in names}

#: Every holiday a date is read for (`holiday_day`), as a pattern: the window grammar finds them in a sentence, a
#: pointer names their year, and a reminder tells a holiday that is its time from one that is its subject.
HOLIDAY_NAMES = (
    "|".join(sorted(HOLIDAYS, key=len, reverse=True))  # longest first: "christmas eve" before "christmas"
    + r"|easter(?: sunday| monday)?|good friday|boxing day"
    r"|thanksgiving(?: day)?|memorial day|labor day|mlk day|martin luther king day|presidents'? day|juneteenth|veterans day"
    r"|columbus day|anzac day|australia day|waitangi day|matariki|canada day|diwali|(?:st|saint) patrick'?s day"
    r"|labou?r day|king'?s birthday"
).replace("'", "['\u2019]")  # a phone types a curly apostrophe
POINTED_HOLIDAY = lazy_compile(r"(?:last|next|this) (?:" + HOLIDAY_NAMES + ")", re.I)


def with_holiday_year(phrase: str, day: date | None) -> str:
    """"last Christmas" as "last Christmas (2025)": a holiday asked by pointer names its year, so the answer says which one
    it read (W8B 1111). Any other phrase, or no day, is left as it is."""
    return f"{phrase} ({day.year})" if day is not None and POINTED_HOLIDAY.fullmatch(" ".join(phrase.split())) else phrase


#: A note's own day words, said stale once the note is a day old (L-chat-331).
NOTE_DEICTIC = lazy_compile(r"\b(?P<w>yesterday|today|tonight|this (?:morning|afternoon|evening))\b", re.I)


def deictic_day(word: str, written: date) -> date:
    """The day a note's "yesterday", "today" or "this morning" meant, read from the day it was written."""
    return written - timedelta(days=1) if word.lower() == "yesterday" else written


#: Holidays no fixed month and day gives (L-chat-64): the day is read from the `holidays` calendar of the country that
#: keeps it, as (country, the calendar's name for it, days after that day). Easter Sunday is the Friday plus two.
_CALENDAR_HOLIDAYS = {
    "good friday": ("GB", "Good Friday", 0), "easter": ("GB", "Good Friday", 2), "easter sunday": ("GB", "Good Friday", 2),
    "easter monday": ("GB", "Good Friday", 3), "boxing day": ("GB", "Boxing Day", 0), "thanksgiving": ("US", "Thanksgiving Day", 0),
    "thanksgiving day": ("US", "Thanksgiving Day", 0),
    # Days only one bundled calendar keeps, so no locale is needed to place them (owner 2026-12-07, library
    # utilisation, L-timeline-17); "labour day" and "king's birthday" differ by country and wait for the locale.
    "memorial day": ("US", "Memorial Day", 0), "labor day": ("US", "Labor Day", 0),
    "mlk day": ("US", "Martin Luther King Jr. Day", 0), "martin luther king day": ("US", "Martin Luther King Jr. Day", 0),
    "presidents day": ("US", "Washington's Birthday", 0), "presidents' day": ("US", "Washington's Birthday", 0),
    "juneteenth": ("US", "Juneteenth National Independence Day", 0), "veterans day": ("US", "Veterans Day", 0),
    "columbus day": ("US", "Columbus Day", 0), "anzac day": ("AU", "ANZAC Day", 0), "australia day": ("AU", "Australia Day", 0),
    "waitangi day": ("NZ", "Waitangi Day", 0), "matariki": ("NZ", "Matariki", 0), "canada day": ("CA", "Canada Day", 0),
    "diwali": ("IN", "Diwali (Deepavali)", 0), "st patrick's day": ("IE", "Saint Patrick's Day", 0),
    "st patricks day": ("IE", "Saint Patrick's Day", 0), "saint patrick's day": ("IE", "Saint Patrick's Day", 0),
    "saint patricks day": ("IE", "Saint Patrick's Day", 0),
}
#: The calendar holidays as a question's topic ("who is coming for Anzac Day"), as `a_topic_phrase` reads them.
CALENDAR_TOPICS = frozenset(name.replace("'", "") for name in _CALENDAR_HOLIDAYS)


#: Days several countries keep on their own dates, so only the locale's country can place them (L-timeline-17):
#: the calendar's names for each ("Labor Day" in the US).
_COUNTRY_HOLIDAYS = {
    "labour day": ("Labour Day", "Labor Day"), "king's birthday": ("King's Birthday",), "kings birthday": ("King's Birthday",),
}


def country_of(locale: str | None) -> str | None:
    """The region of a locale ("en-NZ" is "NZ"), None for a bare language."""
    for part in re.split(r"[-_]", str(locale or ""))[1:]:
        if len(part) == 2 and part.isalpha():
            return part.upper()
    return None


def _book(country: str, **kw):
    """A country's calendar in its own language: left unset, holidays reads the names' language from LANG and the
    like, so a C locale renamed New Zealand's Labour Day "Labor Day" and lost the names looked up here."""
    import holidays  # noqa: PLC0415  # the first date asked for one loads it, not every start

    return holidays.country_holidays(country, language=_language(country), **kw)


_LANGUAGES: dict[str, str | None] = {}


def _language(country: str) -> str | None:
    if country not in _LANGUAGES:
        import holidays  # noqa: PLC0415

        _LANGUAGES[country] = getattr(holidays.country_holidays(country), "default_language", None)
    return _LANGUAGES[country]


#: The person's State or region (Settings, General, Calendar; L-timeline-20) as "AU-QLD": a country's code, then the
#: `holidays` library's code for one of its subdivisions. Empty is "Most states".
_SAVED_REGION = {"value": ""}


def configure_holiday_region(value: str | None) -> None:
    _SAVED_REGION["value"] = str(value or "")


def region_subdiv(country: str | None, saved: str | None = None) -> str | None:
    """The saved subdivision when it is one of `country`'s, else None: a region picked under another locale's country
    is stale, never applied (Tasmania is a state of Australia and a region of New Zealand)."""
    code, _, subdiv = (_SAVED_REGION["value"] if saved is None else saved).partition("-")
    return subdiv if country and code == country and subdiv else None


#: The browser's locale as last reported (`season_locale`), for a surface that was sent none (chat's tool).
_SAVED_LOCALE = {"value": ""}


def configure_holiday_locale(value: str | None) -> None:
    _SAVED_LOCALE["value"] = str(value or "")


def holiday_token(locale: str | None) -> str | None:
    """Whose public holidays a repeat leaves out, as "NZ" or "AU-QLD": the locale's country, else the saved region's,
    else the saved locale's."""
    country = country_of(locale) or _SAVED_REGION["value"].partition("-")[0] or country_of(_SAVED_LOCALE["value"])
    if not country or _calendar_of(country, ()) is None:
        return None
    state = region_subdiv(country)
    return f"{country}-{state}" if state else country


def _calendar_of(country: str, years, subdiv: str | None = None):  # noqa: ANN001, ANN202
    """The country's holiday calendar, its subdivision's when `subdiv` is one it has; None for a country the library
    does not know. A subdivision it lacks reads as none, never an error."""
    for state in (subdiv, None) if subdiv else (None,):
        try:
            return _book(country, subdiv=state, years=years)
        except NotImplementedError:
            continue
    return None


def holiday_regions(country: str | None) -> list[tuple[str, str]]:
    """The country's subdivisions as (code, name), by name; the name is the library's longest alias for the code (its
    full name rather than an abbreviation), else the code. None for no country or one the library lacks."""
    calendar = _calendar_of(country, ()) if country else None
    if calendar is None:
        return []
    names: dict[str, str] = {}
    for alias, code in (getattr(calendar, "subdivisions_aliases", None) or {}).items():
        if len(alias) > len(names.get(code, "")):
            names[code] = alias
    return sorted(((code, names.get(code, code)) for code in calendar.subdivisions), key=lambda row: row[1].casefold())


def _country_day(text: str, year: int, country: str | None, subdiv: str | None = None) -> date | None:
    names = _COUNTRY_HOLIDAYS.get(text)
    calendar = None if names is None or country is None else _calendar_of(country, year, subdiv)
    if calendar is None:
        return None
    for name in names:
        days = calendar.get_named(name, lookup="exact")
        if days:
            return min(days)
    return _most_states_day(country, names, year)


def _most_states_day(country: str, names: tuple[str, ...], year: int) -> date | None:
    """The day most of a country's states keep a holiday the nation does not (Australia's Labour Day, L-timeline-19): a
    locale names no state, so the commonest day is read, the earlier on a tie; None when no state keeps it."""
    kept: dict[date, int] = {}
    for state in getattr(_book(country), "subdivisions", ()):
        calendar = _book(country, subdiv=state, years=year)
        days = [day for name in names for day in calendar.get_named(name, lookup="exact")]
        if days:
            kept[min(days)] = kept.get(min(days), 0) + 1
    return min(kept, key=lambda day: (-kept[day], day)) if kept else None


def _calendar_day(text: str, year: int) -> date | None:
    """The day of a moving holiday in `year`, None for a word that is not one."""
    found = _CALENDAR_HOLIDAYS.get(text)
    if found is None:
        return None
    country, name, after = found
    days = _book(country, years=year).get_named(name, lookup="exact")
    return min(days) + timedelta(days=after) if days else None


def holiday_day(text: str, year: int, country: str | None = None, subdiv: str | None = None) -> date | None:
    """A named holiday's day in `year`: the fixed table first, then the calendars; `country` (a region code) places the
    days that differ by country, and `subdiv` (one of its states) the days that differ by state (L-timeline-20)."""
    text = text.replace("\u2019", "'")
    if text in HOLIDAYS:
        month, day_n = HOLIDAYS[text]
        return date(year, month, day_n)
    return _calendar_day(text, year) or _country_day(text, year, country, subdiv)


def public_holidays(country: str | None, first: date, last: date, subdiv: str | None = None) -> list[tuple[date, str]]:
    """The country's public holidays from `first` to `last`, by day (L-timeline-18), its state's with `subdiv`
    (L-timeline-20); none for no or an unknown country."""
    calendar = _calendar_of(country, range(first.year, last.year + 1), subdiv) if country else None
    if calendar is None:
        return []
    return sorted((day, name) for day, name in calendar.items() if first <= day <= last)
