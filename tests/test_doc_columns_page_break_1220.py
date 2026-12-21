"""Source text: the wiring (menus, CSS, help) has no browser here; the pure text functions run in node.

L-documents-254: Columns on a selection or the whole document, and a page break command.

The pure text functions are in the DOC-BLOCKS region of documents-columns.js, so node runs them.
The rest is source text the browser sweep measured."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
COLUMNS_JS = JS / "documents-columns.js"


def _region() -> str:
    text = unwrapped(COLUMNS_JS.read_text(encoding="utf-8"))
    return text.split("// DOC-BLOCKS-BEGIN", 1)[1].split("// DOC-BLOCKS-END", 1)[0]


def _run(driver: str) -> list[dict]:
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    script = _region() + "\nconst out = [];\nconst apply = (t, e) => e ? t.slice(0, e.from) + e.insert + t.slice(e.to) : t;\n" + driver + "\nconsole.log(JSON.stringify(out));"
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, check=False)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_four_paragraphs_split_at_the_middle_blank_line():
    out = _run(r"""
const t = 'A one\n\nB two\n\nC three\n\nD four';
out.push(apply(t, docColumnsWrap(t, 0, t.length)));
""")
    assert out[0] == ":::columns\nA one\n\nB two\n:::column\nC three\n\nD four\n:::"


def test_a_partial_line_selection_wraps_whole_lines_and_leaves_the_rest():
    out = _run(r"""
const t = 'Intro\n\nA\n\nB\n\nOutro';
const from = t.indexOf('A') + 0, to = t.indexOf('B') + 1;
out.push(apply(t, docColumnsWrap(t, from, to)));
out.push(docColumnsWrap(t, 3, 3));
""")
    assert out[0] == "Intro\n\n:::columns\nA\n:::column\nB\n:::\n\nOutro"
    assert out[1] is None


def test_no_blank_line_splits_at_the_middle_line():
    out = _run(r"""
const t = 'a\nb\nc\nd';
out.push(apply(t, docColumnsWrap(t, 0, t.length)));
""")
    assert out[0] == ":::columns\na\nb\n:::column\nc\nd\n:::"


def test_a_selection_ending_at_a_line_start_leaves_that_line_out():
    out = _run(r"""
const t = 'a\n\nb\nc';
out.push(apply(t, docColumnsWrap(t, 0, 3)));
""")
    assert out[0].endswith(":::\nb\nc") and "b\n:::" not in out[0].split(":::column")[0]


def test_three_columns_remove_and_the_text_stays_in_order():
    out = _run(r"""
const t = 'x\n\n:::columns\nL1\n\nL2\n:::column\nR1\n\nR2\n:::\n\ny';
const at = t.indexOf('L2');
out.push(apply(t, docColumnsSet(t, at, 3)));
out.push(apply(t, docColumnsSet(t, at, 0)));
const two = apply(t, docColumnsSet(t, at, 2));
out.push(two === t);
const one = ':::columns\nA\n:::column\nB\n:::column\nC\n:::';
out.push(apply(one, docColumnsSet(one, 3, 2)));
out.push(docColumnsSet('plain', 2, 2));
""")
    three = out[0]
    assert three.count(":::column\n") == 2 and re.findall(r"L1|L2|R1|R2", three) == ["L1", "L2", "R1", "R2"]
    assert out[1] == "x\n\nL1\n\nL2\n\nR1\n\nR2\n\ny"
    assert out[2] is True
    assert out[3] == ":::columns\nA\n:::column\nB\n\nC\n:::"
    assert out[4] is None


def test_the_count_property_reads_two_or_three_only():
    out = _run(r"""
out.push(['2', '3', '1', '', '4', 'two', ' 2 '].map(docColumnsCount));
""")
    assert out[0] == [2, 3, 1, 1, 1, 1, 2]


def test_a_page_break_is_its_own_paragraph():
    out = _run(r"""
const ins = (t, a, b) => { const e = docPageBreakEdit(t, a, b); return t.slice(0, e.from) + e.insert + t.slice(e.to); };
out.push(ins('One\n\nTwo', 3, 3), ins('One', 3, 3), ins('', 0, 0), ins('One\nTwo', 4, 4));
""")
    assert out[0] == "One\n\n\\newpage\n\nTwo"
    assert out[1] == "One\n\n\\newpage\n\n"
    assert out[2] == "\\newpage\n\n"
    assert out[3] == "One\n\n\\newpage\n\nTwo"


def test_commands_menu_and_keys_are_wired():
    cmds = (JS / "documents-commands.js").read_text(encoding="utf-8")
    assert 'id: "columns"' in cmds and 'id: "page-break"' in cmds
    # Ctrl+Enter is a table's exit and a code file's run-cell: the page break takes no chord
    assert 'id: "page-break", icon: "ph:file-dashed", label: "Page break: what follows starts a new page when printed", keys: "none"' in cmds
    ed = (JS / "editor.js").read_text(encoding="utf-8")
    assert 'id: "columns-selection"' in ed
    # one form of page break everywhere: the markup the renderer reads
    assert "const MD_PAGE_BREAK = /^[ \\t]*\\\\newpage[ \\t]*$/;" in (JS / "markdown.js").read_text(encoding="utf-8")


def test_the_properties_panel_has_a_columns_control_and_read_view_applies_it():
    props = (JS / "documents-props.js").read_text(encoding="utf-8")
    assert "docColumnsField.propsRow" in props
    prev = (JS / "documents-preview.js").read_text(encoding="utf-8")
    assert "docColumnsField.apply(preview, fm)" in prev
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert "column-count: 2" in css and "column-count: 3" in css
    assert "break-inside: avoid" in css and "column-span: all" in css
    assert "docColumnsBlock" not in css


def test_live_draws_the_page_break_as_a_decoration():
    src = COLUMNS_JS.read_text(encoding="utf-8")
    assert "docPageBreakPlugin" in src and "cm-page-break" in src
    live = (JS / "documents-live-table.js").read_text(encoding="utf-8")
    assert "docColumnsField.pageBreak(CM)" in live


def test_html_export_sets_the_body_in_the_documents_columns() -> None:
    """L-documents-1104: `columns: 2` reaches the saved page as CSS on `main`; measured in the app (htmlCols true, print column-count 2)."""
    export = (JS / "documents-export.js").read_text(encoding="utf-8")
    assert "docExportColumnsCss(docText())" in export and "main { column-count: \" + count" in export
    assert "docColumnsApply.ofText" in (JS / "documents-columns.js").read_text(encoding="utf-8")


def test_a_line_ending_in_two_spaces_is_a_break_in_read() -> None:
    """L-documents-1105: the signature block ends its lines in two spaces; Read joined them into one line (measured: no br)."""
    tabs = (JS / "navigation-tabs.js").read_text(encoding="utf-8")
    assert '.replace(/ {2} /g, "<br>")' in tabs
