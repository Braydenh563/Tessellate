"""L-general-3231: two acts on one list within 2.5 seconds are two undo steps.

A slider's ticks join into one change. Deleting a skill and adding another
write the same key ("skills"), so they joined as well, and one Undo took back
both (its line read "Renamed a one to c copy in skills"). The harness is
test_settings_recent_changes's.
"""

from __future__ import annotations

import json

from tests.test_settings_recent_changes import DATA, _run


def _steps(answers: list[dict], tail: str = "") -> dict:
    puts = "\n".join(f'await answer("{"PUT" if i else "GET"}", {json.dumps(a)});' for i, a in enumerate(answers))
    return json.loads(
        _run(
            "globalThis.settingsHistoryDropLast = () => {};\n"
            + puts
            + "\nawait tick(); flush();\nconsole.log(JSON.stringify({ steps: undoStack.map((a) => a.settingChange.changes),"
            + " sigs: added.map((c) => c.sig), said: toasts.map((t) => t.message), removed: removed.length }));"
            + tail
        )
    )


ONE, TWO, THREE = {"name": "one"}, {"name": "two"}, {"name": "three"}


def test_a_delete_then_an_add_are_two_steps():
    out = _steps([{"skills": [ONE, TWO]}, {"skills": [TWO]}, {"skills": [TWO, THREE]}])
    assert [step[0]["old"] for step in out["steps"]] == [[ONE, TWO], [TWO]]
    assert len(out["said"]) == 2
    #: The list in Settings groups by the same mark, so it keeps both rows.
    assert len(set(out["sigs"])) == 2
    assert "list[0].sig === entry.sig" in DATA


def test_two_items_edited_one_after_the_other_are_two_steps_and_one_item_is_one():
    edit = lambda a, b: {"skills": [{"name": "one", "text": a}, {"name": "two", "text": b}]}  # noqa: E731
    assert len(_steps([edit("", ""), edit("x", ""), edit("x", "y")])["steps"]) == 2
    typed = _steps([edit("", ""), edit("x", ""), edit("xy", "")])["steps"]
    assert len(typed) == 1 and typed[0][0]["old"] == edit("", "")["skills"]


def test_two_parts_of_one_object_are_two_steps_and_a_drag_of_one_is_one():
    apart = _steps([{"shortcuts": {"a": "1", "b": "2"}}, {"shortcuts": {"a": "9", "b": "2"}}, {"shortcuts": {"a": "9", "b": "8"}}])
    assert len(apart["steps"]) == 2
    drag = _steps([{"shortcuts": {"a": "1"}}, {"shortcuts": {"a": "2"}}, {"shortcuts": {"a": "3"}}])
    assert len(drag["steps"]) == 1 and drag["steps"][0][0]["old"] == {"a": "1"}


def test_an_item_switched_off_and_on_again_still_leaves_nothing_to_undo():
    out = _steps([{"disabled_tools": []}, {"disabled_tools": ["web"]}, {"disabled_tools": []}])
    assert out["steps"] == [] and out["said"] == []


def test_the_second_notice_leaves_the_first_ones_undo_up():
    """The notice clears the control's own "Saved" (under 700 ms old), never another change's Undo."""
    body = DATA[DATA.index("function noteSettingChange") :]
    body = body[: body.index("//: Every box's remembered searches")]
    assert 'about: "setting"' in body and 'note.about !== "setting"' in body


def test_undoing_the_first_of_two_acts_on_one_object_keeps_the_second():
    out = json.loads(
        _run(
            """
const src = %s;
eval(src.slice(src.indexOf("const settingItemKey"), src.indexOf("settingSide.shown =")) + "; globalThis.settingSide = settingSide;");
globalThis.prefsCache = { shortcuts: { a: "9", b: "8" } };
const first = { key: "shortcuts", old: { a: "1" }, new: { a: "9" } };
console.log(JSON.stringify([settingSide(first, "old"), settingSide({ ...first, old: {}, new: { b: "8" } }, "old")]));
"""
            % json.dumps(DATA)
        )
    )
    assert out == [{"a": "1", "b": "8"}, {"a": "9"}]
