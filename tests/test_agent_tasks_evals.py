"""The agent's fixed set of jobs (`tests/eval/agent_tasks.py`), run by a real model and judged by code.

    TESSELLATE_EVALS_URL=... TESSELLATE_EVALS_MODEL=... pytest -m evals -s tests/test_agent_tasks_evals.py

The numbers are printed, and written as JSON to TESSELLATE_EVALS_OUT when it is set, so a change to the harness is kept
or dropped on them. The tests at the end need no model: they hold the judge itself to account.
"""

from __future__ import annotations

import json
import os
import time

import pytest

from tests.eval.agent_tasks import NOTES, TASKS, Turn, table
from tests.test_harness_evals import EVALS_MODEL, needs_a_model, notebook  # noqa: F401  # the fixture


@pytest.fixture(autouse=True)
def _only_our_notes(monkeypatch):
    """Runs before `notebook`, whose own notes would sit beside ours twice over and make every "which one" a fair question."""
    monkeypatch.setattr("tests.test_harness_evals.NOTES", [])


def _add_notes(client) -> dict[str, int]:
    from tessellate.core import deps
    from tessellate.entry import manager

    with deps.get_db().session() as session:
        return {name: manager.create_entry(session, text, "Misc", []).id for name, text in NOTES.items()}


@pytest.mark.evals
@needs_a_model
def test_the_jobs(notebook):  # noqa: F811
    ids = _add_notes(notebook)
    rows = []
    wanted = os.environ.get("TESSELLATE_EVALS_ONLY", "")
    for task in TASKS:
        if wanted and wanted not in task.kind:
            continue
        started, first, events = time.monotonic(), 0.0, []
        with notebook.stream("POST", "/chat/stream", json={"question": task.ask, "use_tools": True}) as reply:
            for line in reply.iter_lines():
                if not line:
                    continue
                events.append(json.loads(line))
                if not first and events[-1].get("type") == "answer":
                    first = time.monotonic() - started
        turn = Turn.read(events, ids)
        rows.append({
            "kind": task.kind, "ask": task.ask, "passed": bool(task.passed(turn)), "calls": len(turn.calls), "wasted": turn.wasted,
            "tokens": turn.tokens, "first_s": round(first, 1), "total_s": round(time.monotonic() - started, 1),
            "tools": [c["tool"] for c in turn.calls], "cards": [c.get("name") or c.get("label") for c in turn.cards], "answer": turn.answer[:400],
        })
        print(" ", json.dumps(rows[-1]), flush=True)
    print("\nAGENT JOBS", EVALS_MODEL.rsplit("/", 1)[-1], table(rows))
    if out := os.environ.get("TESSELLATE_EVALS_OUT"):
        with open(out, "a") as held:
            held.writelines(json.dumps(row) + "\n" for row in rows)
    assert all(row["answer"].strip() or row["cards"] for row in rows), "a turn ended with neither words nor a card"


IDS = {name: number for number, name in enumerate(NOTES, start=1)}


def _judged(ask: str, *events: dict) -> bool:
    return bool(next(t for t in TASKS if t.ask.startswith(ask)).passed(Turn.read(list(events), IDS)))


def test_the_judge_wants_the_right_note_and_no_other():
    card = {"type": "confirm", "name": "delete_note", "label": "Delete", "arguments": {"note_id": IDS["plumber"]}}
    assert _judged("Delete the plumber", card)
    assert not _judged("Delete the plumber", {**card, "arguments": {"note_id": IDS["dentist"]}})
    assert not _judged("Delete the plumber", card, {**card, "arguments": {"note_ids": [IDS["dentist"]]}})
    assert not _judged("Delete the plumber", {"type": "answer", "delta": "I deleted the plumber note."})


def test_the_judge_reads_the_last_text_and_counts_waste():
    call = {"type": "tool", "tool": "search_notes", "arguments": {"query": "x"}, "ok": True}
    turn = Turn.read([call, call, {**call, "arguments": {}, "ok": False}, {"type": "answer", "delta": "a"}, {"type": "answer_final", "text": "7am"}], IDS)
    assert (turn.answer, len(turn.calls), turn.wasted) == ("7am", 3, 2)


def test_every_job_fails_on_a_turn_that_did_nothing():
    assert len(TASKS) >= 15 and len({t.kind for t in TASKS}) >= 6
    assert not any(t.passed(Turn.read([], IDS)) for t in TASKS)
