"""`/utilities`: the calculator's calls (`work`, `units`, `rates`) and Follow along's reading of a note's `steps`.

The calculator (INBOX 1300 C06: "an interactive calculator popup that is
accessible and also link it to the /calc command as well as other unit
conversions").

The calculator works out through the chat's own `calculate` tool, which reads
through `ai/utilities.answer` and `ai/arithmetic`, so a sum typed in the popup
and the same sum asked in the chat cannot disagree. The units are the
recogniser's table, grouped by what they measure, and the dated currency table.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai.tools.tool_read import _calculate
from tessellate.core import egress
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


# --- the steps of a note (Follow along) ----------------------------------------

#: The most steps or listed things, and the longest of each, one page of steps is read for; `follow-along.js` cuts to
#: the same. `text` is the whole note, read only for "Serves 4".
STEPS_MAX = 200
STEP_CHARS = 4000
STEPS_TEXT_CHARS = 100_000
_Line = Annotated[str, Field(max_length=STEP_CHARS)]


class StepsBody(BaseModel):
    text: str = Field("", max_length=STEPS_TEXT_CHARS)
    steps: list[_Line] = Field(max_length=STEPS_MAX)
    needs: list[_Line] = Field(default_factory=list, max_length=STEPS_MAX)
    #: How many are being served now; none, as written.
    n: int | None = Field(None, ge=1, le=99)


@router.post("/utilities/steps")
def steps_reading(body: StepsBody) -> dict:
    # A POST for the body's size only: nothing is kept or logged, as the words may be a private note's.
    from tessellate.ai import recognise_steps

    return recognise_steps.reading(body.text, body.steps, body.needs, body.n)


# --- the currency table (L519; the bank's rates, L-general-3387) ----------------


class RatesBody(BaseModel):
    #: The day the changed rates are from, said with every answer that reads one.
    date: date
    #: Units of each currency to one US dollar; codes the built-in table has.
    rates: dict[str, float] = Field(max_length=200)


class TableBody(BaseModel):
    #: A `table` this module gave: Undo and Redo put it back whole.
    table: dict = Field(max_length=10)


def _rates_out() -> dict:
    from tessellate.ai import currency_rates

    rates, newest = currency_rates.current_rates()
    own = {code: when.isoformat() for code, (_rate, when) in currency_rates.current_own().items()}
    bank = currency_rates.current_bank()
    return {
        "date": newest.isoformat(),
        "rates": rates,
        #: The day of each rate the person set, then the codes the European Central Bank's file gave (one of the
        #: person's own may be over one); every other rate is from `built_in_date`.
        "own": own,
        "bank": {"date": max(when for _rate, when in bank.values()).isoformat(), "codes": list(bank)} if bank else None,
        "built_in": not own and not bank,
        "table": currency_rates.table_of(currency_rates.current_own(), bank),
        "built_in_date": currency_rates.RATES_DATE.isoformat(),
    }


@router.get("/utilities/rates")
def get_rates() -> dict:
    return _rates_out()


@router.put("/utilities/rates")
def put_rates(body: RatesBody) -> dict:
    from tessellate.ai import currency_rates, currency_update

    unknown = sorted(code for code in body.rates if code not in currency_rates.RATES)
    if unknown:
        raise HTTPException(422, f"Not a currency this table has: {', '.join(unknown)}.")
    bad = sorted(code for code, value in body.rates.items() if not 0 < value < 1e9)
    if bad:
        raise HTTPException(422, f"A rate must be a number above 0: {', '.join(bad)}.")
    bank = currency_rates.current_bank()
    currency_update.keep(currency_rates.table_of(currency_rates.changed(currency_rates.current_own(), body.rates, body.date, bank), bank))
    return _rates_out()


@router.put("/utilities/rates/table")
def put_rates_table(body: TableBody) -> dict:
    """Undo and Redo: a table as it was, each rate with the day and the source it had."""
    from tessellate.ai import currency_update

    currency_update.keep(body.table)
    return _rates_out()


@router.post("/utilities/rates/update")
def update_rates() -> dict:
    """The Update rates button: the European Central Bank's daily rates, asked for by this press and nothing else."""
    from tessellate.ai import currency_update

    try:
        changed, message = currency_update.update()
    except egress.OfflineLockError as exc:
        raise HTTPException(409, currency_update.locked()) from exc
    except currency_update.Unavailable as exc:
        raise HTTPException(502, currency_update.SENTENCES[exc.code]) from exc
    return {**_rates_out(), "changed": changed, "message": message}


@router.delete("/utilities/rates")
def reset_rates() -> dict:
    from tessellate.ai import currency_update

    currency_update.keep({})
    return _rates_out()
