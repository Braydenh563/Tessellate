"""Source text: only a browser can press Cancel, and every caller of the dialog is checked, not the one a drive opens.

Cancel on a dialog that asks for words changes nothing.

`promptDialog` answers "" for Cancel and Escape unless it is told otherwise (`leave: null`). A caller that takes "" as
"cleared" and only null as "cancelled" wiped what was there on Cancel: a mark's comment, a goal's target day, a kind of
note's fields, a link's properties, a board's tags.
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
ASKS = re.compile(r"(?:const|let)?\s*(\w+) = await promptDialog\(")


def _call_end(text: str, start: int) -> int:
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == "(") - (text[i] == ")")
        if not depth:
            return i
    raise AssertionError("an unclosed call")


def test_a_caller_that_tells_cancel_by_null_asks_for_null():
    wrong = []
    for path in sorted(JS.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        for match in ASKS.finditer(text):
            end = _call_end(text, match.end() - 1)
            tells = re.search(rf"\b{match.group(1)}(?:\.text)? [!=]==? (?:null|undefined)", text[end : end + 160])
            if tells and "leave: null" not in text[match.start() : end]:
                wrong.append(f"{path.name}:{text[: match.start()].count(chr(10)) + 1}")
    assert wrong == [], "Cancel answers an empty string here, which the caller takes as cleared"


def test_a_recordings_mark_and_a_pictures_description_are_kept_on_cancel():
    marks = (JS / "meetings-recordings.js").read_text(encoding="utf-8")
    add = marks[marks.index("async function addRecordingMark(") :]
    assert add[: add.index("\n  }\n")].index("editRecordingMark(li, there)") < add.index("promptDialog("), "a mark already there is changed, with its words shown"
    edit = marks[marks.index("async function editRecordingMark(") :]
    assert "leave: null" in edit[: edit.index("\n  }\n")]
    pictures = (JS / "attachment-actions.js").read_text(encoding="utf-8")
    caption = pictures[pictures.index("Description of “") :]
    assert "leave: null" in caption[: caption.index("\n")]


def test_a_day_asked_for_and_left_empty_is_not_called_a_name():
    assert 'type === "text" ? "name" : "day"' in (JS / "dialogs.js").read_text(encoding="utf-8")
