"""Source text: the engine is run in node, whole, beside its Python twin. Captions, cross-references, index marks and lists.

`tests/fixtures/references.json` holds what each text reads, and both `documents-refs.js` and `core/docrefs.py` must write exactly it.
"""

from __future__ import annotations

import json
import re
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


@node
def test_the_editor_contents_read_headings_without_their_ids_or_marks() -> None:
    source = (ROOT / "frontend" / "js" / "notes-list-late.js").read_text(encoding="utf-8")
    start = source.index("function mdTocEntries(")
    reader = source[start : source.index("\n}\n", start) + 3]
    text = "## Birds %%index: birds%% ^birds\n## Night %%later%%\n# Plain ##"
    got = _js(f"(()=>{{ const MD_CODE_FENCE = /^```/;\n{reader}\n return mdTocEntries(given.text).map((e) => e.text); }})()", text=text)
    assert got == ["Birds", "Night", "Plain"]


@node
def test_notes_stand_at_the_foot_unless_the_properties_say_end() -> None:
    texts = ["---\nnotes: end\n---\nx", '---\ntags: a\nnotes: "end"\n---\n', "---\nnotes: foot\n---\n", "notes: end\n", "---\ntitle: x\n---\nnotes: end\n"]
    assert _js("given.texts.map((t) => R.notesAtEnd(t))", texts=texts) == [True, True, False, False, False]


@node
def test_a_new_name_is_readable_and_free() -> None:
    got = _js("[R.freeId('fig', 'Roof tiles, the old ones!', []), R.freeId('fig', 'Roof tiles', ['fig-roof-tiles']), R.freeId('tab', '', ['tab'])]")
    assert got == ["fig-roof-tiles-the-old-ones", "fig-roof-tiles-2", "tab-2"]
    #: A long caption's name is still one the readers take (32 characters), with room for a number: past it, it was drawn as words.
    long = _js("['tab', 'fig'].map((p) => [R.freeId(p, 'Sleep habits and their effects', []), R.freeId(p, 'x'.repeat(60), []), R.freeId(p, 'x'.repeat(60), [`${p}-${'x'.repeat(25)}`])])")
    assert long[0][0] == "tab-sleep-habits-and-their", long
    assert all(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", name) for names in long for name in names), long


@node
def test_a_list_asked_for_from_the_start_of_a_heading_goes_over_it() -> None:
    text = "---\ncitations: apa\n---\n\n# Title\n\n## One\nWords.\n"
    one, title = text.index("## One"), text.index("# Title")
    got = _js("given.at.map((p) => R.blockAt(given.text, p, '[TOC]', true).value)", text=text, at=[one, title, one + 3])
    assert "# Title\n\n[TOC]\n\n## One\nWords." in got[0]
    assert "# Title\n\n[TOC]\n\n## One" in got[1], "a title is never pushed down"
    assert "Words.\n\n[TOC]" in got[2]
    #: Paragraphs parted by one Enter, as people type them; a table's rows and a list's items are never parted.
    single = "# Title\n## One\nFirst.\nSecond."
    held = "x\n\n| a |\n|---|\n| 1 |"
    got = _js(
        "[R.blockAt(given.a, given.a.indexOf('Second'), '[TOC]', true), R.blockAt(given.b, given.b.indexOf('| 1'), '[TOC]', true)]",
        a=single, b=held,
    )
    assert got[0]["value"] == "# Title\n## One\nFirst.\n\n[TOC]\n\nSecond."
    assert got[0]["value"][: got[0]["next"]].endswith("[TOC]\n"), "the caret stands clear, so the list is drawn"
    assert got[1]["value"] == held + "\n\n[TOC]\n"


@node
def test_a_caption_goes_under_its_table_parted_from_it_and_a_blank_line_is_taken() -> None:
    got = _js(
        "[R.blockAt('| a |\\n|---|\\n| 1 |\\n\\nmore', 2, 'Table: x ^t'), R.blockAt('a\\n\\nb', 2, '[TOC]'), R.blockAt('', 0, '[Index]')]"
    )
    assert got[0]["value"] == "| a |\n|---|\n| 1 |\n\nTable: x ^t\n\nmore"
    assert got[1]["value"] == "a\n\n[TOC]\n\nb"
    assert got[2]["value"] == "[Index]\n" and got[2]["caret"] == len("[Index]")


@node
def test_a_reference_names_its_target_in_the_same_edit() -> None:
    text = "Figure: Tiles\n\nSee  here.\n\n## Birds ^birds"
    got = _js("[R.refTo(given.text, given.at, given.at, 0), R.refTo(given.text, given.at, given.at, 4)]", text=text, at=text.index(" here"))
    assert got[0]["value"] == "Figure: Tiles ^fig-tiles\n\nSee [[#^fig-tiles]] here.\n\n## Birds ^birds"
    assert got[0]["value"][: got[0]["caret"]].endswith("[[#^fig-tiles]]")
    assert got[1]["value"] == "Figure: Tiles\n\nSee [[#^birds]] here.\n\n## Birds ^birds"


def test_one_list_makes_the_menu_the_slash_rows_and_the_palette_rows() -> None:
    menu = (ROOT / "frontend" / "js" / "documents-refs-menu.js").read_text(encoding="utf-8")
    labels = re.findall(r'\{ group: "(\w+)", id: "(\w+)", label: "([^"]+)"', menu)
    assert [label for _, _, label in labels][0] == "Cite a source"
    assert [ident for _, ident, _ in labels] == [
        "cite", "sources", "citestyle", "bibliography", "bibselection", "toc", "figures", "tables", "styles", "footnote", "notesplace", "caption", "crossref", "mark", "index",
    ]
    assert "docRefs.slashRows()" in (ROOT / "frontend" / "js" / "editor.js").read_text(encoding="utf-8")
    assert "...docRefs.paletteRows()" in (ROOT / "frontend" / "js" / "documents-commands.js").read_text(encoding="utf-8")
    page = (ROOT / "frontend" / "surfaces" / "documents.html").read_text(encoding="utf-8")
    assert '<span class="doc-refs-label">References</span>' in page and 'id="doc-phone-refs"' in page
