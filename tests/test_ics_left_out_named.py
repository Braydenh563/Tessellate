"""Source text: the line is written by browser-only code, so its function is cut out of the script and run in node.
A calendar import names the event it left out."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("rows", "said"),
    [
        ([], "That file has no reminders in it."),
        ([{"line": 9, "text": "Rent day", "reason": "line 9: already past"}], '"Rent day" was left out: already past.'),
        ([{"line": 3, "text": "", "reason": "line 3: no title"}, {"line": 9, "text": "Gym", "reason": "line 9: already here"}],
         "Line 3 was left out: no title. 1 more was left out."),
    ],
)
def test_an_event_left_out_is_named_not_its_line(rows, said):
    """"Skipped 1: line 9: already past" sent the reader to the file to learn which event it was."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    source = (Path(__file__).resolve().parents[1] / "frontend/js/reminder-edit.js").read_text(encoding="utf-8")
    start = source.index("    const icsImportSaid = ")
    given = json.dumps({"added": [], "updated": [], "once": [], "skipped": rows})
    script = source[start : source.index("\n    };", start) + 7] + f"\nprocess.stdout.write(icsImportSaid({given}));"
    assert subprocess.run([node, "-"], input=script, capture_output=True, text=True, check=True).stdout == said
