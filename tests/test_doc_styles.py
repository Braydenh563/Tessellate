"""Source text: the bundle's calls into the gallery are read, since each needs the whole editor; what they do is run.

The Styles gallery (L-documents-10000 point 9, documents-styles.js): the `style-*` properties, what each does to the line
at the caret, the CSS they make, the saved sets' round trip and Word there and back. The pure parts run in node.

Measured in the app (Edit, Read, 1366 and 390, both themes): see the CHANGELOG line."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
DOCX = ROOT / "frontend" / "vendor" / "docx" / "docx.min.js"

#: The three files in one context, with the few names they reach for.
HARNESS = """
const vm = require("vm"), fs = require("fs");
const ctx = { console, window: null };
ctx.window = ctx;
vm.createContext(ctx);
const read = (p) => fs.readFileSync(p, "utf8");
const props = read(PROPS), cols = read(COLS), tables = read(TABLES);
const region = (s, name) => s.split("// " + name + "-BEGIN")[1].split("// " + name + "-END")[0];
vm.runInContext(region(tables, "DOC-TABLE") + region(props, "DOC-FRONTMATTER"), ctx);
vm.runInContext(region(cols, "DOC-BLOCKS") + cols.slice(cols.indexOf("const DOC_HEADING_KEYS"), cols.indexOf("// The page break in Live"))
  .replace(/\\/\\/ -+\\s*$/, ""), ctx);
