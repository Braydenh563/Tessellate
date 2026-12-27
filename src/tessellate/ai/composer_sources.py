"""The record sources the query engine still reads (L-chat-631): decisions, money and runs, which are read out of the words of the
notes. Every kind the notebook keeps as a row is the table reader's (`query_answer`, L-chat-7400)."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_decisions, composer_money_records
from tessellate.ai.composer_records import Column, Fetch, Source

C = Column


#: Every table the engine reads, most specific first: a question naming two picks the one said first.
#: Runs (L-chat-629): the rows `run_records` reads (handed in as `Fetch.runs`), so a sort, a filter, a sum or a group over runs is the
#: engine's clause; `run_query` keeps the run's own words (the fastest by pace, a count, the house lines).
def _run_rows(fetch: Fetch, _today: date) -> list[dict]:
    return fetch.runs()


RUNS = Source(
    name="runs", noun=("run", "runs"), names=re.compile(r"\bruns\b", re.I), rows=_run_rows,
    columns={"date": C("Date", ("date", "dates", "day", "when"), "date"), "distance": C("Km", ("distance", "distances", "km", "how far"), "number", "km"),
             "time": C("Time", ("time", "times", "duration"), "text"), "pace": C("Pace", ("pace", "speed"), "text"),
             "place": C("Place", ("place", "where", "route"), "text"), "note": C("Note", ("note", "notes"), "text")},
    default=("date", "distance", "time"), label="date", link="distance", measure="distance", text=("place", "note"))


SOURCES: list[Source] = [composer_decisions.SOURCE, composer_money_records.SOURCE, RUNS]
