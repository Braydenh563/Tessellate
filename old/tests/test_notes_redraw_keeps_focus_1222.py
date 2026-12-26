"""A redraw of the notes list gives a row's control the focus back (hunt 2026-12-22).

`renderEntries` puts the held control back unless the open form's body is about
to take the caret. With no form open both sides of that test were null, so it
read as "the body takes it" and nothing was put back: Ctrl+A in Select mode, with
the focus on a row's tick, left it on the page and the list's keys dead.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _carried(editing, body_next, grown=False):
    source = (JS_DIR / "notes-list-view.js").read_text(encoding="utf-8")
    line = re.search(r"^  const carried = .*;$", source, re.M).group(0)
    script = f"""
const editing = {json.dumps(editing)}, focusBodyAfterRender = {json.dumps(body_next)}, grown = {json.dumps(grown)}, typing = null;
const heldNoteControl = () => "held";
{line}
console.log(JSON.stringify(carried));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_with_no_form_open_the_control_is_put_back():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _carried(None, None) == "held"


def test_a_form_whose_body_takes_the_caret_is_left_to_it():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _carried(7, 7) is None
    assert _carried(7, None) == "held"


def test_a_list_that_only_grew_keeps_its_rows_and_their_focus():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _carried(None, None, grown=True) is None
