"""When a reminder rings (L-general-4740): a default time, a snooze length and quiet hours,
each one setting, read by every place that needs it on the server and on the page."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, time, timedelta
from types import SimpleNamespace

import pytest

from tessellate.core import deps, reminder_notifier as rn, ring_times
from tests._app_js import frontend_text
from tests._clock import SUITE_NOW, pin_clock
from tests.test_clock_panel_1551 import NODE, needs_node

NIGHT = "22:00-07:00"


def _at(text: str) -> datetime:
    return datetime.fromisoformat(text)


@pytest.mark.parametrize(
    ("quiet", "now", "end"),
    [
        (NIGHT, "2026-12-22T21:59", None),
        (NIGHT, "2026-12-22T22:00", "2026-12-23T07:00"),
        (NIGHT, "2026-12-23T02:30", "2026-12-23T07:00"),
        (NIGHT, "2026-12-23T06:59", "2026-12-23T07:00"),
        (NIGHT, "2026-12-23T07:00", None),
        ("13:00-14:30", "2026-12-22T13:10", "2026-12-22T14:30"),
        ("13:00-14:30", "2026-12-22T22:00", None),
        ("09:00-09:00", "2026-12-22T09:00", None),
        ("", "2026-12-22T23:00", None),
    ],
)
def test_quiet_hours_end_when_they_say(quiet, now, end):
    assert ring_times.end_of_quiet(quiet, _at(now)) == (_at(end) if end else None)


def _reminder(id_, due, **more):
    return SimpleNamespace(**{"id": id_, "text": "Dentist", "due_at": _at(due), "done": False, "alert_minutes": None, "kind": "reminder", **more})


def test_a_reminder_due_in_quiet_hours_waits_for_their_end_and_an_alarm_rings():
    now, end = _at("2026-12-23T02:00"), _at("2026-12-23T07:00")
    rows = [_reminder(1, "2026-12-23T01:00"), _reminder(2, "2026-12-23T01:30", kind="alarm", text="Up"), _reminder(3, "2026-12-23T01:40", text="Alarm")]
    fresh, upcoming = rn.due_now(rows, set(), now, quiet_until=end)
    assert [d.reminder_id for d in fresh] == [2, 3] and upcoming == end
    fired = {d.key for d in fresh}
    later, _ = rn.due_now(rows, fired, end)
    assert [d.reminder_id for d in later] == [1], "held, never dropped"


def test_the_notifier_holds_and_lets_go_by_the_settings(client, tmp_path, monkeypatch):
    client.put("/preferences", json={"timezone": "UTC", "quiet_hours": "20:00-09:00"})
    row = _reminder(1, "2026-12-22T20:10", workspace_id=1, entry_id=None)
    monkeypatch.setattr(rn, "_open_reminders", lambda _s: [row])
    told = []
    notifier = rn.ReminderNotifier(rn.FiredStore(tmp_path / "f.json"), "osascript", notebook_open=lambda _s: True, run=lambda *a, **k: None)
    monkeypatch.setattr(notifier, "announce", told.extend)
    notifier.tick(_at("2026-12-22T20:10"))
    notifier.tick(_at("2026-12-23T08:59"))
    assert told == []
    notifier.tick(_at("2026-12-23T09:00"))
    assert [d.reminder_id for d in told] == [1], "thirteen hours of quiet is longer than the look back, and it still rings"


def test_the_settings_are_kept_and_a_bad_one_is_refused(client):
    got = client.put("/preferences", json={"reminder_time": "08:30", "snooze_minutes": 20, "quiet_hours": NIGHT}).json()
    assert (got["reminder_time"], got["snooze_minutes"], got["quiet_hours"]) == ("08:30", 20, NIGHT)
    for bad in ({"reminder_time": "25:00"}, {"snooze_minutes": 7}, {"quiet_hours": "22:00"}):
        refused = client.put("/preferences", json=bad)
        assert refused.status_code == 422, bad


def test_every_reader_of_a_day_with_no_time_uses_the_one_setting(client):
    from tessellate.ai import forms, offers, recognise, reminder_suggest

    now = _at("2026-12-22T12:00")
    assert recognise.resolve("friday", now).time() == time(9)
    client.put("/preferences", json={"reminder_time": "08:30"})
    assert recognise.resolve("friday", now).time() == time(8, 30)
    assert recognise.resolve("friday at 5pm", now).time() == time(17)
    assert recognise.resolve("friday morning", now).time() == time(9), "a part of the day keeps its own hour"
    offered = next(o for o in offers._reminders("Call Sam on friday", recognise.recognise("Call Sam on friday", now=now, tense="future"), now, []))
    assert offered["value"]["due_at"].endswith("08:30") and offered["label"].endswith("at 08:30")
    assert reminder_suggest._read("don't forget to buy milk", now)["due_at"].time() == time(8, 30)
    week = forms.plan_week([("Paint", None)], [now.date()], "this week")
    assert next(f for f in week["form"]["fields"] if f["type"] == "time")["default"] == "08:30"


def test_snooze_on_a_notification_is_the_length_chosen(client, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    client.put("/preferences", json={"snooze_minutes": 30})
    assert ("snooze", "Snooze 30 minutes") in rn.actions()
    from tessellate.core.database import utcnow

    made = client.post("/reminders", json={"text": "Dentist", "due_at": (utcnow() + timedelta(hours=1)).isoformat()}).json()
    token = client.post(f"/reminders/{made['id']}/notification-token").json()["token"]
    acted = client.post(f"/reminders/{made['id']}/notification-act", json={"token": token, "action": "snooze"}).json()
    assert acted["ok"]
    due = next(r for r in client.get("/reminders").json() if r["id"] == made["id"])["due_at"]
    left = datetime.fromisoformat(due.replace("Z", "+00:00")).replace(tzinfo=None) - utcnow().replace(tzinfo=None)
    assert timedelta(minutes=29) < left <= timedelta(minutes=30)


def test_an_alarm_is_kept_as_one(client, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    from tessellate.core.database import utcnow

    body = {"text": "Up", "due_at": (utcnow() + timedelta(hours=1)).isoformat(), "kind": "alarm"}
    made = client.post("/reminders", json=body).json()
    assert made["kind"] == "alarm" and made["end_at"] is None
    kept = client.put(f"/reminders/{made['id']}", json={"text": "Get up"}).json()
    assert kept["kind"] == "alarm", "an edit to its words leaves it an alarm"


def test_no_place_on_the_page_says_nine_or_ten_minutes_itself():
    """One source each: `presetDate`'s own time, words and snooze."""
    names = ["quick-note", "reminder-month", "tasks-view", "ask-compose", "timeline-cal-add", "shell-reminders", "whiteboard-map-marks", "read-acts", "promises-view",
             "notifications", "clock-panel", "utility-tools", "reminder-notify", "answer-cite", "capture-card-more"]
    for name in names:
        text = frontend_text(f"js/{name}.js")
        for said in ("setHours(9, 0", "T09:00`", '|| "09:00")', "Tomorrow 9am", "Snooze 10 min", "tomorrow 9am`"):
            assert said not in text, f"{name}.js still says {said}"
    assert text  # the loop read something


