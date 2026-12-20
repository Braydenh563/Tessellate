"""Source text: L-timeline-20, the State or region setting (Settings, General, Calendar): public holidays and the holiday
phrases in chat and search use the saved subdivision's dates from the `holidays` library; unset keeps the day most
states keep (L-timeline-19), and a region of another country or one the library lacks reads as unset. Every test fixes
the anchor day or names its own range; none reads the real clock."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from tessellate.ai import recognise, recognise_holidays
from tests._app_js import frontend_text
from tests._help_text import help_more_text

TODAY = date(2026, 11, 14)


@pytest.fixture(autouse=True)
def _no_saved_region():
    recognise_holidays.configure_holiday_region("")
    yield
    recognise_holidays.configure_holiday_region("")


def _day(phrase: str, locale: str = "en-AU") -> date | None:
    found = recognise.span(phrase, TODAY, "future", locale)
    assert found is None or found[0] == found[1], found
    return None if found is None else found[0]


@pytest.mark.parametrize(
    ("region", "phrase", "day"),
    [
        ("AU-QLD", "labour day", date(2027, 5, 3)),
        ("AU-QLD", "king's birthday", date(2027, 10, 4)),
        ("AU-WA", "king's birthday", date(2027, 9, 27)),
    ],
)
def test_a_saved_state_reads_its_own_day(region, phrase, day):
    recognise_holidays.configure_holiday_region(region)
    assert _day(phrase) == day


@pytest.mark.parametrize(("phrase", "day"), [("labour day", date(2027, 10, 4)), ("king's birthday", date(2027, 6, 14))])
def test_no_saved_state_reads_the_day_most_states_keep(phrase, day):
    assert _day(phrase) == day


@pytest.mark.parametrize("region", ["AU-XX", "NZ-AUK", "AU-", "QLD", "garbage"])
def test_a_stale_or_unknown_region_reads_as_unset(region):
    recognise_holidays.configure_holiday_region(region)
    assert _day("labour day") == date(2027, 10, 4)
    assert _day("labour day", "en-NZ") == date(2027, 10, 25)


def test_the_calendar_functions_take_a_subdivision_and_never_raise_on_a_bad_one():
    assert recognise_holidays.holiday_day("labour day", 2027, "AU", subdiv="QLD") == date(2027, 5, 3)
    assert recognise_holidays.holiday_day("labour day", 2027, "AU", subdiv="XX") == date(2027, 10, 4)
    may = dict(recognise_holidays.public_holidays("AU", date(2027, 5, 1), date(2027, 5, 31), subdiv="QLD"))
    assert may.get(date(2027, 5, 3)) == "Labour Day"
    assert date(2027, 5, 3) not in dict(recognise_holidays.public_holidays("AU", date(2027, 5, 1), date(2027, 5, 31)))
    assert recognise_holidays.public_holidays("AU", date(2027, 5, 1), date(2027, 5, 31), subdiv="XX") == (
        recognise_holidays.public_holidays("AU", date(2027, 5, 1), date(2027, 5, 31))
    )


def _may(client, locale: str = "en-AU") -> dict:
    body = client.get("/timeline/holidays", params={"start": "2027-05-01", "end": "2027-05-31", "locale": locale}).json()
    return {h["day"]: h["name"] for h in body["holidays"]}


def test_the_route_and_chat_read_the_saved_setting(client):
    assert "2027-05-03" not in _may(client)
    saved = client.put("/preferences", json={"holiday_region": "AU-QLD"})
    assert saved.status_code == 200
    read = client.get("/preferences").json()
    assert read["holiday_region"] == "AU-QLD"
    assert _may(client)["2027-05-03"] == "Labour Day"
    assert _day("labour day") == date(2027, 5, 3)
    #: Another country's locale: the Queensland pick is stale there, so that country's own holidays.
    october = client.get("/timeline/holidays", params={"start": "2027-10-01", "end": "2027-10-31", "locale": "en-NZ"}).json()
    assert october["holidays"] == [{"day": "2027-10-25", "name": "Labour Day"}]
    cleared = client.put("/preferences", json={"holiday_region": ""})
    assert cleared.status_code == 200
    assert "2027-05-03" not in _may(client)
    assert _day("labour day") == date(2027, 10, 4)


def test_a_malformed_region_is_refused(client):
    refused = client.put("/preferences", json={"holiday_region": "<b>x</b>"})
    assert refused.status_code == 422


def test_the_regions_route_lists_the_locales_states(client):
    body = client.get("/timeline/holidays/regions", params={"locale": "en-AU"}).json()
    assert body["country"] == "AU"
    assert {"value": "AU-QLD", "name": "Queensland"} in body["regions"]
    assert {"value": "AU-WA", "name": "Western Australia"} in body["regions"]
    names = [r["name"] for r in body["regions"]]
    assert names == sorted(names, key=str.casefold)
    for locale in ("en", "is-IS", "en-ZZ"):
        none = client.get("/timeline/holidays/regions", params={"locale": locale}).json()
        assert none["regions"] == [], locale


def test_settings_offers_the_choice_with_its_help():
    html = (Path(__file__).resolve().parents[1] / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert 'id="pref-holiday-region"' in html and '<option value="">Most states (default)</option>' in html
    assert 'data-help-for="holiday-region-help"' in html and 'id="holiday-region-help"' in html
    js = frontend_text("settings-prefs.js")
    assert "/timeline/holidays/regions?locale=" in js and 'setPreference("holiday_region"' in js
    assert '{ key: "holiday_region", id: "pref-holiday-region" }' in frontend_text("settings-rows.js")
    assert "State or region" in help_more_text()


def test_the_regions_route_is_empty_not_a_500_without_the_holidays_package(client, monkeypatch):
    """L-ui-modernisation-503: a missing data package answers an empty, labelled list."""

    def _missing(country):
        raise ImportError("holidays")

    monkeypatch.setattr(recognise_holidays, "holiday_regions", _missing)
    res = client.get("/timeline/holidays/regions", params={"locale": "en-AU"})
    assert res.status_code == 200 and res.json()["regions"] == [] and res.json()["unavailable"] is True
