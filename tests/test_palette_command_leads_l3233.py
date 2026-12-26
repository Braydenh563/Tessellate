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

from tests.test_palette_guide_after_action_1449 import _function

from tests._app_js import frontend_text

PALETTE = frontend_text("app-palette.js")


def _tail(typed: str, commands: list[dict], act: dict | None = None, worked: list[dict] | None = None) -> list[str]:
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    at = PALETTE.index("const noteRows = paletteObjectRows(typed);")
    body = PALETTE[at : PALETTE.index("\n}\n", at)]
    script = f"""
const typed = {json.dumps(typed)}, lowered = typed.toLowerCase(), commands = {json.dumps(commands)}, act = {json.dumps(act)};
const handoff = {{ label: "Search everything" }};
const paletteObjectRows = () => [{{ label: "the note" }}];
const utilityPaletteRows = () => {json.dumps(worked or [])};
const paletteName = (row) => row.label;
{_function("paletteNoGuesses")}
console.log(JSON.stringify((() => {{ {body} }})().map((row) => row.label)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_commands_own_words_give_the_command_first():
    rows = _tail("Back up now", [{"label": "Back up now"}, {"label": "Open backups"}])
    assert rows == ["Back up now", "Open backups", "the note", "Search everything"]
    assert _tail("back up n", [{"label": "Back up now"}])[0] == "Back up now", "while it is still being typed"


def test_a_notes_opening_still_leads():
    assert _tail("back up the photos", [{"label": "Back up now"}])[0] == "the note"
    assert _tail("photos", [{"label": "Open a page", "loose": True}])[0] == "the note"
    assert _tail("backups", [{"label": "Open backups"}])[0] == "Open backups"
