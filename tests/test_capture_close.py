"""Source text: the earlier notes under the New note form run in node on a stand-in form; the note box's place is CSS.

The reader behind them is tests/test_kindred_9850.py."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node")


@pytest.fixture(scope="module")
def run():
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run(
        [NODE, str(ROOT / "tests" / "_capture_close_node.js"), str(JS / "capture-close.js")],
        capture_output=True, text=True, timeout=60,
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_few_words_ask_for_nothing(run):
    assert run["askedOfAFewWords"] == 0


def test_the_title_counts_as_writing(run):
    assert run["sent"] == ["/entries/close", "# The boat\n\nThe ferryman leaves the coin on the thwart"]


def test_a_row_says_the_shared_sentence_or_why_when_the_title_is_that_sentence(run):
    assert run["shown"] == ["sentence 1", "why 2"]


def test_link_writes_the_name_at_the_end_and_its_row_goes(run):
    assert run["linked"] == "The ferryman leaves the coin on the thwart [[Title 1]]"
    assert run["left"] == ["why 2"]
    assert run["links"] == [1, 0], "a note with no name to link by has no Link"


def test_a_saved_form_shows_nothing_from_the_note_before(run):
    assert run["afterReset"] is None and run["lateAnswer"] is None


def test_a_list_in_use_is_not_swapped_under_the_hand(run):
    assert run["whileInFocus"] == ["sentence 4"]


def test_the_list_is_last_in_the_form_so_nothing_pressed_or_typed_in_moves():
    assert "form.append(list)" in (JS / "capture-close.js").read_text(encoding="utf-8")


def test_the_note_box_spans_the_form_whatever_wraps_it():
    """2026-12-26: a rule that named three children by id lost the text box once a line gutter wrapped it, and the box
    shared its row with the tools (574 px of 1,052 at 1366)."""
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert re.search(r"\.note-composer:has\(> \.note-toolbar\.is-collapsed\) > \* \{\s*grid-column: 1 / -1;", css)
