"""Source text: the add row, its chips and the picker are drawn and measured in a browser; this pins the calls and
rules that give them, and runs the row's reading under node.

The Tasks add row and the day picker (the owner 2026-12-22: "can this inbox section be improved")."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")
ROOT = Path(__file__).resolve().parents[1]
TASKS = frontend_text("tasks-view.js")


def _read_task(words: str, slots: dict) -> dict:
    fn = TASKS[TASKS.index("function dueOf(") :]
    fn = fn[: fn.index("\n}\n", fn.index("async function readTask(")) + 2]
    mark = re.search(r"const MARK = .*", TASKS).group(0)
    script = f"""
const Real = Date;
const NOW = new Real("2026-03-04T12:00:00").getTime();
globalThis.Date = class extends Real {{ constructor(...a) {{ super(...(a.length ? a : [NOW])); }} static now() {{ return NOW; }} }};
{mark}
const presetDate = {{ time: () => "09:00" }};
const quickAddSlots = async () => ({json.dumps(slots)});
{fn}
readTask({{ value: {json.dumps(words)} }}).then((r) => console.log(JSON.stringify({{ ...r, due: r.due && [r.due.getDate(), r.due.getHours()] }})));
"""
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_words_with_no_day_are_added_and_never_asked_when():
    """The reader answers "Remind you when?" for "test 1", and Enter added nothing."""
    got = _read_task("test 1", {"title": "test 1", "ask": "Remind you when?", "priority": "normal"})
    assert got["ask"] == "" and got["due"] is None and got["text"] == "test 1"


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_two_days_are_still_asked_about():
    got = _read_task("a or b", {"title": "a", "date": "2026-03-06", "ask": "Which one is it?"})
    assert got["ask"] == "Which one is it?"


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_time_chosen_with_no_day_is_today_or_tomorrow_once_gone():
    assert _read_task("x", {"title": "x", "time": "15:00"})["due"] == [4, 15]
    assert _read_task("x", {"title": "x", "time": "09:00"})["due"] == [5, 9]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_the_priority_chip_is_what_is_saved():
    assert _read_task("x", {"title": "x", "priority": "high"})["level"] == "high"


def test_the_add_row_is_one_field_with_the_shared_chips_and_add():
    kit = frontend_text("list-kit.js")
    assert "list-add-go" in kit and "always" in kit
    assert 'adds: ["date", "time", "priority"]' in TASKS and "always: isInbox" not in TASKS  # a quiet row (6962)
    assert "Tasks with no project land here." in TASKS
    assert "list-add-priority" not in TASKS


def test_the_day_picker_offers_presets_above_the_month():
    picker = frontend_text("date-field.js")
    assert all(f'"{word}"' in picker for word in ("Today", "Tomorrow", "Next week"))
    assert '"is-past"' in picker and '"date-pop"' in picker


# The design review's faults, pinned at their causes (each is measured in a browser; these keep the calls).
def test_an_add_line_fills_its_day_and_time_chips_with_what_was_read():
    edit = frontend_text("quickadd-edit.js")
    assert "held[field] = span" in edit and "return el.remove();" in edit
    assert "state.off.add(kit.key(span))" in edit, "Clear on a read day leaves the words as words"
    assert "close(true, state.opts.short)" in edit, "a pick returns to the words, so Enter adds"
    assert 'addEventListener("help:close"' in edit and 'new Event("help:close"' in frontend_text("menus-help.js")


def test_the_pickers_times_keep_their_room_and_tab_leaves_from_either_end():
    """Source text: a flex item shrinking to nothing and a Tab leaving a panel need a layout engine."""
    js = frontend_text("date-field.js")
    css = (ROOT / "frontend" / "css" / "date-field-lazy.css").read_text(encoding="utf-8")
    assert "flex: none" in css[css.index(".date-pop .dt-times {") :].split("}")[0]
    assert 'event.key === "Tab"' in js and "b.tabIndex = -1;" in js


def test_long_words_stay_beside_the_plus():
    """Source text: a wrapped flex line needs a layout engine."""
    css = (ROOT / "frontend" / "css" / "goals-lazy.css").read_text(encoding="utf-8")
    assert "position: absolute" in css[css.index(".list-add-form > i {") :].split("}")[0]
