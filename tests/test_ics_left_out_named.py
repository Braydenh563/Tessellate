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
        ([], ""),
        ([{"text": "Rent day", "reason": "line 9: already past"}], " Skipped 1: “Rent day” (already past)."),
        ([{"text": "", "reason": "line 3: no title"}, {"text": "Gym", "reason": "line 9: already here"}], " Skipped 2: line 3: no title and more."),
    ],
)
def test_an_event_left_out_is_named_not_its_line(rows, said):
    """"Skipped 1: line 9: already past" sent the reader to the file to learn which event it was."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    source = (Path(__file__).resolve().parents[1] / "frontend/js/reminder-edit.js").read_text(encoding="utf-8")
    start = source.index("  function skippedEvents(")
    script = source[start : source.index("\n  }\n", start) + 5] + f"\nprocess.stdout.write(skippedEvents({json.dumps(rows)}));"
    assert subprocess.run([node, "-"], input=script, capture_output=True, text=True, check=True).stdout == said
