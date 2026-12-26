"""Source text: the list is drawn from the app's globals, so its two calls are read as text; the correction itself runs in node.

Reminders search: "pasport" found nothing although "Renew passport" was open (Notes and Find anything both put a slip right)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

SOURCE = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "meaning.js").read_text(encoding="utf-8")


def _spelled(typed: str) -> str | None:
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    script = f"""
const window = {{}}, document = {{ addEventListener() {{}} }}, apiJson = () => Promise.resolve({{ refused: [] }});
{SOURCE}
console.log(JSON.stringify(window.meaningSpelled({json.dumps(typed)}, ["renew passport"])));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_slip_is_put_right():
    assert _spelled("pasport") == "passport"
    assert _spelled("renwe pasport") == "renew passport"


def test_words_that_find_nothing_are_not_replaced():
    assert _spelled("zzzz") is None


def test_the_reminders_list_asks_and_says_so():
    """Source text: the list is drawn from the app's globals; a browser sweep shows it."""
    source = frontend_text("shell-reminders.js")
    assert "loadReminders.spelled(typed, open)" in source and "meaningSay?.(box, q !== typed" in source


def test_print_prints_what_the_search_shows():
    """Source text: print-lists.js reads the box itself, so it must correct it the same way."""
    assert "loadReminders.spelled(" in frontend_text("print-lists.js")
