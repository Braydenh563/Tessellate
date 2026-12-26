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


PROBE = r"""
class Line {
  constructor(kind, words) { this.kind = kind; this.words = words; this.side = this; this.marked = null; }
  get classList() { return { contains: (name) => name === this.kind }; }
  querySelector() { return this; }
  get textContent() { return this.words; }
  replaceChildren(...kids) { this.marked = kids.filter((k) => typeof k !== "string").map((k) => k.textContent.trim()); this.words = kids.map((k) => (typeof k === "string" ? k : k.textContent)).join(""); }
}
const DOC_DIFF_MAX_CELLS = 4000000;
global.document = { createElement: () => ({}) };
const gone = (w) => new Line("diff-removed", w), put = (w) => new Line("diff-added", w), same = (w) => new Line("", w);
"""


def test_only_the_words_that_differ_are_marked_and_none_are_lost():
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    parts = _read("documents-history.js").split("function docDiffLcs(", 1)[1].split("  function docDiffSplit(", 1)[0]
    words = _read("diff-words.js").split("// DIFF-WORDS-START", 1)[1].split("// DIFF-WORDS-END", 1)[0]
    marking = _read("compare-notes.js").split("  function markWords(", 1)[1].split("\n  }\n", 1)[0]
    script = f"{PROBE}\nfunction docDiffLcs({parts}\n{words}\nfunction markWords({marking}\n}}\n" + r"""
      const lines = [same("Cake"), gone("Add two eggs and beat well."), put("Add three eggs and beat well."), same(""),
        gone("Bake for 30 minutes."), gone("Serve warm."), put("Bake for 35 minutes."), same("x"), gone("Zebra"), put("Quilt")];
      markWords({ children: lines });
      console.log(JSON.stringify(lines.map((l) => [l.words, l.marked])));
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got[1] == ["Add two eggs and beat well.", ["two"]] and got[2] == ["Add three eggs and beat well.", ["three"]]
    assert got[4] == ["Bake for 30 minutes.", ["30"]] and got[6] == ["Bake for 35 minutes.", ["35"]]
    assert got[5] == ["Serve warm.", None], "a line with nothing against it is left as it is"
    assert got[8] == ["Zebra", None] and got[9] == ["Quilt", None], "a line with nothing in common is not marked whole"


def test_it_opens_from_two_ticked_notes_and_from_a_pair_tidy_found():
    batch = _read("batch-more.js")
    assert "run: batchCompare" in batch
    assert "ids.length !== 2" in batch.split("function batchCompare()", 1)[1].split("\n}\n", 1)[0]
    tidy = _read("tidy.js")
    assert "compareNotes(row.entry_ids)" in tidy and "label.after(...tidyCompare(row))" in tidy
    assert 'LAZY_MODULES.compareNotes = ["/css/compare-lazy.css", "/js/compare-notes.js"]' in _read("lazy-entries.js")


def test_the_history_draws_the_lines_and_nobody_draws_them_twice():
    ours = _read("compare-notes.js")
    assert "docRenderDiff(view, ops" in ours and "docRenderDiff.columns(view" in ours
    assert "doc-diff-line" not in ours


def test_the_guide_says_where_it_is():
    from tessellate.ai import help_chat

    assert any("Compare two notes" in topic["body"] for topic in help_chat.HELP_TOPICS)
