"""Source text: only the last test reads source, for the sheet's order and its doors, which no server answers for.

A meeting's wrap-up (TIMELINE_PLAN decision 35): its decisions, its tasks and
the next date go in with one press, `POST /entries/{id}/meeting/wrap`."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest

from tests._clock import SUITE_NOW, pin_clock

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _meeting(client, **more) -> dict:
    body = {"title": "Weekly sync", "when": "2026-10-07 14:00", "attendees": ["Sam", "Priya"], **more}
    return client.post("/meetings", json=body).json()


def _soon(days: int) -> str:
    return (SUITE_NOW + timedelta(days=days)).strftime("%Y-%m-%dT10:00")


def test_one_press_writes_all_three(client) -> None:
    made = _meeting(client)
    answer = client.post(
        f"/entries/{made['id']}/meeting/wrap",
        json={
            "decisions": ["Ship on Friday", " "],
            "actions": ["Send the deck @Sam tomorrow at 9am", "Book the venue"],
            "next_when": _soon(7),
        },
    )
    assert answer.status_code == 200, answer.text
    wrap = answer.json()
    sheet = client.get(f"/entries/{made['id']}/meeting").json()
    assert sheet["decisions"] == ["Ship on Friday"]
    assert [a["text"] for a in sheet["actions"]] == ["Send the deck @Sam tomorrow at 9am", "Book the venue"]
    #: Only the task that says when has a reminder, and the answer names it for Undo.
    assert [bool(a["reminder_id"]) for a in sheet["actions"]] == [True, False]
    assert "Ship on Friday" not in wrap["before"] and "Ship on Friday" in wrap["content"]
    assert wrap["reminder_ids"] == [sheet["actions"][0]["reminder_id"]]
    #: The next one: the same name and people, on its day, opening with the tasks still to do.
    later = client.get(f"/entries/{wrap['next_id']}/meeting").json()
    assert later["is_meeting"] and later["attendees"] == ["Sam", "Priya"]
    assert later["date"].startswith(_soon(7)[:10])
    text = client.get(f"/entries/{wrap['next_id']}").json()["content"]
    assert "# Weekly sync" in text and "1. Send the deck" in text and "2. Book the venue" in text


def test_reminders_are_a_choice(client) -> None:
    made = _meeting(client)
    wrap = client.post(
        f"/entries/{made['id']}/meeting/wrap", json={"actions": ["Send the deck tomorrow at 9am"], "remind": False}
    ).json()
    assert wrap["reminder_ids"] == [] and wrap["next_id"] is None


def test_a_line_already_written_is_not_written_twice(client) -> None:
    made = _meeting(client)
    for _ in range(2):
        client.post(f"/entries/{made['id']}/meeting/wrap", json={"decisions": ["Ship on Friday"]})
    assert client.get(f"/entries/{made['id']}/meeting").json()["decisions"] == ["Ship on Friday"]


def test_refused_whole_and_nothing_written(client) -> None:
    """A next date that has gone refuses the press before any of it is written."""
    made = _meeting(client)
    past = client.post(f"/entries/{made['id']}/meeting/wrap", json={"decisions": ["Ship"], "next_when": _soon(-2)})
    assert past.status_code == 422
    note = made["id"]
    empty = client.post(f"/entries/{note}/meeting/wrap", json={})
    assert empty.status_code == 422
    assert client.get(f"/entries/{made['id']}/meeting").json()["decisions"] == []
    plain = client.post("/entries", json={"content": "Not one", "category": "Work"}).json()
    refused = client.post(f"/entries/{plain['id']}/meeting/wrap", json={"decisions": ["x"]})
    assert refused.status_code == 422


JS = Path(__file__).resolve().parents[1] / "frontend/js"


def _wrap(call: str):
    """meetings-wrap.js run in node with a page small enough to hold its fields."""
    source = (JS / "meetings-wrap.js").read_text(encoding="utf-8")
    inner = re.sub(r"^(\(\(\) => \{|\}\)\(\);)$", "", source[source.index("(() => {") :], flags=re.M)
    stubs = """
