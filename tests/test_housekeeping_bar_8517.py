"""Source text and node: the filter is one expression inside a poll that needs the whole app. Start-up housekeeping is not something the person started, so the running bar does not hold the page's foot for it (L-general-8517).

Measured on a fresh 390 x 780 phone: "1 running: Housekeeping" took 52px for minutes after every unlock, as each of its
steps waits for a calm moment. The Activity panel still lists it, and housekeeping the person starts is still in the bar.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

BAR = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "status-bar.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_bar_leaves_out_the_start_ups_own_housekeeping_and_nothing_else() -> None:
    kept = re.search(r"backgroundTasks = (\(body\?\.tasks \|\| \[\]\)\.filter\(.*?\));\n", BAR).group(1)
    tasks = [
        {"kind": "job-pass", "origin": "start-up"},
        {"kind": "job-pass", "origin": "you"},
        {"kind": "job-file-entry", "origin": "start-up"},
        {"kind": "download"},
    ]
    script = f"const body = {{ tasks: {json.dumps(tasks)} }}; process.stdout.write(JSON.stringify({kept}));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    assert json.loads(out) == tasks[1:]
