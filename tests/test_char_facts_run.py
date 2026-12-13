"""Characterisation of facts.run (complexity seed L-world-class-916): the progress lines the pass says, the row it
leaves behind, and the early outs, with the local pass (no provider, no model) and a recording progress handle."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from tessellate.ai import facts
from tessellate.core.database import Entry, NightRun

CLAIMS = "The batch size should stay at 32. Should we move to 64? The launch is on the fourth."


class _Progress:
    def __init__(self):
        self.said, self.steps = [], []

    def within(self, *a):
        pass

    def step(self, *a):
        self.steps.append(a)

    def say(self, line):
        self.said.append(line)


@pytest.fixture()
def progress(monkeypatch):
    handle = _Progress()
    monkeypatch.setattr(facts.jobruns, "current", lambda kind: handle)
    return handle


def _notes(session, n):
    for i in range(n):
        session.add(Entry(content=f"{CLAIMS} Note {i}."))
    session.commit()


def test_one_note_says_note_and_fact_in_the_singular_or_plural(app_state, session, progress):
    _notes(session, 1)
    out = facts.run(session, budget=2000)
    session.commit()
    assert progress.said[0] == "1 note to read."
    assert "Read 1 note, found 3 facts." in progress.said
    assert out["scanned"] == 1 and out["stopped_reason"] == "done" and out["paused"] is False


def test_two_notes_read_in_the_plural_and_the_row_is_closed(app_state, session, progress):
    _notes(session, 2)
    out = facts.run(session, budget=2000, trigger="nightly")
    session.commit()
    assert progress.said[0] == "2 notes to read."
    assert "Read 2 notes, found 6 facts." in progress.said
    row = session.get(NightRun, out["run_id"])
    assert (row.trigger, row.budget, row.scanned, row.derived, row.model) == ("nightly", 2000, 2, out["derived"], "local")
    assert row.finished_at is not None and row.stopped_reason == "done" and row.tokens_spent == out["tokens_spent"]
    assert out["tokens_spent"] == 2 * facts.TOKENS_PER_NOTE and out["budget"] == 2000 and out["boards"] == 0


def test_the_budget_stops_the_loop_and_says_so(app_state, session, progress):
    _notes(session, 3)
    out = facts.run(session, budget=facts.TOKENS_PER_NOTE)
    assert out["scanned"] == 1 and out["stopped_reason"] == "budget"
    assert progress.said[-1] == "Reached the token budget, so it stopped reading."
    assert not any(line.startswith("Read 1 note, found") for line in progress.said)


def test_a_stop_request_ends_between_notes(app_state, session, progress, monkeypatch):
    _notes(session, 2)
    monkeypatch.setattr(facts.jobruns, "stop_asked", {"night-shift"})
    out = facts.run(session, budget=2000)
    assert out["scanned"] == 0 and out["stopped_reason"] == "stopped"
    assert progress.said[-1] == "Stopped between notes."


def test_a_progress_line_every_25_notes(app_state, session, progress):
    _notes(session, 26)
    facts.run(session, budget=10**6)
    lines = [line for line in progress.said if line.startswith("Read 25 of")]
    assert len(lines) == 1 and lines[0].startswith("Read 25 of 26 notes, ") and "found so far." in lines[0]


def test_a_dying_pass_still_closes_its_row_with_error(app_state, session, progress, monkeypatch):
    _notes(session, 1)

    def boom(*a, **k):
        raise RuntimeError("down")

    monkeypatch.setattr(facts, "_read_note", boom)
    with pytest.raises(RuntimeError):
        facts.run(session, budget=2000)
    row = session.scalars(select(NightRun)).one()
    assert row.stopped_reason == "error" and row.finished_at is not None and row.scanned == 1
    assert row.model == "local"


def test_a_paused_runner_writes_no_row(app_state, session, progress, monkeypatch):
    monkeypatch.setattr(facts, "enabled", lambda config, name: False)
    assert facts.run(session, config=object()) == {"paused": True}
    assert not list(session.scalars(select(NightRun)))
