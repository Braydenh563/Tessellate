"""How an answer says a clock time, following Settings' `time_format` (L-chat-335)."""

from __future__ import annotations

from datetime import datetime

#: The clock the person chose: "12", "24" or "auto" (the browser's region, as the page's own times do).
_TIME_FORMAT = {"setting": "auto"}

#: Where the clock is 12 hour (CLDR's preferred time format), by region, else by a bare language.
_TWELVE_REGIONS = frozenset("AU BD CA CO EG GR HK IN JO KR MX MY NZ PH PK SA TW US AE".split())
_TWELVE_LANGUAGES = frozenset("ar bn el en hi ko ur".split())


def configure_time_format(setting: str | None) -> None:
    _TIME_FORMAT["setting"] = setting if setting in ("12", "24") else "auto"


def _twenty_four() -> bool:
    if _TIME_FORMAT["setting"] != "auto":
        return _TIME_FORMAT["setting"] == "24"
    from tessellate.ai.recognise_holidays import country_of
    from tessellate.ai.recognise_windows import _CALL_LOCALE

    locale = _CALL_LOCALE.get()
    if not locale:
        return False  # no browser to ask: the house style, "7pm"
    country = country_of(locale)
    return country not in _TWELVE_REGIONS if country else locale.split("-")[0].lower() not in _TWELVE_LANGUAGES


def clock_time(at: datetime) -> str:
    """The one way an answer says a time: "7pm" or "7:30pm" on a 12 hour clock, "19:00" on a 24 hour one."""
    if _twenty_four():
        return f"{at:%H:%M}"
    mark = "pm" if at.hour >= 12 else "am"
    return f"{at.hour % 12 or 12}{f':{at.minute:02d}' if at.minute else ''}{mark}"
