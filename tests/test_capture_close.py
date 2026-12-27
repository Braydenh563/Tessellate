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
    #: A row with no Link and no word why read as a fault (a first use, 2026-12-26): it is there, off, with its reason.
    (first_off, first_title), (second_off, second_title) = run["links"]
    assert not first_off and "Title 1" in first_title
    assert second_off and "same words" in second_title


def test_the_link_notice_undo_takes_out_its_own_words(run):
    """2026-12-26: "Linked" had no Undo of its own."""
    assert run["undone"] == "The ferryman leaves the coin on the thwart and more"


def test_a_list_below_the_fold_is_counted_beside_save(run):
    """2026-12-26: on a phone and a touch laptop the first earlier note was below the fold with no cue."""
    assert run["jump"] == [False, "Go to the earlier notes"]
    assert run["jumpSeen"] is True


def test_a_saved_form_shows_nothing_from_the_note_before(run):
    assert run["afterReset"] is None and run["lateAnswer"] is None


def test_a_list_in_use_is_not_swapped_under_the_hand(run):
    assert run["whileInFocus"] == ["sentence 4"]


def test_the_list_is_last_in_the_form_so_nothing_pressed_or_typed_in_moves():
    assert "form.append(list)" in (JS / "capture-close.js").read_text(encoding="utf-8")


def test_linking_a_similar_note_can_be_undone_and_a_failure_leaves_the_button():
    done = subprocess.run(
        ["node", str(ROOT / "tests" / "_similar_link_node.js"), str(JS / "connections.js")], capture_output=True, text=True, check=True, timeout=30
    )
    out = json.loads(done.stdout)
    assert out["sent"] == [["/entries/1/links", {"target_id": 2}]]
    assert out["undo"] == [[1, 2, 9]]
    assert out["said"] == [["Linked", False], ["Not linked", True]]
    assert out["pressableAfterFailure"]


def test_the_list_loads_what_its_preview_needs():
    """2026-12-26: the list read the preview's state from a file only other screens loaded, so on a page where none had, it never showed."""
    lazy = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert re.search(r'wikiPeek: \[[^\]]*"/js/citation-peek\.js"', lazy)
    assert 'LAZY_MODULES.captureClose = [...LAZY_MODULES.connections, ...LAZY_MODULES.wikiPeek, "/js/capture-close.js"]' in lazy
    assert 'ensureModule("captureClose")' in (JS / "settings-wiring.js").read_text(encoding="utf-8")
