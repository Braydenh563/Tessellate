"""`GET /utilities/work` and `/utilities/units`: the calculator's two calls
(INBOX 1300 C06: "an interactive calculator popup that is accessible and also
link it to the /calc command as well as other unit conversions").

The calculator works out through the chat's own `calculate` tool, which reads
through `ai/utilities.answer` and `ai/arithmetic`, so a sum typed in the popup
and the same sum asked in the chat cannot disagree. The units are the
recogniser's table, grouped by what they measure, and the dated currency table.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai.tools.tool_read import _calculate
from tessellate.core import deps
from tessellate.core.deps import get_session

router = APIRouter(tags=["utilities"])


@router.get("/utilities/work")
def work(q: str = "", session: Session = Depends(get_session)) -> dict:
    # The tool's own handler, not `execute_tool`: the popup is not the AI, so a
    # keystroke writes no `ai_tool` audit row holding the sum (L-general-453).
    got = _calculate(session, {"question": q[:300]})
    return {key: got[key] for key in ("answer", "read_as", "note", "error") if key in got}


@router.get("/utilities/units")
def units() -> dict:
    from tessellate.ai import recognise_units, utilities

    grouped: dict[str, list[str]] = {}
    for dimension, _size, said in recognise_units.UNITS.values():
        names = grouped.setdefault(dimension, [])
        if said not in names:
            names.append(said)
    grouped = {dimension: sorted(names, key=str.lower) for dimension, names in grouped.items()}
    rates, rates_date = utilities.current_rates()
    grouped["currency"] = sorted(rates)
    #: Places whose clocks the Convert widget and the Units tab read ("09:00 London to Tokyo"); the zone database is the machine's own, so it works offline.
    grouped["timezone"] = list(utilities.CONVERT_PLACES)
    return {**grouped, "rates_date": rates_date.isoformat(), "rates": rates}


# --- the currency table (decision 43, L519) -------------------------------------


class RatesBody(BaseModel):
    #: The day the changed rates are from, said with every answer that reads one.
    date: date
    #: Units of each currency to one US dollar; codes the built-in table has.
    rates: dict[str, float] = Field(max_length=200)
    #: Undo only: the day each rate had before.
    dates: dict[str, date] = Field(default_factory=dict, max_length=200)


def _rates_out() -> dict:
    from tessellate.ai import currency_rates

    rates, newest = currency_rates.current_rates()
    own = {code: when.isoformat() for code, (_rate, when) in currency_rates.current_own().items()}
    return {
        "date": newest.isoformat(),
        "rates": rates,
        #: The day of each rate the person set; every other one is `built_in_date`.
        "own": own,
        "built_in": not own,
        "built_in_date": currency_rates.RATES_DATE.isoformat(),
    }


@router.get("/utilities/rates")
def get_rates() -> dict:
    return _rates_out()


@router.put("/utilities/rates")
def put_rates(body: RatesBody) -> dict:
    from tessellate.ai import currency_rates

    unknown = sorted(code for code in body.rates if code not in currency_rates.RATES)
    if unknown:
        raise HTTPException(422, f"Not a currency this table has: {', '.join(unknown)}.")
    bad = sorted(code for code, value in body.rates.items() if not 0 < value < 1e9)
    if bad:
        raise HTTPException(422, f"A rate must be a number above 0: {', '.join(bad)}.")
    saved = currency_rates.table_of(currency_rates.changed(currency_rates.current_own(), body.rates, body.date, body.dates))
    if not saved:
        return reset_rates()
    deps.get_config().set_preference(currency_rates.RATES_PREFERENCE, saved)
    currency_rates.configure_rates(saved)
    return _rates_out()


@router.delete("/utilities/rates")
def reset_rates() -> dict:
    from tessellate.ai import currency_rates

    deps.get_config().unset_preference(currency_rates.RATES_PREFERENCE)
    currency_rates.configure_rates(None)
    return _rates_out()
