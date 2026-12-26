"""Source text: the menus and the help are words on the page, read here; what decides the page's content runs under node.

Notes as one web page anybody can open (`web-copy.js`).

There was no way to hand notes to somebody who has no Tessellate and have them stay a notebook: Markdown is a folder of files and
paper has no search or links. What a file given away must never do is carry a private note or ask a network for anything.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
SOURCE = (JS / "web-copy.js").read_text(encoding="utf-8")


def _between(start: str, end: str) -> str:
    return SOURCE.split(start, 1)[1].split(end, 1)[0]


def _node(script: str):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _function(name: str) -> str:
    return re.search(rf"^  (?:async )?function {name}\(.*?^  }}$", SOURCE, re.S | re.M).group(0)


PAGE = _between("// WEB-COPY-PAGE-BEGIN", "// WEB-COPY-PAGE-END")


def test_the_map_is_the_same_every_time_and_stays_in_its_box():
    got = _node(PAGE + """
      const groups = Array.from({ length: 60 }, (_, k) => k % 4);
      const links = groups.map((_, k) => [k, (k * 7 + 4) % 60]);
      const a = mapPlaces(groups, links, 960, 560), b = mapPlaces(groups, links, 960, 560);
      const apart = Math.min(...a.flatMap((p, i) => a.slice(i + 1).map((q) => Math.hypot(p[0] - q[0], p[1] - q[1]))));
      console.log(JSON.stringify({ same: JSON.stringify(a) === JSON.stringify(b), apart,
        inside: a.every(([x, y]) => x >= 0 && x <= 960 && y >= 0 && y <= 560),
        two: mapPlaces([0, 0], [[0, 1]], 960, 560) }));
    """)
    assert got["same"] and got["inside"]
    assert got["apart"] > 5, "no note is drawn on another"
    assert all(isinstance(n, int) for spot in got["two"] for n in spot)


def test_the_saved_pages_own_script_is_whole_and_cannot_end_early():
    got = _node(PAGE + """
      new Function(PAGE_SCRIPT);
      console.log(JSON.stringify({ close: /<\\/script/i.test(PAGE_SCRIPT), style: /<\\//.test(PAGE_CSS),
        accents: PAGE_SCRIPT.includes("[\\\\u0300-\\\\u036f]"), net: /fetch\\(|XMLHttp|import\\(|https?:/.test(PAGE_SCRIPT + PAGE_CSS) }));
    """)
    assert got == {"close": False, "style": False, "accents": True, "net": False}


def test_the_page_may_ask_no_network_for_anything():
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', SOURCE).group(1)
    assert policy.startswith("default-src 'none'")
    assert "http" not in policy and "*" not in policy and "connect-src" not in policy


def test_what_another_note_says_is_not_copied_in():
    """`![[Diary]]` shows that note's text in the app, and the diary may be private: in the page it is a link or its words."""
    got = _node("""
      const bodyWithoutTitleLine = (t) => t.split("\\n").slice(1).join("\\n"), stripFrontmatter = (t) => t;
      """ + _function("textOf") + """
      const note = { title: "A", content: "# A\\n![[Diary]] ![[Bed.JPG|300]] ![[plan.txt]]",
        attachments: [{ id: 4, filename: "bed.jpg", is_image: true }, { id: 5, filename: "plan.txt" }, { id: 6, filename: "other.png", is_image: true }] };
      console.log(JSON.stringify({ text: textOf(note), placed: note.attachments.map((f) => Boolean(f.placed)) }));
    """)
    assert got == {"text": "[[Diary]] ![bed.jpg](/files/4) plan.txt", "placed": [True, True, False]}


def test_private_notes_are_refused_twice():
    """By what the notebook says at that moment, never by a row the list still holds."""
    run = _function("saveWebCopy")
    assert "asked.filter((note) => !note.is_private && !note.is_board)" in run and "webPage(title, open)" in run
    assert "allEntries" not in run and "fullEntry" not in SOURCE


def test_every_note_is_read_whole_with_its_links():
    """The list's rows past its first page carry no links, so 130 chained notes saved 46 of 129 lines (2026-12-26)."""
    got = _node("""
      const REFRESH_ENTRIES_MAX = 200, asked = [];
      const api = async (path) => { asked.push(path); const last = path.includes("cursor");
        return { ok: true, headers: new Map(last ? [] : [["X-Next-Cursor", "a b"]]), json: async () => (last ? [{ id: 3, map_topic: true }, { id: 4 }] : [{ id: 1, links: [2] }, { id: 2, is_draft: true }]) }; };
      const apiJson = async (path) => { asked.push(path); return path.startsWith("/entries/") ? { id: 9 } : [{ id: 1 }]; };
      """ + _function("readNow") + """
      (async () => { const all = await readNow([]); const some = await readNow([9, 1]);
        console.log(JSON.stringify({ all, some, asked })); })();
    """)
    assert got["all"] == [{"id": 1, "links": [2]}, {"id": 4}]
    assert got["some"] == [{"id": 9}, {"id": 1}]
    assert got["asked"] == ["/entries?limit=1000", "/entries?limit=1000&cursor=a%20b", "/entries?ids=9,1&boards=include", "/entries/9"]


def test_every_way_out_of_the_list_has_it():
    read = lambda path: (ROOT / "frontend" / path).read_text(encoding="utf-8")  # noqa: E731
    for name in ("js/notes-list-view-late.js", "js/tag-manager.js"):
        assert 'run: () => out("web")' in read(name), name
    assert "saveWebCopy(batchSelection())" in read("js/batch-more.js")
    assert '["notes-web-listed", "web"]' in read("js/wiring.js") and 'id="notes-web-listed"' in read("surfaces/notes.html")
    assert 'wire("export-web")' in read("js/settings-controls.js") and 'id="export-web"' in read("surfaces/settings.html")
    assert 'LAZY_MODULES.webCopy = ["/js/web-copy.js"]' in read("js/lazy-entries.js")


def test_a_ticked_box_is_ticked_in_a_saved_file():
    """The file is written from the markup, which does not hold a box's state: every task read as not done."""
    clean = (JS / "documents-export-ops.js").read_text(encoding="utf-8")
    assert 'box.toggleAttribute("checked", box.checked)' in clean


@pytest.mark.parametrize("question", [
    "how do I save my notes as a web page", "share notes with someone who doesn't have the app", "can I turn my notes into a website",
    "send my notes to a friend", "export notes as html",
])
def test_the_guide_answers_how_to_hand_notes_to_somebody(question):
    from tessellate.ai import help_chat

    assert help_chat.topics_for(question)[0]["id"] == "web-page"


def test_a_saved_notes_line_wears_its_categorys_dot():
    article = (JS / "web-copy.js").read_text(encoding="utf-8").split("async function articleOf(", 1)[1].split("\n  }\n", 1)[0]
    assert "line.prepend(dotOf(colour))" in article
