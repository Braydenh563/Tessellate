"""Source text: the engine is run in node, whole, beside its Python twin. Captions, cross-references, index marks and lists.

`tests/fixtures/references.json` holds what each text reads, and both `documents-refs.js` and `core/docrefs.py` must write exactly it.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import docexport, docrefs

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests" / "fixtures" / "references.json").read_text(encoding="utf-8"))
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _js(expr: str, **given: object) -> object:
    sources = "".join((ROOT / "frontend" / "js" / name).read_text(encoding="utf-8") for name in ("cite-engine.js", "documents-refs.js"))
    #: The page's one reader of a note link, which the engine takes its shape from.
    links = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    sources = links[links.index("const wikiLinks = {") : links.index("\n};", links.index("const wikiLinks = {")) + 3] + sources
    script = (
        "global.window = {};\n"
        + sources
        + f"\nconst given = {json.dumps(given)}; const R = window.RefsEngine; const C = window.CiteEngine;\nconsole.log(JSON.stringify({expr}));\n"
    )
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout.strip().splitlines()[-1])


#: A bibliography's entries, as the page asks the citation plan for them.
BIBLIOGRAPHY = """(text) => (keys) => { const lines = text.split("\\n").filter((l) => keys.some((k) => l.startsWith(`[@${k}]:`)));
  const p = C.plan(lines.join("\\n"), C.styleOf(text).id); return p ? p.entries.map((e) => e.text) : []; }"""


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_a_file_says_what_the_page_says(case: dict) -> None:
    assert docrefs.written(case["text"]) == case["out"]


@node
def test_the_page_writes_the_same_words() -> None:
    got = _js(f"given.cases.map((c) => R.written(c.text, ({BIBLIOGRAPHY})(c.text)))", cases=CASES)
    assert got == [case["out"] for case in CASES]


@node
def test_the_page_reads_each_id_as_on_file() -> None:
    got = _js("given.cases.map((c) => Object.fromEntries([...R.scan(c.text).ids].map(([id, one]) => [id, one.reads])))", cases=CASES)
    assert got == [case["reads"] for case in CASES]


@node
def test_the_index_is_in_letter_groups_with_places_by_heading() -> None:
    got = _js("R.indexOf(R.scan(given.text))", text="## Night\nx %%index: owls%% y %%index: Ants%%\n## Day\nz %%index: owls%% w %%index: birds, emu%%")
    assert [group["letter"] for group in got] == ["A", "B", "O"]
    assert [place["name"] for place in got[2]["entries"][0]["places"]] == ["Night", "Day"]
    assert got[1]["entries"][0]["subs"][0]["term"] == "emu"


def test_a_download_carries_the_words_and_no_marks() -> None:
    text = "An owl %%index: owls%% here.\n\nFigure: Barn ^b\n\nSee [[#^b]]. ==wall== %%old%%"
    said = docexport.markdown_download(text, "Notes")
    assert "Figure 1: Barn" in said and "See Figure 1." in said
    assert "index" not in said and "[^c1]: old" in said
    assert "index" not in docexport.without_comments(text)
    assert [c.body for c in docexport.parse_comments(text)] == ["old"]


@node
def test_an_index_mark_is_no_remark_on_the_page() -> None:
    from tests.test_doc_comments import comment_source

    driver = "const t = %s; console.log(JSON.stringify([docCommentsParse(t).map((c) => c.body), docCommentStrip(t), docCommentFootnotes(t)]));"
    text = "An owl %%index: owls%% here. %%old%%"
    out = subprocess.run(["node", "-e", comment_source() + driver % json.dumps(text)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-800:]
    bodies, stripped, noted = json.loads(out.stdout)
    assert bodies == ["old"]
    assert "index" not in stripped and "old" not in stripped
    assert noted.count("[^c") == 2 and "%%index: owls%%" in noted


DRAWN = (
    "# Guide [[#^a]]\n## Birds ^birds\nFigure: Tiles ^a\nTable: Costs\n1. Wash ^w\nSee [[#^birds]], [[#^w|the wash]] and [[#^gone]].\n"
    "An owl %%index: owls%% sat. `[[#^a]]`\n```\nFigure: no\n```\n[Index]\n[TOC]"
)


@node
def test_drawing_keeps_every_line_and_leaves_code_alone() -> None:
    """The renderer maps what it draws back to the text by line number, so the pass before it may add none."""
    view = (ROOT / "frontend" / "js" / "documents-refs-view.js").read_text(encoding="utf-8")
    got = _js(f"(()=>{{ {view}\n const out = window.docRefs.forPage(given.text).text; return [out, window.docRefs.alone(out.split('\\n')[2])]; }})()", text=DRAWN)
    lines, asked = got[0].split("\n"), got[1]
    assert len(lines) == len(DRAWN.split("\n")) and asked
    assert "[[#^birds]]" not in lines[5] and "[[#^gone]]" not in lines[5] and "[[#^w|the wash]]" in lines[5]
    assert "%%" not in lines[6] and "`[[#^a]]`" in lines[6]
    assert lines[8] == "Figure: no" and lines[11] == "[TOC]"
    assert "Figure:" not in lines[2] and "Table:" not in lines[3] and "[Index]" not in lines[10]


@node
def test_a_document_with_none_of_it_is_handed_back_untouched() -> None:
    view = (ROOT / "frontend" / "js" / "documents-refs-view.js").read_text(encoding="utf-8")
    plain = "# A\n\nSome [link](x) and a [[Note]].\n"
    assert _js(f"(()=>{{ {view}\n return window.docRefs.forPage(given.text).text; }})()", text=plain) == plain


def test_the_editor_contents_read_headings_without_their_ids_or_marks() -> None:
    cm = (ROOT / "frontend" / "js" / "documents-cm.js").read_text(encoding="utf-8")
    assert "mdTocEntries(docCommentStrip(docBlockStripIds(docStr(doc))))" in cm


@node
def test_notes_stand_at_the_foot_unless_the_properties_say_end() -> None:
    texts = ["---\nnotes: end\n---\nx", '---\ntags: a\nnotes: "end"\n---\n', "---\nnotes: foot\n---\n", "notes: end\n", "---\ntitle: x\n---\nnotes: end\n"]
    assert _js("given.texts.map((t) => R.notesAtEnd(t))", texts=texts) == [True, True, False, False, False]
