"""The currency table, split out of `utilities` so that module stays under its size cap (L624). `utilities`
re-exports the names it answers with.

Three layers, each rate with the day it is from: the built-in table, the European Central Bank's rates over it
(`currency_update`, only on a press; the owner, 2026-12-22, superseding decision 43), and a person's own over both."""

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
#: What Settings, Search and index saved (L519), kept as this preference:
#: `{"date": "2026-12-22", "rates": {"EUR": 0.9, "GBP": 0.75}, "dates":
#: {"EUR": "2026-10-01"}, "bank": {"date": "2026-12-21", "rates": {"JPY":
#: 144.0}}}`. A code named in `dates` is from that day and any other from
#: `date`, which is all a table saved before 2026-12-22 has. A code in neither
#: `rates` nor `bank` is the built-in rate with the built-in date; USD stays 1.
RATES_PREFERENCE = "currency_rates"

#: Rates of one layer, each with the day it is from.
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


def bank_rates(saved: object) -> Own:
    """The European Central Bank's rates in `saved`, all from the one day of its file."""
    bank = saved.get("bank") if isinstance(saved, dict) else None
    if not isinstance(bank, dict) or not isinstance(bank.get("rates"), dict):
        return {}
    when = _day(bank.get("date"))
    read = {code: _rate(value) for code, value in bank["rates"].items() if code in RATES and code != "USD"}
    return {code: (rate, when) for code, rate in read.items() if rate} if when else {}


def own_rates(saved: object) -> Own:
    """The rates in `saved` that are a person's own, on a day that can be read. The built-in number is not one,
    unless it was typed over the bank's."""
    if not isinstance(saved, dict) or not isinstance(saved.get("rates"), dict):
        return {}
    bank = bank_rates(saved)
    dates = saved.get("dates") if isinstance(saved.get("dates"), dict) else {}
    own: Own = {}
    for raw, value in saved["rates"].items():
        code = str(raw).strip().upper()
        rate, when = _rate(value), _day(dates.get(raw)) or _day(saved.get("date"))
        #: Only codes the recogniser can name: a rate for any other could never be asked for.
        if code in RATES and code != "USD" and rate and when and (code in bank or rate != RATES[code]):
            own[code] = (rate, when)
    return own


def table_of(own: Own, bank: Own | None = None) -> dict:
    """The two layers as the preference stores them; {} when both are empty."""
    table: dict = {}
    if own:
        newest = max(when for _rate_, when in own.values())
        table = {"date": newest.isoformat(), "rates": {code: rate for code, (rate, _when) in own.items()}}
        if older := {code: when.isoformat() for code, (_rate_, when) in own.items() if when != newest}:
            table["dates"] = older
    if bank:
        table["bank"] = {"date": max(when for _rate_, when in bank.values()).isoformat(), "rates": {code: rate for code, (rate, _when) in bank.items()}}
    return table


def cleaned(saved: object) -> dict:
    """`saved` with what cannot be used left out: the only form a table is stored in."""
    return table_of(own_rates(saved), bank_rates(saved))


def changed(before: Own, given: dict[str, float], when: date, bank: Own | None = None) -> Own:
    """The person's rates after the form sent `given`, over what they had `before`. A line that is the rate under
    it (the bank's, or the built-in one) is not theirs; a rate that did not change keeps the day it had, and one
    that did is from `when`. A new day with no rate changed is the person saying their own rates are from that
    day; it never dates a rate that is not theirs."""
    under = {**RATES, **{code: rate for code, (rate, _day_) in (bank or {}).items()}}
    own = {
        code: (rate, when)
        for code, rate in given.items()
        if code != "USD" and (rate != under[code] or (code in before and before[code][0] == rate))
    }
    if {code: rate for code, (rate, _day_) in own.items()} == {code: rate for code, (rate, _day_) in before.items()}:
        return own
    return {code: before[code] if code in before and before[code][0] == rate else (rate, day) for code, (rate, day) in own.items()}


def saved_rates(saved: object) -> tuple[dict[str, float], date]:
    """The table to answer with: what was saved over the built-in one, and the
    newest day in it (`source_said` has the day of each rate)."""
    held = {**bank_rates(saved), **own_rates(saved)}
    if not held:
        return RATES, RATES_DATE
    return {**RATES, **{code: rate for code, (rate, _when) in held.items()}}, max(when for _rate_, when in held.values())


#: The person's own rates and the bank's in use, laid over the built-in ones.
#: Set by `configure_rates` when the notebook opens and whenever the table is
#: saved, updated or reset.
_OWN: Own = {}
_BANK: Own = {}


def configure_rates(saved: dict | None) -> None:
    """Take the `currency_rates` preference; anything unusable is the built-in table."""
    global _OWN, _BANK  # noqa: PLW0603
    _OWN, _BANK = own_rates(saved), bank_rates(saved)


def current_own() -> Own:
    """The rates in use that a person set, each with its day."""
    return _OWN


def current_bank() -> Own:
    """The European Central Bank's rates held, those under a person's own included."""
    return _BANK


def current_rates() -> tuple[dict[str, float], date]:
    """The table an answer reads, and its newest day."""
    return saved_rates(table_of(_OWN, _BANK))


_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def said_day(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


BANK_NAME = "European Central Bank"


def _source(code: str) -> tuple[str, date]:
    """Whose rate `code` is, as an answer says it, and its day."""
    for whose, held in (("your", _OWN), (f"the {BANK_NAME}'s", _BANK)):
        if code in held:
            return whose, held[code][1]
    return "the built-in", RATES_DATE


def source_said(src: str, target: str) -> str:
    """Where the rates of one conversion come from: "the built-in rates from 1
    June 2025", "your rate from 1 October 2026", or each of the two when they
    differ. The dollar is what the others are counted in, so it has no source."""
    found = {code: _source(code) for code in (src, target) if code != "USD"}
    if len(set(found.values())) > 1:
        return " and ".join(f"{whose} {code} rate from {said_day(day)}" for code, (whose, day) in found.items())
    whose, day = next(iter(found.values()), ("the built-in", RATES_DATE))
    return f"{whose} {'rate' if whose == 'your' and len(found) == 1 else 'rates'} from {said_day(day)}"
