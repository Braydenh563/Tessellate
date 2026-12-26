"""L-general-5503: a sentence the server writes says its days in the order the page beside it does.

The page draws "December 21" for an en-US browser; the Dashboard's own sentence said "since 21 May 2024",
because only Chat told the server which language it was asked in."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from tessellate.ai import (
    briefing, commands_when, composer_this, currency_rates, forms, insights, notebook_stats, recognise,
    recognise_reminders, recognise_repeats, stats_period, template_fill, utilities,
)
from tessellate.core.database import Entry

DAY = date(2026, 5, 21)
AT = datetime(2026, 5, 21, 9, 30)
TODAY = date(2026, 12, 23)
SAID = {
    "stats": lambda: stats_period.words(stats_period.of_days(DAY, TODAY, TODAY), TODAY),
    "a briefing's title": lambda: briefing.compose(_Nothing(), AT, AT)[0],
    "how soon": lambda: composer_this.how_soon("2026-05-21", date(2026, 5, 1)),
    "the rates": lambda: currency_rates.said_day(DAY),
    "a command": lambda: commands_when._when_words(AT),
    "a form": lambda: forms._day(DAY),
    "a fact confirmed": lambda: insights.confirmed_line("Golf is a hobby of yours", DAY),
    "the notes' span": lambda: notebook_stats._span_words([AT, AT + timedelta(days=9)]),
    "a repeat": lambda: recognise_repeats.rule_words("daily;UNTIL=20260521"),
    "two reminders": lambda: recognise_reminders.two_said([{"text": "a", "due_at": AT}, {"text": "b", "due_at": AT}], TODAY),
    "a template": lambda: template_fill.fill("{date}", AT),
    "a calculation": lambda: utilities._day_words(DAY),
    "a reading": lambda: recognise._day_words(DAY),
}


class _Nothing:
    """A session with nothing in it."""

    def scalars(self, _query):  # noqa: ANN001, ANN202
        return self

    execute = scalars

    def all(self) -> list:
        return []

    def first(self) -> None:
        return None

    def __iter__(self):  # noqa: ANN204
        return iter(())


@pytest.fixture(autouse=True)
def _reset():
    before = dict(recognise._HEMISPHERE)
    yield
    recognise._HEMISPHERE.update(before)
    recognise.configure_date_order("auto")


@pytest.mark.parametrize("name", sorted(SAID))
def test_a_sentence_says_its_day_in_the_persons_order(name):
    said = {}
    for locale in ("en-GB", "en-US"):
        recognise.note_locale(locale)
        said[locale] = SAID[name]()
    assert "21 May" in said["en-GB"], said
    assert "May 21" in said["en-US"] and "21 May" not in said["en-US"], said


def test_settings_date_order_wins_over_the_browsers():
    recognise.note_locale("en-US")
    recognise.configure_date_order("day")
    assert SAID["stats"]() == "since 21 May 2026"


def test_a_phrase_said_month_first_is_read_back_to_the_same_days():
    """The words under a figure are asked again when it is pressed."""
    now = datetime(2026, 12, 23, 10)
    for first, last in ((DAY, TODAY), (DAY, DAY + timedelta(days=11)), (DAY, DAY), (date(2024, 5, 21), date(2025, 6, 2))):
        read = []
        for locale in ("en-GB", "en-US"):
            recognise.note_locale(locale)
            said = stats_period.words(stats_period.of_days(first, last, TODAY), TODAY)
            read.append([(s.kind, s.value) for s in recognise.recognise(f"how many notes did I write {said}", now=now, tense="past")])
        assert read[0] and read[0] == read[1], said


def test_a_range_moves_as_one():
    recognise.note_locale("en-US")
    span = stats_period.of_days(DAY, DAY + timedelta(days=2), TODAY)
    assert stats_period.span_words(span, TODAY) == "Thu May 21 to Sat 23"


@pytest.mark.parametrize("header, expected", [("en-US,en;q=0.9", "May 21"), ("en-GB,en;q=0.9", "21 May"), ("", "21 May"), ("*", "21 May")])
def test_every_page_is_answered_in_its_browsers_order(client, session, header, expected):
    session.add(Entry(content="The first note", created_at=datetime(2024, 5, 21, 12)))
    session.commit()
    body = client.get("/statistics", params={"period": "all"}, headers={"Accept-Language": header} if header else {}).text
    assert f"Since {expected}" in body, body[:400]


def test_the_header_lasts_one_request(client):
    client.get("/statistics", headers={"Accept-Language": "en-US"})
    assert recognise._reads_month_first(None) is False
