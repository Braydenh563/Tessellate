"""The meeting page's own rules (L-general-8509), `meetings-page*.js` run in node: the typed marks, the fields that add a
line, and the clock, which is stored start times and not a counter."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

#: The page's script up to the model: the clock and its words need no page.
SOURCE = "".join((JS_DIR / name).read_text(encoding="utf-8") for name in ("meetings-page-model.js", "meetings-page.js"))


def _block(start: str, end: str) -> str:
    begin = SOURCE.index(start)
    return SOURCE[begin : SOURCE.index(end, begin) + len(end)]


def _run(code: str, call: str):
    out = subprocess.run(
        ["node", "-e", f"{code}\nconsole.log(JSON.stringify((() => {{ {call} }})()))"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_a_line_starting_with_a_mark_is_a_decision_or_a_job() -> None:
    code = _block("function typedMark(line) {", "\n  }\n")
    lines = ["! Ship on Friday", "[] Send the deck", "[ ] Book the room", "  !  Drop the beta  ", "!important", "[]x", "a ! b", "! "]
    assert _run(code, f"return {json.dumps(lines)}.map(typedMark)") == [
        {"part": "decisions", "text": "Ship on Friday"},
        {"part": "actions", "text": "Send the deck"},
        {"part": "actions", "text": "Book the room"},
        {"part": "decisions", "text": "Drop the beta"},
        None,
        None,
        None,
        None,
    ]


ADD_FIELD = """
const el = () => ({ on: {}, value: "", setAttribute() {}, addEventListener(kind, run) { this.on[kind] = run; } });
"""


def test_enter_adds_a_line_and_pasted_lines_are_one_each() -> None:
    #: A pasted task box is read by the app's one reader of a task line.
    lists = (JS_DIR / "markdown.js").read_text(encoding="utf-8").split("// MD-LISTS-BEGIN")[1].split("// MD-LISTS-END")[0]
    code = lists + ADD_FIELD + _block("function addField(label, placeholder, add) {", "\n  }\n")
    call = (
        'const got = []; const field = addField("Add", "Add", (text) => got.push(text));'
        ' field.value = "  Ship  "; field.on.keydown({ key: "Enter", preventDefault() {} });'
        ' field.on.keydown({ key: "Enter", preventDefault() {} });'
        ' field.on.paste({ clipboardData: { getData: () => "- one\\n2. two\\n\\n- [ ] three" }, preventDefault() {} });'
        " return new Promise((done) => setTimeout(() => done({ got, left: field.value }), 0));"
    )
    out = subprocess.run(
        ["node", "-e", f"{code}\n(() => {{ {call} }})().then((v) => console.log(JSON.stringify(v)))"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert out.returncode == 0, out.stderr[-600:]
    assert json.loads(out.stdout) == {"got": ["Ship", "one", "two", "three"], "left": ""}


def _clock(call: str):
    return _run(_block("const usedMs =", ";\n") + _block("function clockMove(", "\n  }\n") + _block("function clockRemap(", "\n  }\n") + _block("function timeSaid(", "\n  }\n"), call)


def test_the_time_is_said_in_words_and_over_is_said_as_over() -> None:
    assert _clock("return [timeSaid(4 * 60000 + 59000, 10), timeSaid(10 * 60000, 10), timeSaid(12 * 60000, 10), timeSaid(60000, null)]") == [
        "4 of 10 min",
        "10 of 10 min",
        "2 min over (12 of 10)",
        "1 min so far",
    ]


def test_moving_to_another_point_keeps_the_time_of_the_one_left() -> None:
    got = _clock("const c = clockMove({ at: 0, since: 1000, spent: {} }, 1, 61000); return [c.at, c.since, c.spent, usedMs(c, 0, 121000), usedMs(c, 1, 121000)]")
    assert got == [1, 61000, {"0": 60000}, 60000, 60000]


def test_reordered_points_take_their_times_with_them() -> None:
    got = _clock('const a = {}, b = {}, c = {}; return clockRemap({ at: 0, since: 5, spent: { 1: 7 } }, [a, b, c], [b, a], 9)')
    assert got == {"at": 1, "since": 5, "spent": {"0": 7}}
    #: The point being timed was removed: nothing is being timed.
    assert _clock('const a = {}, b = {}; return clockRemap({ at: 0, since: 5, spent: {} }, [a, b], [b], 9)')["at"] == -1


def test_one_timer_at_most_and_none_while_hidden() -> None:
    """Source text: `run` stops before it sets, and closing the page stops it and saves."""
    ticker = _block("function ticker(s) {", "\n  }\n")
    run = ticker[ticker.index("const run = () => {") :]
    assert run.index("stop();") < run.index("setTimeout") and "document.hidden) return" in run
    assert "setInterval(" not in SOURCE and SOURCE.count("function ticker(") == 1
    assert "clockRun.stop();" in _block("function listen(s, clockRun) {", "\n  }\n")
    closing = _block("return () => {\n      unlisten();", "\n    };\n")
    assert "flush(s)" in closing


def test_only_numbers_are_kept_in_this_browser() -> None:
    """A private meeting's words never reach the browser's storage."""
    assert SOURCE.count("prefs.set") == 1
    assert "clockWrite(s.id, { at: first, since: now, started: now, spent: {} })" in SOURCE