const window = { MeetingsKit: {} };
const nounCount = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
const toLocalInputValue = (iso) => { const d = new Date(iso); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16); };
class El { constructor() { this.children = []; this.on = {}; this.value = ""; }
  setAttribute(k, v) { this[k] = v; } addEventListener(k, f) { this.on[k] = f; }
  appendChild(c) { c.parent = this; this.children.push(c); } append(...cs) { cs.forEach((c) => this.appendChild(c)); }
  remove() { this.parent.children.splice(this.parent.children.indexOf(this), 1); } focus() { El.at = this; } }
const document = { createElement: () => new El() };
const NOW = new Date(2026, 7, 1, 12).getTime(); const Real = Date;
Date = class extends Real { constructor(...a) { super(...(a.length ? a : [NOW])); } static now() { return NOW; } };
"""
    out = subprocess.run(
        ["node", "-e", f"{stubs}{inner}\nconsole.log(JSON.stringify((() => {{ {call} }})()))"],
        capture_output=True, text=True, timeout=30,
    )
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


@needs_node
def test_a_field_with_words_has_an_empty_one_under_it() -> None:
    got = _wrap(
        'const l = meetingWrapLines("decision", "What was decided", [], () => {}); const seen = [l.box.children.length];'
        ' l.box.children[0].value = "Ship"; l.box.on.input(); seen.push(l.box.children.length);'
        ' const key = (at, key) => l.box.on.keydown({ key, target: l.box.children[at], preventDefault() {} });'
        ' key(0, "Enter"); seen.push(l.box.children.indexOf(El.at)); key(1, "Backspace"); seen.push(l.box.children.length, l.read());'
        " return seen;"
    )
    #: Backspace in the last empty one steps back to the words and leaves one place to type.
    assert got == [1, 2, 1, 2, ["Ship"]]


@needs_node
def test_the_next_date_keeps_the_time_and_is_never_gone() -> None:
    assert _wrap('return [meetingWrapAhead("2026-07-30 14:00", 1), meetingWrapAhead("2026-05-01 09:30", 2)]') == [
        "2026-08-06T14:00",
        "2026-08-07T09:30",
    ]


@needs_node
def test_the_notice_counts_what_was_made() -> None:
    made = '{ decisions: 2, actions: 1, reminder_ids: [4], next_id: null }'
    assert _wrap(f'return meetingWrapSaid({made}, "")') == "Saved 2 decisions, 1 action item, 1 reminder."


def test_the_sheet_holds_the_three_parts_and_its_doors_lead_to_it() -> None:
    sheet = (JS / "meetings.js").read_text(encoding="utf-8")
    assert "body.append(decisionsHead, decisionsList, wrap.decisions, actionsHead, actionsList, wrap.actions, wrap.remind" in sheet
    assert "hasWork: () => kit.meetingWrapHasWork(entryId)" in sheet, "a press on the scrim keeps what was typed"
    assert 'reveal: "meeting-wrap"' in (JS / "app-features.js").read_text(encoding="utf-8")
    assert '"meeting-wrap": { open: () => ensureModule("meetings").then(() => openLastMeeting())' in (JS / "reveal-targets.js").read_text(encoding="utf-8")


def test_the_notes_own_form_is_saved_before_the_wrap_up_writes():
    """Left open behind the sheet it held the words from before, and its Save could erase the decisions just written."""
    from tests._app_js import script_file_text

    js = script_file_text("meetings-wrap.js")
    done = js[js.index("async function meetingNoteFormDone(") :][:700]
    assert "noteFormDirty" in done and "renderEditForm?.saving" in done and "renderEditForm?.saved(entryId, null)" in done
    assert js.index("await meetingNoteFormDone(entryId)") < js.index("/meeting/wrap`")
    assert 'button[title="Save your corrections"]' in done
    assert '"Save your corrections"' in script_file_text("note-edit-panels.js")
