"""L-general-3233: a note holding a command's words stood above the command.

Typing "back up now" with a note that says those words listed the note first,
so Enter opened it instead of backing up. Three words or more are read as a
note's opening (audit 1031 N13); the words of a command's own name are not.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests.test_palette_guide_after_action_1449 import _function

ORDER = (JS_DIR / "find-order.js").read_text(encoding="utf-8")


def _order(typed: str, commands: list[dict], act: dict | None = None, worked: list[dict] | None = None) -> list[str]:
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    script = f"""
const window = {{}};
{ORDER}
{_function("paletteTold")}
const commands = paletteTold({json.dumps(act)}, {json.dumps(worked or [])}, {json.dumps(commands)});
const rows = findOrder({json.dumps(typed)}, commands, [{{ kind: "note", id: 1, title: "the note", score: 1 }}], {{}});
console.log(JSON.stringify(rows.filter((row) => !row.special).map((row) => row.label || row.title)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_commands_own_words_give_the_command_first():
    #: `place`: the words are the row's own name (app-palette.js `paletteRanked`, score 5).
    rows = _order("Back up now", [{"label": "Back up now", "score": 5, "place": True}, {"label": "Open backups", "score": 2, "held": True}])
    assert rows == ["Back up now", "the note", "Open backups"]


def test_a_notes_opening_still_leads():
    assert _order("back up the photos", [{"label": "Back up now", "score": 2}])[0] == "the note"
    assert _order("photos", [{"label": "Open a page", "score": 1}]) == ["the note"], "a row that only mentions the word is left out"
