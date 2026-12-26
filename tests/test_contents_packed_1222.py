"""Source text: the packing is the page's own script, run here in node; no layout engine runs in pytest.

The Library's Contents packs into a wide window and says something on every row (the owner, 2026-12-22: "feels a little
barren in some categories", with pictures of holes beside tall sections and one note tile on every row).

At 2000x1050 with 22 sections: 49% of the panel bare, 15 sections in sight, a 2,658px page. The packing arithmetic and what
a note is marked with run here in node; how the page fills was measured in Chromium."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests._app_js import frontend_text, md_lists_js

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
MORE = (JS / "library-contents-more.js").read_text(encoding="utf-8")
CONTENTS = (JS / "library-contents.js").read_text(encoding="utf-8")


def _lift(source: str, start: str, end: str = "\n}\n") -> str:
    at = source.index(start)
    return source[at : source.index(end, at) + len(end)]


def _run(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(done.stdout)


def _split(heights: list[int], columns: int) -> list[int]:
    lift = _lift(MORE, "  function split(", "\n  }\n")
    return _run(lift + f"console.log(JSON.stringify(split({json.dumps(heights)}, {columns})));")


def test_sections_fill_columns_in_reading_order():
    """`split` gives each section its column. Order never goes back, so DOM order is reading order."""
    assert _split([300, 80, 80, 80], 2) == [0, 1, 1, 1]
    assert _split([100] * 6, 3) == [0, 0, 1, 1, 2, 2]
    assert _split([50], 3) == [0]
    columns = _split([400, 60, 60, 300, 60, 60, 60, 200], 3)
    assert columns == sorted(columns) and max(columns) == 2


def test_a_long_section_shows_its_first_few_only_when_the_page_would_scroll():
    few = _lift(MORE, "  function firstFew(", "\n  }\n") + "const say = (t, room) => firstFew(t, room);"
    run = lambda totals, room: _run(few + f"console.log(JSON.stringify(say({json.dumps(totals)}, {room})));")  # noqa: E731
    assert run([30], 200) >= 30, "one group with room for it is shown whole"
    assert run([10] * 22, 60) == 6
    assert 6 < run([20, 20], 34) < 20


def test_more_opens_in_place_and_is_never_one_or_two_rows():
    fill = _lift(MORE, "contentsBuildSection.fill = ", "\n};\n")
    assert "`${left} more`" in fill and '"Show fewer"' in fill
    assert 'contentsTreeItem(document.createElement("button"), 2)' in fill, "the arrow keys walk to it"
    assert "few + 2" in fill
    assert "and ${members.length" not in MORE, "the old dead end: a line saying how many more, with no way to them"


HOLDS = (
    "const contentsNoteMark = {}; const noteAnyImage = (e) => e.shot || null; const contentsNotePath = () => '';\n"
)


def test_a_mark_says_what_differs_and_a_plain_note_has_none():
    script = md_lists_js() + HOLDS + _lift(CONTENTS, "contentsNoteMark.holds = ", "\n};\n") + """
const say = (content, extra = {}) => { const h = contentsNoteMark.holds({ content, ...extra }); return [h.glyph || "", h.fact || ""]; };
console.log(JSON.stringify([
  say("Bread needs flour"),
  say("- [x] flour\\n- [ ] yeast\\n* [X] salt"),
  say("See https://www.example.org/a/b?c=1 for more"),
  say("zqx https://example.org", { is_private: true }),
]));"""
    assert _run(script) == [["", ""], ["ph-check-square", "2 of 3 done"], ["ph-link", "example.org"], ["ph-lock", ""]]
    assert "ph-note-blank" not in _lift(CONTENTS, "function contentsNoteMark(")


def test_a_name_is_cut_at_a_word_and_wraps_before_it_is_cut():
    assert "clipText(" in _lift(CONTENTS, "function contentsNoteName(")
    label = re.search(r"\n\.contents-row \.contents-label \{(.*?)\n\}", CSS, re.S).group(1)
    assert "-webkit-line-clamp: 2" in label


def test_no_line_beside_a_list_and_one_place_for_the_rail():
    rule = re.search(r"\n\.contents-list \{(.*?)\n\}", CSS, re.S).group(1)
    assert "border-left" not in rule
    html = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    assert re.search(r'<nav id="contents-rail"[^>]*aria-label="Jump to a section"', html)
    assert html.index('id="contents-outline"') < html.index('id="contents-rail"'), "Tab reaches the index before its rail"


def test_the_title_counts_what_is_listed_and_a_mark_says_what_it_is():
    """"3 sections" counted headings inside documents under six groups, on a line of its own beside a title that repeated the tab."""
    more = frontend_text("library-contents-more.js")
    assert 'nounCount.dock("library-contents"' in more and "contents-summary" not in more
    rows = frontend_text("library-contents.js")
    assert 'says: "Has a checklist"' in rows and 'says: "Has a link"' in rows


def test_the_title_counts_a_search_that_finds_nothing_too():
    """"Nothing in the index matches" stood under "32 items": the title was written after the early return."""
    more = frontend_text("library-contents-more.js")
    assert more.index('nounCount.dock("library-contents"') < more.index("Nothing in the index matches")
