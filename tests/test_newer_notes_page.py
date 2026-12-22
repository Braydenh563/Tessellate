"""Source text: the DOM half of "Since you wrote this" needs the running app, so its wiring is pinned here; the one
piece of pure text work, where `Add to page` puts its line, runs in node.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _insert(text: str, section: str, quote: str = "Q.", link: str = "N", nth: int = 0) -> str:
    """The page as `Add to page` leaves it, run by node over the region the browser runs."""
    source = unwrapped((JS / "documents-newer.js").read_text(encoding="utf-8"))
    region = source[source.index("// DOC-NEWER-BEGIN") : source.index("// DOC-NEWER-END")]
    call = json.dumps([text, section, quote, link, nth])
    script = f"{region}\nconst e = docNewerInsert(...{call}); const t = {json.dumps(text)};\nconsole.log(JSON.stringify(t.slice(0, e.at) + e.insert + t.slice(e.at)));"
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


@node
def test_add_to_page_carries_on_a_list_at_the_end_of_its_section():
    """Source text run in node: the insert is pure text, the press that calls it needs a page."""
    page = "## Ships\n\n- one\n\n## Who\n\nText."
    assert _insert(page, "Ships") == "## Ships\n\n- one\n- Q. [[N]]\n\n## Who\n\nText."


@node
def test_add_to_page_keeps_a_paragraph_apart_and_a_subsection_inside():
    """Source text run in node, as above: spacing and where a section ends."""
    page = "## Ships\nText.\n### Detail\nMore.\n## Who\n"
    assert _insert(page, "Ships") == "## Ships\nText.\n### Detail\nMore.\n\n- Q. [[N]]\n\n## Who\n"


@node
def test_add_to_page_ignores_a_heading_inside_a_fence_and_falls_back_to_the_end():
    """Source text run in node, as above: fenced code and a missing heading."""
    page = "```\n## Ships\n```\nText."
    assert _insert(page, "Ships", link="") == page + "\n\n- Q."
    assert _insert("", "") == "- Q. [[N]]"


def test_the_page_is_wired_to_the_list():
    """Source text: the wiring is DOM calls between lazy files, which only a running page runs."""
    assert "docNewer.render();" in (JS / "documents-surface.js").read_text(encoding="utf-8")
    panels = (JS / "documents-links-panels.js").read_text(encoding="utf-8")
    assert "/newer" in panels and 'lazyScript("/js/documents-newer.js")' in panels
    assert 'id="doc-newer"' in (ROOT / "frontend" / "surfaces" / "documents.html").read_text(encoding="utf-8")


@node
def test_add_to_page_counts_down_to_the_right_one_of_two_headings():
    """Source text run in node, as above: two headings of one name."""
    page = "## One\n### Food\na\n## Two\n### Food\nb"
    assert _insert(page, "Food", link="", nth=1) == page + "\n\n- Q."


def test_rows_never_outlive_their_page_or_the_lock():
    """Seen in review: the last page's rows stayed pressable on the next one, and stayed in the page after Lock."""
    newer = (JS / "documents-newer.js").read_text(encoding="utf-8")
    panels = (JS / "documents-links-panels.js").read_text(encoding="utf-8")
    surface = (JS / "documents-surface.js").read_text(encoding="utf-8")
    assert "docNewerForget" in newer and "docNewer.forget?.()" in panels
    assert newer.count("if (shownFor !== currentDoc?.id) return") >= 3
    assert 'list.setAttribute("data-holds-notebook", "")' in newer
    assert "docNewer.render();" in surface.split("function showNoDocument")[1].split("\n  }\n")[0]


@node
def test_only_the_same_words_still_offered_are_added():
    """Review: a note made private, binned or edited while the page was open still had its old sentence written in."""
    source = unwrapped((JS / "documents-newer.js").read_text(encoding="utf-8"))
    region = source[source.index("// DOC-NEWER-BEGIN") : source.index("// DOC-NEWER-END")]
    shown = {"id": 1, "quote": "Q.", "link": "N", "stamp": "a"}
    answers = [[], [{**shown, "stamp": "b"}], [{**shown, "quote": "Changed."}], [{**shown, "link": ""}], [{**shown, "section": "Ships"}]]
    script = f"{region}\nconsole.log(JSON.stringify({json.dumps(answers)}.map((fresh) => docNewerStill({json.dumps(shown)}, fresh)?.section ?? null)));"
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    assert json.loads(out.stdout) == [None, None, None, None, "Ships"]


def test_adding_asks_the_server_again_before_it_writes():
    """Source text: the press needs a running page; the order is what keeps a stale quote out of it."""
    newer = (JS / "documents-newer.js").read_text(encoding="utf-8")
    add = newer[newer.index("async function newerAdd") : newer.index("function newerItem")]
    assert add.index("await apiJson(`/documents/${id}/newer`") < add.index("docNewerStill(") < add.index("docReplaceRange(")
