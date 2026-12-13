"""L-chat-64, the `holidays` library's first use: the holidays that move or fall on a country's own day (Easter,
Good Friday, Boxing Day, Thanksgiving) are dates the window reader knows, beside its fixed Christmas and New Year.
Every test fixes the anchor day; none reads the real clock."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import recognise, recognise_holidays

TODAY = date(2026, 11, 14)


@pytest.mark.parametrize(
    ("phrase", "tense", "day"),
    [
        ("last easter", "past", date(2026, 4, 5)),
        ("easter", "future", date(2027, 3, 28)),
        ("easter sunday", "past", date(2026, 4, 5)),
        ("good friday", "past", date(2026, 4, 3)),
        ("easter monday", "past", date(2026, 4, 6)),
        ("last thanksgiving", "past", date(2025, 11, 27)),
        ("thanksgiving", "future", date(2026, 11, 26)),
        ("next thanksgiving", "future", date(2026, 11, 26)),
        ("this easter", "past", date(2026, 4, 5)),
        ("last boxing day", "past", date(2025, 12, 26)),
        ("boxing day", "future", date(2026, 12, 26)),
    ],
)
def test_a_moving_holiday_is_its_day(phrase, tense, day):
    found = recognise.span(phrase, TODAY, tense)
    assert found is not None and found[0] == found[1] == day, found


def test_a_pointed_holiday_names_its_year():
    assert recognise_holidays.with_holiday_year("last Easter", date(2026, 4, 5)) == "last Easter (2026)"
    assert recognise_holidays.with_holiday_year("last Thanksgiving", date(2025, 11, 27)) == "last Thanksgiving (2025)"
    assert recognise_holidays.with_holiday_year("last Tuesday", date(2026, 11, 10)) == "last Tuesday"


def test_christmas_stays_the_fixed_table():
    assert recognise.span("last christmas", TODAY, "past")[0] == date(2025, 12, 25)


@pytest.mark.parametrize(
    ("phrase", "tense", "day"),
    [
        ("memorial day", "future", date(2027, 5, 31)),
        ("labor day", "past", date(2026, 9, 7)),
        ("mlk day", "future", date(2027, 1, 18)),
        ("presidents day", "past", date(2026, 2, 16)),
        ("juneteenth", "past", date(2026, 6, 19)),
        ("anzac day", "future", date(2027, 4, 25)),
        ("australia day", "past", date(2026, 1, 26)),
        ("waitangi day", "future", date(2027, 2, 6)),
        ("matariki", "past", date(2026, 7, 10)),
        ("canada day", "past", date(2026, 7, 1)),
        ("diwali", "past", date(2026, 11, 8)),
        ("st patrick's day", "future", date(2027, 3, 17)),
        ("last diwali", "past", date(2026, 11, 8)),
        ("next anzac day", "future", date(2027, 4, 25)),
    ],
)
def test_a_holiday_one_country_keeps_is_read_from_its_calendar(phrase, tense, day):
    """Owner 2026-12-07, library utilisation (L-timeline-17): the bundled calendars name days the two tables of
    Britain and the US did not, so a reminder for Anzac Day or a question about last Diwali has a date."""
    found = recognise.span(phrase, TODAY, tense)
    assert found is not None and found[0] == found[1] == day, found


def test_a_pointed_holiday_from_another_calendar_names_its_year():
    assert recognise_holidays.with_holiday_year("last Diwali", date(2026, 11, 8)) == "last Diwali (2026)"
    assert recognise_holidays.with_holiday_year("next Anzac Day", date(2027, 4, 25)) == "next Anzac Day (2027)"


@pytest.mark.parametrize(
    ("said", "words", "day"),
    [
        ("call mum on diwali", "Call mum", date(2027, 10, 29)),
        ("parade on anzac day", "Parade", date(2027, 4, 25)),
        ("call mum on easter", "Call mum", date(2027, 3, 28)),
        ("buy easter eggs", "Buy easter eggs", date(2027, 3, 28)),
        ("buy christmas tree", "Buy christmas tree", date(2026, 12, 25)),
        ("book thanksgiving dinner", "Book thanksgiving dinner", date(2026, 11, 26)),
    ],
)
def test_a_reminder_finds_every_dated_holiday_in_its_sentence(said, words, day):
    """L-timeline-17: the window grammar finds every holiday `holiday_day` dates (Easter and Thanksgiving were
    dated since L-chat-64 but never found in a sentence), and a holiday right before a plain noun is the kind of
    thing, kept in the reminder's words ("Buy eggs" before)."""
    from datetime import datetime

    from tessellate.ai import recognise_reminders

    got = recognise_reminders.parse_reminder_text(said, datetime(2026, 11, 14, 9))
    assert got is not None and got["text"] == words and got["due_at"].date() == day, got


def test_a_question_reads_a_calendar_holiday_as_its_window_or_its_topic():
    from tessellate.ai import composer_notes, recognise_windows

    assert composer_notes._window("what did I write last diwali", TODAY)[:2] == (date(2026, 11, 8), date(2026, 11, 8))  # noqa: SLF001
    assert composer_notes._window("what did I write on anzac day", TODAY)[:2] == (date(2026, 4, 25), date(2026, 4, 25))  # noqa: SLF001
    assert recognise_windows.a_topic_phrase("who is coming for anzac day", "anzac day")
    assert not recognise_windows.a_topic_phrase("what did I do on anzac day", "anzac day")


@pytest.mark.parametrize(
    ("phrase", "locale", "day"),
    [
        ("labour day", "en-NZ", date(2027, 10, 25)),
        ("labour day", "en-CA", date(2027, 9, 6)),
        ("labour day", "en-US", date(2027, 9, 6)),
        ("king's birthday", "en-NZ", date(2027, 6, 7)),
        ("kings birthday", "en_NZ", date(2027, 6, 7)),
    ],
)
def test_a_country_bound_holiday_reads_the_locales_country(phrase, locale, day):
    """L-timeline-17: Labour Day and King's Birthday differ by country, so the locale's region picks the calendar."""
    found = recognise.span(phrase, TODAY, "future", locale)
    assert found is not None and found[0] == found[1] == day, found


@pytest.mark.parametrize(
    ("phrase", "day"), [("labour day", date(2027, 10, 4)), ("king's birthday", date(2027, 6, 14))]
)
def test_an_australian_state_holiday_reads_the_day_most_states_keep(phrase, day):
    """L-timeline-19: Australia keeps Labour Day and King's Birthday by state, and an en-AU locale names no state, so
    the day most states keep is read (Labour Day in NSW, ACT and SA; King's Birthday everywhere but QLD and WA)."""
    found = recognise.span(phrase, TODAY, "future", "en-AU")
    assert found is not None and found[0] == found[1] == day, found


@pytest.mark.parametrize(("phrase", "locale"), [("labour day", "en"), ("king's birthday", "en-US"), ("labour day", "en-GB")])
def test_a_country_bound_holiday_with_no_calendar_reads_as_nothing(phrase, locale):
    assert recognise.span(phrase, TODAY, "future", locale) is None


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ("call mum on christmas please", "Call mum please"),
        ("call mum on christmas eve please", "Call mum please"),
        ("call mum on diwali please", "Call mum please"),
        ("call mum on christmas", "Call mum"),
    ],
)
def test_a_holiday_cut_takes_its_preposition_with_it(said, words):
    from datetime import datetime

    from tessellate.ai import recognise_reminders

    got = recognise_reminders.parse_reminder_text(said, datetime(2026, 11, 14, 9))
    assert got is not None and got["text"] == words, got
