"""The currency table (decision 43: a dated table, never fetched), split out of
`utilities` so that module stays under its size cap (L624). `utilities`
re-exports every name here."""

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
#: The table the reader set in Settings, Search and index (decision 43,
#: L519), kept as this preference: `{"date": "2026-10-01", "rates": {"EUR":
#: 0.9, ...}}`. A code it leaves out keeps the built-in rate; USD stays 1.
RATES_PREFERENCE = "currency_rates"


def saved_rates(saved: object) -> tuple[dict[str, float], date]:
    """The table to answer with: what was saved over the built-in one, or
    the built-in one when nothing (or nothing readable) was saved."""
    if not isinstance(saved, dict):
        return RATES, RATES_DATE
    try:
        when = date.fromisoformat(str(saved.get("date") or ""))
    except ValueError:
        return RATES, RATES_DATE
    given = saved.get("rates") if isinstance(saved.get("rates"), dict) else {}
    rates = dict(RATES)
    for code, value in given.items():
        if code in RATES and code != "USD" and isinstance(value, int | float) and 0 < value < 1e9:
            rates[code] = float(value)
    return rates, when


#: The table in use, laid over the built-in one; None is the built-in
#: table and its date. Set by `configure_rates` when the notebook opens and
#: whenever the table is saved or reset.
_SAVED: tuple[dict[str, float], date] | None = None


def configure_rates(saved: dict | None) -> None:
    """Take the `currency_rates` preference (`{"date", "rates"}`); anything unusable is the built-in table."""
    global _SAVED  # noqa: PLW0603
    got = saved_rates(saved)
    _SAVED = None if got == (RATES, RATES_DATE) else got


def current_rates() -> tuple[dict[str, float], date]:
    """The table an answer reads and the date it is said with."""
    return _SAVED or (RATES, RATES_DATE)
