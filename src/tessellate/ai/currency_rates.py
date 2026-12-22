"""The currency table (decision 43: a dated table, never fetched), split out of
`utilities` so that module stays under its size cap (L624). `utilities`
re-exports the names it answers with."""

from __future__ import annotations

from datetime import date

#: Units of each currency to one US dollar: approximate mid-market rates, set
#: by hand on `RATES_DATE` and said with every answer. A person who needs
#: today's rate knows from the date that this is not it.
RATES_DATE = date(2025, 6, 1)
RATES: dict[str, float] = {
    "USD": 1.0, "EUR": 0.88, "GBP": 0.74, "JPY": 144.0, "AUD": 1.55, "CAD": 1.37, "NZD": 1.67, "CHF": 0.82,
    "CNY": 7.19, "INR": 85.5, "SEK": 9.6, "NOK": 10.1, "DKK": 6.56, "SGD": 1.29, "HKD": 7.85, "MXN": 19.2,
    "BRL": 5.6, "ZAR": 17.9, "KRW": 1370.0, "PLN": 3.75,
}
#: What the reader set in Settings, Search and index (decision 43, L519), kept
#: as this preference: `{"date": "2026-12-22", "rates": {"EUR": 0.9, "GBP":
#: 0.75}, "dates": {"EUR": "2026-10-01"}}`. A code named in `dates` is from
#: that day and any other from `date`, which is all a table saved before
#: 2026-12-22 has. A code left out, or given the built-in number, is the
#: built-in rate with the built-in date; USD stays 1.
RATES_PREFERENCE = "currency_rates"

#: Each rate a person set, with the day it is from.
Own = dict[str, tuple[float, date]]


def _day(value: object) -> date | None:
    try:
        return date.fromisoformat(str(value or ""))
    except ValueError:
        return None


def _rate(value: object) -> float | None:
    try:
        number = float(value)  # type: ignore[arg-type]
    #: OverflowError: an integer too long for a float.
    except (TypeError, ValueError, OverflowError):
        return None
    return number if 0 < number < 1e9 else None


def own_rates(saved: object) -> Own:
    """The rates in `saved` that are a person's own: a number that is not the built-in one, on a day that can be read."""
    if not isinstance(saved, dict) or not isinstance(saved.get("rates"), dict):
        return {}
    dates = saved.get("dates") if isinstance(saved.get("dates"), dict) else {}
    own: Own = {}
    for raw, value in saved["rates"].items():
        code = str(raw).strip().upper()
        rate, when = _rate(value), _day(dates.get(raw)) or _day(saved.get("date"))
        #: Only codes the recogniser can name: a rate for any other could never be asked for.
        if code in RATES and code != "USD" and rate and when and rate != RATES[code]:
            own[code] = (rate, when)
    return own


def table_of(own: Own) -> dict:
    """`own` as the preference stores it; {} when nothing in it is the person's."""
    if not own:
        return {}
    newest = max(when for _rate_, when in own.values())
    older = {code: when.isoformat() for code, (_rate_, when) in own.items() if when != newest}
    table = {"date": newest.isoformat(), "rates": {code: rate for code, (rate, _when) in own.items()}}
    return {**table, "dates": older} if older else table


def changed(before: Own, given: dict[str, float], when: date, dates: dict[str, date] | None = None) -> Own:
    """`given` as the form sent it, over what was saved `before`: a rate that did
    not change keeps the day it had, and one that did is from `when`. A new day
    with no rate changed is the person saying their own rates are from that
    day; it never dates a built-in rate. `dates` puts days back as they were (Undo)."""
    own = own_rates({"date": when.isoformat(), "rates": given})
    if dates:
        return {code: (rate, dates.get(code, day)) for code, (rate, day) in own.items()}
    if {code: rate for code, (rate, _day_) in own.items()} == {code: rate for code, (rate, _day_) in before.items()}:
        return own
    return {code: before[code] if code in before and before[code][0] == rate else (rate, day) for code, (rate, day) in own.items()}


def saved_rates(saved: object) -> tuple[dict[str, float], date]:
    """The table to answer with: what was saved over the built-in one, and the
    newest day in it (`source_said` has the day of each rate)."""
    own = own_rates(saved)
    if not own:
        return RATES, RATES_DATE
    return {**RATES, **{code: rate for code, (rate, _when) in own.items()}}, max(when for _rate_, when in own.values())


#: The person's own rates in use, laid over the built-in ones. Set by
#: `configure_rates` when the notebook opens and whenever the table is saved
#: or reset.
_OWN: Own = {}


def configure_rates(saved: dict | None) -> None:
    """Take the `currency_rates` preference; anything unusable is the built-in table."""
    global _OWN  # noqa: PLW0603
    _OWN = own_rates(saved)


def current_own() -> Own:
    """The rates in use that a person set, each with its day."""
    return _OWN


def current_rates() -> tuple[dict[str, float], date]:
    """The table an answer reads, and its newest day."""
    return saved_rates(table_of(_OWN))


_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _said_day(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def source_said(src: str, target: str) -> str:
    """Where the rates of one conversion come from: "the built-in rates from 1
    June 2025", "your rate from 1 October 2026", or each of the two when they
    differ. The dollar is what the others are counted in, so it has no source."""
    codes = [code for code in dict.fromkeys((src, target)) if code != "USD"]
    days = {code: _OWN[code][1] if code in _OWN else None for code in codes}
    if len(set(days.values())) > 1:
        return " and ".join(
            f"your {code} rate from {_said_day(day)}" if day else f"the built-in {code} rate from {_said_day(RATES_DATE)}"
            for code, day in days.items()
        )
    day = next(iter(days.values()), None)
    if day is None:
        return f"the built-in rates from {_said_day(RATES_DATE)}"
    return f"your {'rates' if len(codes) > 1 else 'rate'} from {_said_day(day)}"
