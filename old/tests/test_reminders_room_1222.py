"""Source text: the month card and the group under a short list are app JS, which pytest cannot run; the route is run.

The Reminders page uses its room (the owner, 2026-12-22: "a lot of empty space in some pages"). Measured in a browser
with one overdue reminder and six done: 85% of the page was bare at 2000x1050, 69% now; 76% and 51% at 1440x900."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tessellate.core.database import Reminder
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "css" / "reminders-lazy.css").read_text(encoding="utf-8")


def test_newest_done_reads_the_last_ticked_first(client, session):
    """`newest` orders the done rows by when they were ticked; one ticked before that was kept falls last."""
    for text, due, ticked in (
        ("old tick", datetime(2020, 1, 9), datetime(2020, 1, 9)),
        ("last tick", datetime(2020, 1, 15), datetime(2020, 2, 1)),
        ("no stamp", datetime(2020, 1, 20), None),
    ):
        session.add(Reminder(text=text, due_at=due, done=True, done_at=ticked))
    session.commit()
    rows = client.get("/reminders", params={"only_done": True, "newest": True, "limit": 5})
    assert [r["text"] for r in rows.json()] == ["last tick", "old tick", "no stamp"]
    assert rows.headers["X-Total-Count"] == "3"
    assert [r["text"] for r in client.get("/reminders", params={"only_done": True}).json()][0] == "old tick"


def test_a_short_open_list_has_the_last_done_under_it():
    js = frontend_text("shell-reminders.js")
    assert "only_done=true&limit=${wantDone ? remindersDone.page : `${REMINDERS_SHORT}&newest=true`}" in js
    assert "!wantDone && !q && openRows.length <= REMINDERS_SHORT" in js
    assert '"Done recently"' in js


def test_the_month_is_in_the_rail_and_loads_after_the_page():
    surface = (ROOT / "frontend" / "surfaces" / "reminders.html").read_text(encoding="utf-8")
    rail = surface.index('class="reminders-rail"')
    assert rail < surface.index('id="reminder-compose"') < surface.index('id="reminder-list-card"')
    lazy = frontend_text("lazy-entries.js")
    awaited = lazy[lazy.index("LAZY_MODULES.reminders = ") :].split(";", 1)[0]
    assert "reminder-month.js" not in awaited, "the tab press waits for this list"
    assert 'ensureModule("reminderMonth")' in frontend_text("reminder-edit.js")
    month = frontend_text("reminder-month.js")
    for need in ('appState.subscribe("reminders"', "dateFieldWire.month(", "dateFieldWire.keydown(", "revealReminderMore()", "flashReminder("):
        assert need in month, need
    assert "timeline-monthpop-dow" not in month, "the month grid is date-field.js's, not a third copy"
    assert ".is-late::after" in CSS
