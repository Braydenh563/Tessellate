"""Source text: which menus open it is read here; the words marked in a changed line are worked out under node.

Two notes side by side (`compare-notes.js`).

Tidy offered to merge a pair on "93% of their words in common", and nothing in the app showed the other 7%.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_lines_stand_against_each_other_and_only_what_differs_is_marked():
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    parts = _read("documents-history.js").split("function docDiffLcs(", 1)[1].split("  function docDiffSplit(", 1)[0]
    words = _read("diff-words.js").split("// DIFF-WORDS-START", 1)[1].split("// DIFF-WORDS-END", 1)[0]
    rows = _read("compare-notes.js").split("// COMPARE-ROWS-BEGIN", 1)[1].split("// COMPARE-ROWS-END", 1)[0]
    script = f"const DOC_DIFF_MAX_CELLS = 4000000;\nfunction docDiffLcs({parts}\n{words}\n{rows}\n" + r"""
      const ops = [[" ", "Cake"], ["-", "Add two eggs and beat well."], ["+", "Add three eggs and beat well."], [" ", "Rest it"],
        ["-", "Bake for 30 minutes."], ["-", "Serve warm."], ["+", "Bake for 35 minutes."], [" ", "x"], ["-", "Zebra"], ["+", "Quilt"]];
      const said = (runs) => runs && [runs.map((run) => run.text).join(""), runs.filter((run) => run.mark).map((run) => run.text.trim())];
      console.log(JSON.stringify(rowsOf(ops.map(([op, text]) => ({ op, text }))).map((row) => ("same" in row ? row.same : [said(row.left), said(row.right), row.near]))));
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [
        "Cake",
        [["Add two eggs and beat well.", ["two"]], ["Add three eggs and beat well.", ["three"]], True],
        "Rest it",
        [["Bake for 30 minutes.", ["30"]], ["Bake for 35 minutes.", ["35"]], True],
        [["Serve warm.", []], None, False],
        "x",
        #: Nothing in common: two lines, not one with every word marked.
        [["Zebra", []], ["Quilt", []], False],
    ]


def test_two_names_are_a_difference_and_a_locked_note_asks_first():
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    ours = _read("compare-notes.js")
    words = ours[ours.index("  const named ="):ours.index("  /** `compareNotes(")]
    script = "const HEADING = /^#{1,6}\\s+/;" + words + r"""
      const note = (title) => ({ title, content: `# ${title}

Buy milk` });
      console.log(JSON.stringify([[note("Monday"), note("Tuesday")].map(wordsOf), [note("Shop"), note("Shop")].map(wordsOf)]));
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [["# Monday\nBuy milk", "# Tuesday\nBuy milk"], ["Buy milk", "Buy milk"]]
    run = ours[ours.index("  async function compareNotes("):]
    assert run.index("ensureVaultOpen()") < run.index("fullEntry(")


def test_it_opens_from_two_ticked_notes_and_from_a_pair_tidy_found():
    batch = _read("batch-more.js")
    assert "run: batchCompare" in batch
    assert "ids.length !== 2" in batch.split("function batchCompare()", 1)[1].split("\n}\n", 1)[0]
    tidy = _read("tidy.js")
    assert "compareNotes(row.entry_ids)" in tidy and "label.after(...tidyCompare(row))" in tidy
    assert 'LAZY_MODULES.compareNotes = ["/css/compare-lazy.css", "/js/compare-notes.js"]' in _read("lazy-entries.js")


def test_it_reads_as_two_notes_and_not_as_a_code_change():
    """No plus, minus, red, green or fixed-width type: neither of two notes is the old one."""
    ours = _read("compare-notes.js")
    css = (ROOT / "frontend" / "css" / "compare-lazy.css").read_text(encoding="utf-8")
    assert "docRenderDiff" not in ours and "doc-diff" not in ours + css
    assert "monospace" not in css and "--font-mono" not in css and "--ok" not in css and "--danger" not in css


def test_the_guide_says_where_it_is():
    from tessellate.ai import help_chat

    assert any("Compare two notes" in topic["body"] for topic in help_chat.HELP_TOPICS)
