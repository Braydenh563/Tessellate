"""Source text: the DOM half needs the running app, so it is pinned here; the pure text work runs in node. L-documents-251: footnotes renumbered in reading order, a References block, a signature block and the
print setup's first page, mirrored pages and number format. The functions are pure text, so node runs them.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "frontend" / "js" / "documents-notes.js"
PRINT = ROOT / "frontend" / "js" / "documents-print.js"

node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _region(path: Path, name: str) -> str:
    text = unwrapped(path.read_text(encoding="utf-8"))
    begin = f"// {name}-BEGIN"
    return text[text.index(begin) : text.index(f"// {name}-END")]


def _run(path: Path, region: str, expr: str):
    # the two tables the region reads live just above it in the file; the style is empty here
    prelude = 'const DOC_PRINT_MARGINS = { narrow: "12mm", normal: "20mm", wide: "28mm" }; const DOC_PRINT_STYLES = {};\n'
    script = prelude + _region(path, region) + f"\nconsole.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout.strip())


def notes(expr: str):
    return _run(NOTES, "DOC-NOTES", expr)


def css(expr: str):
    return _run(PRINT, "DOC-PRINT-CSS", expr)


@node
def test_renumber_follows_reading_order_for_marks_and_definitions_together():
    text = "A[^2] B[^1]\n\n[^1]: one\n[^2]: two"
    assert notes(f"docNotes.renumber({json.dumps(text)})") == "A[^1] B[^2]\n\n[^1]: two\n[^2]: one"


@node
def test_renumber_leaves_named_notes_and_code_alone():
    text = "x[^note] y[^3]\n\n```\n[^5] and [^6]: no\n```\n\nuse `[^7]` here\n\n[^note]: n\n[^3]: three"
    want = "x[^note] y[^1]\n\n```\n[^5] and [^6]: no\n```\n\nuse `[^7]` here\n\n[^note]: n\n[^1]: three"
    assert notes(f"docNotes.renumber({json.dumps(text)})") == want


@node
def test_renumber_numbers_a_definition_nobody_cites_after_the_cited_ones_and_is_stable():
    text = "a[^3]\n\n[^3]: x\n[^9]: y"
    once = notes(f"docNotes.renumber({json.dumps(text)})")
    assert once == "a[^1]\n\n[^1]: x\n[^2]: y"
    assert notes(f"docNotes.renumber({json.dumps(once)})") == once


@node
def test_a_definition_with_indented_lines_moves_whole():
    text = "A[^2] B[^1]\n\n[^1]: one\n    more of one\n\n[^2]: two"
    want = "A[^1] B[^2]\n\n[^1]: two\n\n[^2]: one\n    more of one"
    assert notes(f"docNotes.renumber({json.dumps(text)})") == want


@node
def test_insert_footnote_out_of_order_renumbers_and_puts_the_caret_in_the_new_definition():
    text = "First[^1] and second.\n\n[^1]: a"
    got = notes(f"docNotes.footnote({json.dumps(text)}, 0, 0)")
    assert got["value"] == "[^1]First[^2] and second.\n\n[^1]: \n[^2]: a"
    assert got["caret"] == got["value"].index("[^1]: ") + len("[^1]: ")


@node
def test_insert_footnote_in_an_empty_document_and_after_a_selection():
    got = notes('docNotes.footnote("Word", 4, 4)')
    assert got["value"] == "Word[^1]\n\n[^1]: "
    assert got["caret"] == len(got["value"])
    # a selection stays: the mark goes after it
    got = notes('docNotes.footnote("Some words here", 0, 4)')
    assert got["value"].startswith("Some[^1] words here")


@node
def test_references_lists_definitions_in_first_citation_order_and_names_a_missing_source():
    text = "See [@b] and [@a], then [@b] and [@c].\n\n[@a]: Alpha, 2020\n[@b]: Beta <https://x.org>"
    want = (
        text
        + "\n\n## References\n\n1. Beta <https://x.org>\n2. Alpha, 2020\n3. c (no source yet)\n"
    )
    assert notes(f"docNotes.references({json.dumps(text)})") == want


@node
def test_references_refresh_replaces_the_old_block_and_is_stable():
    text = "See [@a].\n\n[@a]: Alpha"
    once = notes(f"docNotes.references({json.dumps(text)})")
    assert once.count("## References") == 1
    assert notes(f"docNotes.references({json.dumps(once)})") == once
    more = once.replace("See [@a].", "See [@b] and [@a].") + "\n[@b]: Beta\n"
    twice = notes(f"docNotes.references({json.dumps(more)})")
    assert twice.count("## References") == 1
    assert twice.rstrip().endswith("1. Beta\n2. Alpha")


@node
def test_references_without_citations_or_definitions_changes_nothing():
    assert notes('docNotes.references("Plain text")') == "Plain text"


@node
def test_insert_citation_adds_the_definition_once():
    got = notes('docNotes.citation("As shown", 8, 8, "smith 2020")')
    assert got["value"] == "As shown[@smith-2020]\n\n[@smith-2020]: "
    assert got["caret"] == len(got["value"])
    again = notes(f"docNotes.citation({json.dumps(got['value'] + 'Source')}, 0, 0, \"smith-2020\")")
    assert again["value"].count("[@smith-2020]: ") == 1
    assert again["value"].startswith("[@smith-2020]As shown")
    assert again["caret"] == len("[@smith-2020]")
    assert notes("docNotes.citation('x', 0, 0, '  ')")["value"] == "x"


@node
def test_citation_keys_lists_defined_and_cited_keys_once():
    text = "[@a] [@b] [@a]\n\n[@c]: C\n```\n[@z]\n```"
    assert notes(f"docNotes.keys({json.dumps(text)})") == ["a", "b", "c"]


@node
def test_signature_block_has_the_three_lines_and_the_caret_on_the_name():
    got = notes('docNotes.signature("Dear all,", 9, 9, "Dec 20, 2026")')
    assert got["value"] == (
        "Dear all,\n\nSigned: ______________________  \nName:   \nDate: Dec 20, 2026\n"
    )
    assert got["caret"] == got["value"].index("Name: ") + len("Name: ")


BASE = {"size": "A4", "orientation": "portrait", "margin": "normal", "numbers": True,
        "firstPage": False, "mirror": False, "numberFormat": "1"}


def _page(**over):
    return css(f"docPrintPageCss({json.dumps({**BASE, **over})}, \"My title\", true)")


@node
def test_print_css_number_formats():
    assert 'content: counter(page);' in _page(numberFormat="1")
    assert "content: counter(page, lower-roman);" in _page(numberFormat="i")
    assert "content: counter(page, lower-alpha);" in _page(numberFormat="a")
    assert 'content: "Page " counter(page) " of " counter(pages);' in _page(numberFormat="of")


@node
def test_print_css_different_first_page_blanks_the_head_and_foot_of_page_one():
    plain = _page()
    assert ":first" not in plain
    first = _page(firstPage=True)
    assert "@page :first {" in first
    tail = first[first.index("@page :first"):]
    assert "@top-center { content: none; }" in tail and "@bottom-center { content: none; }" in tail


@node
def test_print_css_mirror_puts_the_number_on_the_outer_side():
    plain = _page()
    assert "@bottom-center" in plain and ":left" not in plain
    mirrored = _page(mirror=True)
    assert "@page :left { @bottom-left { content: counter(page);" in mirrored
    assert "@page :right { @bottom-right { content: counter(page);" in mirrored
    assert "@bottom-center" not in mirrored
    # with a different first page the blanked page one also loses the outer boxes
    both = _page(mirror=True, firstPage=True)
    assert "@bottom-right { content: none; }" in both[both.index("@page :first"):]


@node
def test_print_css_numbers_off_draws_no_boxes_and_no_browser_support_draws_none():
    off = _page(numbers=False, firstPage=True, mirror=True)
    assert "@bottom" not in off and "@top" not in off and ":first" not in off
    none = css(f"docPrintPageCss({json.dumps(BASE)}, \"T\", false)")
    assert "@bottom" not in none


@node
def test_print_css_escapes_the_title():
    got = css(f"docPrintPageCss({json.dumps(BASE)}, 'a \"b\"', true)")
    assert r'@top-center { content: "a \"b\";' not in got
    assert r'content: "a \"b\""' in got


def test_new_script_is_registered_with_its_siblings():
    app = (ROOT / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
    assert '"/js/documents-notes.js"' in app
    assert "documents-notes.js" in (ROOT / "tests" / "_app_js.py").read_text(encoding="utf-8")


def test_the_commands_and_rows_exist():
    commands = (ROOT / "frontend" / "js" / "documents-commands.js").read_text(encoding="utf-8")
    for ident in ("insert-footnote", "renumber-footnotes", "insert-references", "insert-citation", "insert-signature"):
        assert f'id: "{ident}"' in commands
    editor = (ROOT / "frontend" / "js" / "editor.js").read_text(encoding="utf-8")
    assert 'id: "footnote"' in editor and "docNotesRows().forEach" in editor
    rows = NOTES.read_text(encoding="utf-8")
    for ident in ("footnote-renumber", "references", "cite-key", "signature"):
        assert f'row("{ident}"' in rows


def test_the_print_dialog_has_the_three_controls_and_saves_them_with_numbers():
    export = (ROOT / "frontend" / "js" / "documents-export.js").read_text(encoding="utf-8")
    assert "docPrintExtraControls(" in export
    src = PRINT.read_text(encoding="utf-8")
    for field in ("firstPage:", "mirror:", "numberFormat:"):
        assert field in src
    for label in ("Different first page", "Mirror odd and even pages", "Number format"):
        assert label in src