vm.runInContext("docColumnsField = { fonts: DOC_HEADING_FONTS, wordFonts: DOC_WORD_FONTS, headings: docHeadingsApply, liveHeadings: docHeadingsApply.live };", ctx);
vm.runInContext(read(STYLES), ctx);
if (typeof DOCXSRC_PATH !== "undefined") { ctx.DOCXSRC = read(DOCXSRC_PATH); for (const n of ["setTimeout", "clearTimeout", "setImmediate", "TextEncoder", "TextDecoder", "Uint8Array", "ArrayBuffer", "Blob", "Buffer"]) ctx[n] = globalThis[n]; }
const out = vm.runInContext("(async () => { " + BODY + " })()", ctx);
out.then((v) => console.log(JSON.stringify(v)));
"""


def _node(body: str, extra: str = ""):
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    paths = "".join(f"const {n} = {json.dumps(str(p))};\n" for n, p in (
        ("PROPS", JS / "documents-props.js"), ("COLS", JS / "documents-columns.js"), ("TABLES", JS / "documents-tables.js"),
        ("STYLES", JS / "documents-styles.js")))
    script = paths + extra + f"const BODY = {json.dumps(body)};\n" + HARNESS
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, check=False)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def _doc(**keys: str) -> str:
    head = "".join(f'{k.replace("_", "-")}: "{v}"\n' for k, v in keys.items())
    return f"---\n{head}---\n\n# My essay\n\nBody words.\n"


def test_a_value_is_read_and_written_and_unknown_words_are_kept() -> None:
    value = "Serif, 20pt, #1F3A5F, bold, center, wavy"
    got = _node(f"""
      const changed = docStyles.css("---\\nstyle-body: \\"{value}\\"\\n---\\n\\nx");
      return [changed, docStyles.fromWord("")];""")
    assert "Georgia" in got[0] and "font-size: 20pt" in got[0] and "color: #1f3a5f" in got[0]
    assert "font-weight: 700" in got[0] and "text-align: center" in got[0] and "wavy" not in got[0]
    assert got[1] == []


def test_a_size_outside_six_to_72_and_a_named_colour_are_not_believed() -> None:
    got = _node("""return docStyles.css('---\\nstyle-body: "200pt, red, italic"\\n---\\n');""")
    assert got.strip() == "main > p, main li, main .doc-cols p { font-style: italic; }"


def test_a_heading_style_wins_over_the_old_heading_keys_and_the_others_stay() -> None:
    text = _doc(heading_color="#111111", heading_font="mono", style_heading_1="#222222")
    got = _node(f"return docColumnsField.headings.css({json.dumps(text)});")
    assert "color: #111111" in got and "color: #222222" in got and "monospace" in got
    assert got.index("#111111") < got.index("#222222"), "the named style is laid over the heading keys"
    assert ".md-h1:not(.doc-title-line)" in got


def test_the_saved_page_has_a_rule_for_each_style() -> None:
    keys = {f"style_{n}": "italic" for n in ("title", "heading_2", "heading_3", "quote", "caption", "code")}
    got = _node(f"return docStyles.css({json.dumps(_doc(**keys))});")
    for selector in (".doc-title-line", ".md-h2", ".md-h3", "main blockquote", ".doc-caption", "main pre"):
        assert selector in got, selector


def _line(text: str, at: int, style: str, end: int | None = None):
    body = f"const e = docStyles.lineEdit({json.dumps(text)}, {at}, {at if end is None else end}, {json.dumps(style)});"
    return _node(body + " return e.note ? e : [" + json.dumps(text) + ".slice(0, e.from) + e.insert + " + json.dumps(text) + ".slice(e.to), e.caret];")


def test_each_style_on_the_line_at_the_caret() -> None:
    text = "intro\n\n> old quote\n"
    at = text.index("old")
    assert _line(text, at, "heading-2")[0] == "intro\n\n## old quote\n"
    assert _line(text, at, "heading-1")[0] == "intro\n\n# old quote\n"
    assert _line(text, at, "body")[0] == "intro\n\nold quote\n"
    assert _line("## Two words\n", 3, "quote")[0] == "> Two words\n"
    assert _line("one\n", 0, "code")[0] == "```\none\n```\n"
    assert _line("Tile sizes\n", 0, "caption")[0] == "Figure: Tile sizes ^fig-tile-sizes\n"
    assert _line("Figure: Tile sizes ^fig-tile-sizes\n", 3, "body")[0] == "Tile sizes\n"
    assert _line("a ^fig-a\nA\n", 9, "caption")[0] == "a ^fig-a\nFigure: A ^fig-a-2\n"


def test_several_selected_lines_take_the_style_together() -> None:
    text = "one\n\ntwo\n"
    assert _line(text, 0, "quote", len(text))[0] == "> one\n\n> two\n"


def test_a_fence_is_left_by_body_and_refuses_other_styles() -> None:
    text = "```\ncode here\n```\n"
    assert _line(text, 6, "body")[0] == "code here\n"
    assert "code block" in _line(text, 6, "heading-1")["note"]
    assert "already" in _line(text, 6, "code")["note"]


def test_title_is_the_first_heading_at_the_top_or_it_says_so() -> None:
    assert _line("---\ntags: []\n---\n\nwords\n", 22, "title")[0] == "---\ntags: []\n---\n\n# words\n"
    assert _line("first\n\nMy name\n", 8, "title")[0] == "# My name\n\nfirst\n\n"
    assert "already has a title" in _line("# A\n\nb\n", 6, "title")["note"]
    assert "properties" in _line("---\na: b\n---\nx\n", 5, "title")["note"]


def test_the_built_in_sets_say_what_the_print_styles_say() -> None:
    got = _node("""return docStyles.STYLES.map((s) => s.id);""")
    assert got == ["title", "heading-1", "heading-2", "heading-3", "body", "quote", "caption", "code"]
    source = (JS / "documents-styles.js").read_text(encoding="utf-8")
    assert '{ name: "Plain", looks: {} }' in source and 'name: "Report"' in source and 'name: "Academic"' in source


def test_a_saved_set_goes_round_the_server_and_into_the_settings_file(client) -> None:
    sets = [{"name": "Essay", "values": {"style-body": "serif, justify", "heading-color": "#123456"}}]
    got = client.put("/preferences", json={"style_sets": sets})
    assert got.status_code == 200
    got = client.get("/preferences")
    assert got.json()["style_sets"] == sets
    got = client.get("/preferences/export")
    assert got.json()["preferences"]["style_sets"] == sets
    bad = [{"name": "Bad", "values": {"tags": "x"}}]
    got = client.put("/preferences", json={"style_sets": bad})
    assert got.status_code == 422


def _styles_xml(looks_doc: str) -> str:
    """word/styles.xml of a file made with the writer's own styles for this document."""
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    out = _node(
        f"""
      const D = new Function(DOCXSRC + ";return docx;")();
      const text = {json.dumps(looks_doc)};
      const code = {{ id: "Code", name: "Code", basedOn: "Normal", run: {{ font: "Consolas" }} }};
      const doc = new D.Document({{ styles: {{ default: docStyles.word(text, {{}}), paragraphStyles: docStyles.word.styles(text, code) }},
        sections: [{{ children: [new D.Paragraph("x")] }}] }});
      return (await D.Packer.toBase64String(doc));""",
        extra=f"const DOCXSRC_PATH = {json.dumps(str(DOCX))};\n",
    )
    import base64

    with zipfile.ZipFile(io.BytesIO(base64.b64decode(out))) as z:
        return z.read("word/styles.xml").decode("utf-8")


def test_from_word_reads_back_what_the_writer_wrote() -> None:
    values = {
        "style-title": "serif, 30pt, #1f3a5f, bold, center",
        "style-heading-1": "serif, 20pt, #1f3a5f, bold, center, rule",
        "style-heading-2": "mono, italic, right",
        "style-heading-3": "regular",
        "style-body": "sans, 13pt, #333333, justify, 1.5 lines",
        "style-quote": "serif, #555555, center, 1.15 lines",
        "style-caption": "8pt, #222222",
        "style-code": "14pt",
    }
    text = _doc(**{k.replace("-", "_"): v for k, v in values.items()})
    xml = _styles_xml(text)
    for name in ("Title", "Heading 1", "Quote", "Caption", "Code"):
        assert f'w:name w:val="{name}"' in xml, name
    got = _node(f"return docStyles.fromWord({json.dumps(xml)});", extra="")
    assert dict(got) == values


def test_from_word_of_a_file_with_nothing_chosen_says_nothing() -> None:
    assert _node(f"return docStyles.fromWord({json.dumps(_styles_xml('plain words'))});") == []


