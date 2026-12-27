"""What still speaks of an import once it has been taken back (L-general-12100), from a blind test on a phone and a desk:
the last run, the other imports' reports, the same vault again, and a dated task's own mark."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tessellate.ai.recognise_reminders import parse_reminder_text
from tests._js_run import function, run
from tests.test_import_undo_1227 import _parts, _send, _undo

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)


def _last(client) -> dict:
    return next(job for job in client.get("/jobs/last-runs").json()["jobs"] if job["kind"] == "import")


def test_the_last_run_says_when_its_import_was_taken_back(client):
    report = _send(client)["report"]
    assert _last(client)["undone"] is False
    _undo(client, report)
    assert _last(client)["undone"] is True
    client.post(f"/import/reports/{report}/redo")
    assert _last(client)["undone"] is False


def test_the_line_of_the_last_run_says_it_too():
    said = run(function("settings.js", "jobRunLine"), 'const relativeTime = () => "just now", whenText = () => "", jobDurationWords = () => "";', """
      const ran = { ran: true, status: "ok", result: "Imported 7 notes" };
      return [jobRunLine(ran).text, jobRunLine({ ...ran, undone: true }).text];""")
    assert said == ["Last run just now · succeeded · Imported 7 notes", "Last run just now · succeeded · Imported 7 notes, undone since"]


def test_a_report_leads_to_the_other_imports_newest_first(client):
    first = _send(client)["report"]
    second = _send(client, {"Another.md": "A page of its own"})["report"]
    third = _send(client, {"Third.md": "One more page"})["report"]
    _undo(client, first)
    others = client.get(f"/import/reports/{second}").json()["others"]
    assert [(one["id"], one["undone"]) for one in others] == [(third, False), (first, True)]
    assert set(others[0]) == {"id", "label", "finished_at", "written", "undone"}


def test_a_file_the_library_has_is_not_offered_again(client):
    vault = {"Page.md": "Words of a page", "costs.csv": "a,b\n1,2\n"}
    before = client.post("/import/app?source=obsidian&dry_run=1", files=_parts(vault)).json()
    assert (before["loose"], before["loose_here"]) == (1, 0)
    _send(client, vault)
    after = client.post("/import/app?source=obsidian&dry_run=1", files=_parts(vault)).json()
    assert (after["loose"], after["loose_here"], after["loose_names"]) == (0, 1, [])


@pytest.mark.parametrize(("said", "kept"), [
    ("order timber @2031-03-04", "Order timber"),
    ("order timber (@2031-03-04)", "Order timber"),
    ("buy oil @3pm tomorrow", "Buy oil"),
    ("order timber #2031-03-04", "Order timber"),
    ("meet @Sam 2031-03-04", "Meet @Sam"),
    ("email sam@home.org 2031-03-04", "Email sam@home.org"),
])
def test_a_dates_own_mark_goes_with_the_date(said, kept):
    assert parse_reminder_text(said, NOW)["text"] == kept


def test_a_folder_of_pictures_makes_no_category_of_that_name(client):
    _send(client, {"Garden/Beds.md": "Raised beds", "pictures/one.csv": "a,b\n1,2\n", "Shed/attachments/two.csv": "c,d\n3,4\n"})
    named = {one["name"] for one in client.get("/categories").json()}
    assert {"Garden", "Shed"} <= named
    assert not named & {"pictures", "Shed/attachments"}


BELL = """
const kept = {}, prefs = { get: (k, d) => kept[k] ?? d, set: (k, v) => { kept[k] = v; return true; }, remove: (k) => { delete kept[k]; }, json: (k, d) => JSON.parse(kept[k] ?? JSON.stringify(d)) };
const NOTIFICATIONS_KEY = "n", NOTIFICATIONS_DISMISSED_KEY = "d", NOTIFICATIONS_READ_KEY = "r", MAX_NOTIFICATIONS = 50;
const storedNotifications = () => prefs.json("n", []), notificationsMuted = () => false, renderNotificationBadge = () => {};
const undone = { label: "Undo", once: true, then: { open: "report", id: "r1" } }, ended = { kind: "task", title: "Finished: Importing", key: "task:import:5", action: { open: "report", id: "r1" } };
const titles = () => storedNotifications().map((n) => n.title);
""" + "\n".join(function("status.js", name) for name in ("noticeReport", "recordNotification", "dismissedNotificationIds", "forgetNotification"))


def test_an_import_is_one_row_in_the_bell_whichever_half_comes_first():
    assert run(BELL, "", """
      recordNotification({ kind: "undo", title: "Imported 7 notes.", action: undone });
      recordNotification(ended);
      const after = titles();
      prefs.remove("n");
      recordNotification(ended);
      const dismissed = titles();
      prefs.remove("d");
      recordNotification(ended);
      recordNotification({ kind: "undo", title: "Imported 7 notes.", action: undone });
      return [after, dismissed, titles()];""") == [["Imported 7 notes."], [], ["Imported 7 notes."]]


def test_a_dismissed_finished_job_does_not_come_back_and_neither_does_a_cleared_one():
    body = """
      const job = (n) => ({ kind: "task", title: `Finished: ${n}`, key: `task:job:${n}` }), again = () => [1, 2].forEach((n) => recordNotification(job(n)));
      again();
      dismissNotification(storedNotifications()[0]);
      again();
      const one = titles();
      clearNotifications();
      again();
      const none = titles();
      await undo();
      return [one, none, titles()];"""
    assert run(BELL + function("notifications.js", "dismissNotification") + function("gesture-kit.js", "clearNotifications"), """
      let undo = null;
      const pushUndo = (label, back) => { undo = back; }, toastAction = () => {}, openNotifications = async () => {}, $ = () => null;""", body) == [
        ["Finished: 2"], [], ["Finished: 2"]]