@needs_node
def test_the_page_reads_quiet_hours_as_the_server_does():
    source = frontend_text("js/shell-reminders.js")
    body = source[source.index("presetDate.time = "):source.index("// --- the due time, split across two fields")]
    cases = [(NIGHT, "2026-12-22T21:59"), (NIGHT, "2026-12-22T22:00"), (NIGHT, "2026-12-23T02:30"), (NIGHT, "2026-12-23T07:00"), ("13:00-14:30", "2026-12-22T13:10"), ("09:00-09:00", "2026-12-22T09:00"), ("", "2026-12-22T23:00")]
    script = (
        "const prefsCache = {}; const clockOptions = () => ({}); const presetDate = {};\n" + body
        + "\nconst pad = (n) => String(n).padStart(2, '0');"
        + "const said = (d) => d && `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;"
        + f"console.log(JSON.stringify({json.dumps(cases)}.map(([quiet, now]) => {{ prefsCache.quiet_hours = quiet; return said(presetDate.quietEnd(new Date(now))); }})));"
    )
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    want = [ring_times.end_of_quiet(quiet, _at(now)) for quiet, now in cases]
    assert got == [w.isoformat(timespec="minutes") if w else None for w in want]


def test_nothing_is_read_from_a_config_that_is_not_there(monkeypatch):
    monkeypatch.setattr(deps, "peek_config", lambda: None)
    assert (ring_times.default_clock(), ring_times.snooze_minutes(), ring_times.quiet_until(_at("2026-12-22T23:00"))) == ("09:00", 10, None)