def test_from_word_on_a_word_made_stylesheet() -> None:
    def style(sid: str, name: str, based: str, run: str, para: str = "", extra: str = "") -> str:
        return (f'<w:style w:type="paragraph" {extra}w:styleId="{sid}"><w:name w:val="{name}"/>'
                + (f'<w:basedOn w:val="{based}"/>' if based else "")
                + (f"<w:pPr>{para}</w:pPr>" if para else "") + f"<w:rPr>{run}</w:rPr></w:style>")

    xml = (
        '<w:styles><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:asciiTheme="minorHAnsi"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>'
        "<w:pPrDefault/></w:docDefaults>"
        + style("Normal", "Normal", "", '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/>', '<w:jc w:val="both"/>',
                'w:default="1" ')
        + style("Heading1", "heading 1", "Base", '<w:sz w:val="36"/><w:color w:val="auto"/>')
        + style("Base", "Base", "Normal", '<w:rFonts w:ascii="Arial"/><w:b/><w:color w:val="2E74B5"/>')
        + style("Heading2", "heading 2", "Normal", '<w:b w:val="0"/><w:color w:val="C00000"/>')
        + style("Title", "Title", "Normal", '<w:rFonts w:ascii="Calibri Light"/><w:sz w:val="56"/>')
        + '<w:style w:type="character" w:styleId="Quote"><w:name w:val="Quote"/><w:rPr><w:b/></w:rPr></w:style>'
        + "</w:styles>"
    )
    got = dict(_node(f"return docStyles.fromWord({json.dumps(xml)});"))
    assert got == {
        "style-body": "serif, justify",
        "style-heading-1": "sans, 18pt, bold",
        "style-heading-2": "#c00000, regular",
    }


def test_line_spacing_is_words_own_measure() -> None:
    got = _node("""
      const css = (value) => docStyles.css(`---\\nstyle-body: "${value}"\\n---\\n`).trim();
      const xml = (spacing) => `<w:styles><w:docDefaults><w:pPrDefault><w:pPr>${spacing}</w:pPr></w:pPrDefault></w:docDefaults></w:styles>`;
      return [css("1.5 lines"), css("1 line"), css("9 lines"), ...[480, 276, 259, 278].map((line) => docStyles.fromWord(xml(`<w:spacing w:after="160" w:line="${line}" w:lineRule="auto"/>`))),
        docStyles.fromWord(xml('<w:spacing w:line="300" w:lineRule="exact"/>'))];""")
    assert "line-height: 1.8;" in got[0] and "line-height: 1.2;" in got[1] and got[2] == "", "a multiple of the font's natural line"
    assert got[3] == [["style-body", "2 lines"]], "a paper asked for in double spacing keeps it"
    assert got[4:] == [[], [], [], []], "what Word sets by itself, and an exact height, say nothing"


def test_the_older_heading_properties_are_drawn_in_edit() -> None:
    got = _node("""return docColumnsField.liveHeadings('---\\nheading-font: serif\\nheading-size: large\\nheading-color: "#c00000"\\n---\\n', ".it");""")
    assert "Georgia" in got and ".it .cm-line.cm-md-h1 { font-size: 2.16em; }" in got and "span { color: #c00000; " in got
    #: Chosen for white paper, so a dark page draws the same hue lighter; the plain colour stands first for an older browser.
    assert "color: light-dark(#c00000, oklch(from #c00000 max(l, 0.76)" in got


def test_every_surface_asks_the_styles_file() -> None:
    """Source text: the wiring has no browser here (the measured numbers are in the CHANGELOG)."""
    cols = (JS / "documents-columns.js").read_text(encoding="utf-8")
    assert "docStyles.apply(preview, fm)" in cols and "docStyles.css(text)" in cols and "docStyles.word(text, out)" in cols
    assert "docStyles.plugin(CM)" in (JS / "documents-live-table.js").read_text(encoding="utf-8")
    assert "docStyles.word.styles(text" in (JS / "documents-word.js").read_text(encoding="utf-8")
    assert "docStyles.open()" in (JS / "documents-commands.js").read_text(encoding="utf-8")
    assert "docStyles.open()" in (JS / "documents-notes.js").read_text(encoding="utf-8")
    assert "docStyles.open()" in (JS / "documents-file-kind.js").read_text(encoding="utf-8")


def test_several_properties_are_written_and_the_last_one_takes_the_block_away() -> None:
    got = _node("""
      const added = docStyles.changed("# A\\n", [["style-body", "serif, 12pt"], ["style-quote", "italic"]]);
      const moved = docStyles.changed(added, [["style-body", ""], ["style-quote", "bold"]]);
      return [added, moved, docStyles.changed(moved, [["style-quote", ""]])];""")
    assert got[0] == '---\nstyle-body: "serif, 12pt"\nstyle-quote: italic\n---\n\n# A\n', "a value with a comma or a hex is quoted, new block or old"
    assert "style-body" not in got[1] and "style-quote: bold" in got[1]
    assert got[2] == "# A\n"
