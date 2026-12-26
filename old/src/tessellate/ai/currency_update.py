"""Update rates: the European Central Bank's daily reference rates, fetched when a person presses and at no
other time (the owner, 2026-12-22, superseding CHAT_PLAN decision 43's "never fetched").

- Nothing here runs at start, on a timer or from a read; the Offline lock refuses it.
- The file is asked for with nothing about the notebook, and read with a size limit, a time limit and the
  reader that refuses document types and entities (`core.safe_xml.parse_xml_document`).
- Only currencies the app names, and numbers near what it holds, are taken. A file that is not the one expected
  changes nothing.
- The rates go under the ones a person typed, which stay in use until the person drops them.
"""

from __future__ import annotations

import logging
import math
import re
from datetime import date, timedelta

from tessellate.ai import currency_rates
from tessellate.core import clock, deps, egress, extra_downloads

logger = logging.getLogger("tessellate.rates")

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
#: The file is about 2 KB; anything much longer is not it.
LIMIT = 32 * 1024
SECONDS = 12
#: What the lock and the privacy receipt call it.
WHAT = "updating the exchange rates"

#: What each refusal says: a fixed sentence by its code, never the error's own words.
SENTENCES = {
    "unreachable": f"Couldn't reach the {currency_rates.BANK_NAME}, so your rates are unchanged. Check the connection and try again.",
    "changed": f"The {currency_rates.BANK_NAME}'s file could not be read as rates, so your rates are unchanged.",
}

#: A plain decimal, as the bank writes them: no sign, exponent, "inf" or other alphabet's digits.
_NUMBER = re.compile(r"[0-9]{1,7}(?:\.[0-9]{1,8})?")
#: How far a rate may be from the built-in one, either way: past this it is a slip in the file, not a market.
_MOST_TIMES = 20


class Unavailable(Exception):
    """No rates were taken; `code` names the sentence in `SENTENCES`."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _number(said: str | None) -> float | None:
    value = float(said) if said and _NUMBER.fullmatch(said) else 0.0
    return value if value > 0 else None


def _near(code: str, rate: float) -> bool:
    held = currency_rates.RATES[code]
    return held / _MOST_TIMES <= rate <= held * _MOST_TIMES


def _rounded(rate: float) -> float:
    """To six figures, as many as the bank gives."""
    return round(rate, 5 - math.floor(math.log10(rate)))


def _dated_table(raw: bytes) -> tuple[date, dict[str, float]]:
    """The file's one day, and its sane numbers, each per euro."""
    from fastapi import HTTPException

    from tessellate.core.safe_xml import parse_xml_document

    try:
        root = parse_xml_document(raw.decode("utf-8"), "Exchange rates")
        days = [cube for cube in root.iter() if str(cube.tag).endswith("}Cube") and cube.get("time") is not None]
        if len(days) != 1:
            raise Unavailable("changed")
        day = date.fromisoformat(days[0].get("time"))
    except (HTTPException, ValueError) as exc:
        raise Unavailable("changed") from exc
    #: A day ahead is another time zone's today; older than the built-in table would be a step back.
    if not currency_rates.RATES_DATE <= day <= clock.today() + timedelta(days=1):
        raise Unavailable("changed")
    given = {cube.get("currency", ""): _number(cube.get("rate")) for cube in days[0]}
    return day, {code: rate for code, rate in given.items() if rate}


def read_file(raw: bytes) -> currency_rates.Own:
    """The rates in the bank's file, turned from "per euro" to "per dollar", each with the file's day.
    `Unavailable("changed")` when it is not that file."""
    day, per_euro = _dated_table(raw)
    dollar = per_euro.get("USD")
    if not dollar or not _near("EUR", 1 / dollar):
        raise Unavailable("changed")
    known = {**per_euro, "EUR": 1.0}
    wanted = [code for code in currency_rates.RATES if code != "USD"]
    found = {code: _rounded(known[code] / dollar) for code in wanted if code in known}
    taken = {code: (rate, day) for code, rate in found.items() if _near(code, rate)}
    if len(taken) * 2 < len(wanted):
        raise Unavailable("changed")
    return taken


def locked() -> str:
    """The Offline lock's sentence while it is on, else ""."""
    return f"Offline lock is on: {WHAT} needs the internet. Turn it off in Settings, Privacy." if egress.offline_lock() else ""


def fetch() -> currency_rates.Own:
    egress.refuse_if_locked(WHAT)
    try:
        raw = extra_downloads.read_small(URL, LIMIT, WHAT, seconds=SECONDS)
    except ValueError as exc:
        logger.warning("the bank's file is longer than expected")
        raise Unavailable("changed") from exc
    except OSError as exc:
        egress.refuse_if_locked(WHAT)  # turned on while the file was on its way
        logger.warning("the bank's file could not be fetched: %s", exc)
        raise Unavailable("unreachable") from exc
    try:
        return read_file(raw)
    except Unavailable:
        logger.warning("the bank's file is not the one expected (%d bytes)", len(raw))
        raise


def keep(table: object) -> None:
    """Save `table` as the rates in use; one with nothing usable in it is the built-in table."""
    config, saved = deps.get_config(), currency_rates.cleaned(table)
    if saved:
        config.set_preference(currency_rates.RATES_PREFERENCE, saved)
    else:
        config.unset_preference(currency_rates.RATES_PREFERENCE)
    currency_rates.configure_rates(saved)


def _said(bank: currency_rates.Own, day: str) -> str:
    parts = [f"The exchange rates are now the {currency_rates.BANK_NAME}'s from {day}."]
    own = currency_rates.current_own()
    if own:
        parts.append(f"Yours stay as you typed them: {', '.join(own)}.")
    left = [code for code in currency_rates.RATES if code != "USD" and code not in bank and code not in own]
    if left:
        parts.append(f"Not in the bank's list, so still built-in: {', '.join(left)}.")
    return " ".join(parts)


def update() -> tuple[bool, str]:
    """Fetch and keep the bank's rates: whether anything changed, and the sentence that says so.
    Raises `egress.OfflineLockError` under the lock and `Unavailable` when no rates were taken."""
    bank = fetch()
    day = currency_rates.said_day(max(when for _rate, when in bank.values()))
    if bank == currency_rates.current_bank():
        return False, f"These are already the {currency_rates.BANK_NAME}'s newest rates, from {day}."
    keep(currency_rates.table_of(currency_rates.current_own(), bank))
    return True, _said(bank, day)
