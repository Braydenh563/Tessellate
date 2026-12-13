"""Source text: dashGlanceFacts is a function inside dashboard.js with no module to import, so the test cuts it out of the source to run it; the rest is run in Python.

L-chat-281: an open goal's target day is on the agenda. "What's due this week" lists it
beside the reminders, a finished goal and a goal with no day are not there, and the
Dashboard's due count (`/api/due` reading `due_summary`) counts a goal due today."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.entry import manager
from tessellate.repo import goals as goals_repo
from tests._clock import pin_clock
import tests._seed_r9_1109 as sd


def _ask(client, question):
    return sd.ask(client, question, notes_only=False, use_tools=False)

NOW = datetime(2026, 12, 5, 10, 0)


@pytest.fixture
def goals(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "# Harbor\n\nNothing dated here.")
    goals_repo.create(session, "Finish Tessellate", target_date="2026-12-09")
    goals_repo.create(session, "Learn Greek", target_date="2026-12-08")
    goals_repo.create(session, "No day goal")
    done = goals_repo.create(session, "Old finished goal", target_date="2026-12-07")
    goals_repo.update(session, done.id, done=True)
    goals_repo.create(session, "Far goal", target_date="2027-03-01")
    session.commit()
    return session


def test_due_this_week_lists_the_open_goals_with_a_day(client, goals):
    text = _ask(client, "what is due this week")["text"]
    assert "Finish Tessellate" in text and "Learn Greek" in text, text
    assert text.index("Learn Greek") < text.index("Finish Tessellate"), text
    assert "(goal" in text, text
    for left_out in ("No day goal", "Old finished goal", "Far goal"):
        assert left_out not in text, text


def test_an_overdue_goal_is_said_overdue(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "# Harbor\n\nNothing dated here.")
    goals_repo.create(session, "Past goal", target_date="2026-12-01")
    session.commit()
    text = _ask(client, "what's overdue?")["text"]
    assert "Past goal" in text, text


def test_goal_days_join_the_dashboard_due_count():
    from tessellate.ai import due_summary
    rows = [{"due_at": datetime(2026, 12, 5, 0, 0), "done": False}, {"due_at": datetime(2026, 12, 4, 0, 0), "done": False}]
    counted = due_summary.of(rows, NOW)
    assert (counted.today, counted.overdue) == (1, 1)


def test_the_dashboard_glance_counts_a_goal_day():
    """`dashGlanceFacts` folds the open goals' target days into the due count, as `composer_plan.open_goal_days` does."""
    import json, subprocess  # noqa: E401
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    src = (root / "frontend/js/dashboard.js").read_text()
    start = src.index("function dashGlanceFacts")
    end = src.index("\n}\n", start) + 3
    script = (
        "function clockOptions(){return {};}function dashMeetingWhen(){return null;}function dashContinueNote(){return null;}function nounCount(n,w){return n+w;}function noteNamePlain(){return '';}\n" + src[start:end] +
        "const now=new Date(2026,11,5,10,0);"
        "const f=dashGlanceFacts({reminders:[],goals:[{kind:'goal',title:'A',target_date:'2026-12-05'},{kind:'goal',title:'B',target_date:'2026-12-01'},"
        "{kind:'goal',title:'C',target_date:'2026-12-20'},{kind:'list',title:'D',target_date:'2026-12-05'},{kind:'goal',title:'E',target_date:'2026-12-05',done_at:'x'}],now}).find((x)=>x.id==='due');"
        "console.log(JSON.stringify({today:f.today,overdue:f.overdue,later:f.later}));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == {"today": 1, "overdue": 1, "later": 1}
