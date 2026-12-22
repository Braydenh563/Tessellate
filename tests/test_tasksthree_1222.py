"""Tasks, goals and kept numbers: L-general-2907, 2908, 3253, 2950, 2951, 3133, 3252."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _function(source: str, head: str) -> str:
    """One function of a lazy module (read unwrapped), from its head to its closing brace."""
    return re.search(rf"^{re.escape(head)}.*?^\}}$", source, re.M | re.S)[0]


def _node(script: str) -> str:
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout


# 2907. A repeat said with a day and no time is kept, not dropped with its words.
@needs_node
@pytest.mark.parametrize("recurring", ["weekly", "FREQ=WEEKLY;INTERVAL=2"])
def test_the_tasks_add_line_keeps_a_repeat_said_without_a_time(recurring):
    read = _function(frontend_text("tasks-view.js"), "async function readTask(field)")
    slots = {"title": "Water the fern", "date": None, "time": None, "recurring": recurring, "first": "2099-01-09", "ask": ""}
    out = _node(
        f"const MARK = /(?:^|\\s)!(high|low)\\b/i; const quickAddSlots = async () => ({json.dumps(slots)});\n{read}\n"
        "readTask({ value: 'Water the fern every friday', form: { querySelector: () => null } })"
        ".then((r) => console.log(JSON.stringify([r.text, r.recurring, r.due && r.due.getDate(), r.due && r.due.getHours()])));"
    )
    assert json.loads(out) == ["Water the fern", recurring, 9, 9]
