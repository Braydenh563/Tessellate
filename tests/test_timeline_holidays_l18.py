"""L-timeline-18: public holidays marked on the Timeline calendar and its agenda, from the locale's own country.
The route reads days given in the request, so no test reads the real clock."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_route_lists_the_locales_public_holidays_in_a_range(client):
    body = client.get("/timeline/holidays", params={"start": "2026-10-01", "end": "2026-10-31", "locale": "en-NZ"}).json()
    assert {"day": "2026-10-26", "name": "Labour Day"} in body["holidays"]
    assert all("2026-10-01" <= h["day"] <= "2026-10-31" for h in body["holidays"])
    assert body["country"] == "NZ"


def test_a_range_over_a_year_end_reads_both_years(client):
    body = client.get("/timeline/holidays", params={"start": "2026-12-20", "end": "2027-01-05", "locale": "en-GB"}).json()
    days = {h["day"] for h in body["holidays"]}
    assert {"2026-12-25", "2026-12-28", "2027-01-01"} <= days


def test_no_region_and_an_unknown_one_give_no_holidays(client):
    assert client.get("/timeline/holidays", params={"start": "2026-12-01", "end": "2026-12-31", "locale": "en"}).json()["holidays"] == []
    assert client.get("/timeline/holidays", params={"start": "2026-12-01", "end": "2026-12-31", "locale": "en-ZZ"}).json()["holidays"] == []


def test_a_bad_or_too_long_range_is_refused(client):
    assert client.get("/timeline/holidays", params={"start": "x", "end": "2026-12-31", "locale": "en-GB"}).status_code == 422
    assert client.get("/timeline/holidays", params={"start": "2026-01-01", "end": "2030-12-31", "locale": "en-GB"}).status_code == 422


def test_the_calendar_asks_for_and_marks_the_holidays():
    js = frontend_text("timeline-calendar.js")
    assert "timeline-cal-holidays.js" in js and "timelineHolidays.mark" in js
    late = frontend_text("timeline-cal-holidays.js")
    assert "/timeline/holidays?" in late and "navigator.language" in late
    assert "timeline-cal-holiday" in late


def test_a_missing_holidays_package_is_no_holidays_not_a_500(client, monkeypatch):
    """L-ui-modernisation-423: the calendar logged a 500 on every open when the package was missing."""
    import builtins

    real = builtins.__import__

    def no_holidays(name, *a, **k):
        if name == "holidays":
            raise ModuleNotFoundError("No module named 'holidays'")
        return real(name, *a, **k)

    from tessellate.ai import recognise_holidays

    if hasattr(recognise_holidays._book, "cache_clear"):
        recognise_holidays._book.cache_clear()
    monkeypatch.setattr(builtins, "__import__", no_holidays)
    reply = client.get("/timeline/holidays", params={"start": "2026-10-01", "end": "2026-10-31", "locale": "en-NZ"})
    assert reply.status_code == 200
    assert reply.json()["holidays"] == [] and reply.json()["unavailable"] is True


def test_a_missing_holidays_package_is_no_regions_not_a_500(client, monkeypatch):
    """L-general-648: the regions route 500ed where its sibling `/holidays` answered `unavailable`; Settings reads either."""
    import builtins

    real = builtins.__import__

    def no_holidays(name, *a, **k):
        if name == "holidays":
            raise ModuleNotFoundError("No module named 'holidays'")
        return real(name, *a, **k)

    from tessellate.ai import recognise_holidays

    if hasattr(recognise_holidays._book, "cache_clear"):
        recognise_holidays._book.cache_clear()
    monkeypatch.setattr(builtins, "__import__", no_holidays)
    reply = client.get("/timeline/holidays/regions", params={"locale": "en-NZ"})
    assert reply.status_code == 200
    assert reply.json()["regions"] == [] and reply.json()["unavailable"] is True
    sibling = client.get("/timeline/holidays", params={"start": "2026-10-01", "end": "2026-10-31", "locale": "en-NZ"})
    assert sibling.json()["unavailable"] is True
