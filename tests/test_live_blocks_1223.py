"""Source text: what is drawn is CodeMirror's, which needs a browser; the decision and the write-back run in node.

L-general-5515 (the owner, 2026-12-23): a maths block and a chart block are cards worked on in place in the note editor, not raw
markdown. `$$ x^2 $$` was never drawn there, because the space rule that keeps "$5 and $6" prose was asked of it too."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

CM = frontend_text("documents-cm.js")
FIELD = frontend_text("math-field.js")
MATH = frontend_text("documents-math.js")
CHART = frontend_text("ask-chart.js")
COLUMNS = frontend_text("documents-columns.js")


def _node(script: str) -> object:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


def _drawn(line: str) -> bool:
    """Whether the Live scan draws the `$$...$$` of `line`, by the handler's own lines."""
    looks = re.search(r"const DOC_MATH_MEANINGFUL = .*?\n}\n", MATH, re.S).group(0)
    handler = re.search(r"scan\((/\\\$\\\$\(\[.*?/g), \(match, from, to\) => \{(.*?)mathTaken\.push", CM, re.S)
    return _node(
        f"""{looks}
        const text = {json.dumps(line)};
        const doc = {{ lineAt: () => ({{ text }}) }};
        let drawn = false;
        const each = (match, from) => {{ {handler.group(2)} drawn = true; }};
        for (const m of text.matchAll({handler.group(1)})) each(m, m.index);
        console.log(JSON.stringify(drawn));"""
    )


@pytest.mark.parametrize("line", ["$$ x^2 + y^2 = z^2 $$", "$$x^2$$", "$$ 4 $$", "so $$ a^2 $$ it is"])
def test_a_display_equation_is_drawn_with_or_without_spaces(line):
    assert _drawn(line) is True


def test_doubled_dollars_around_a_price_stay_words():
    assert _drawn("from $$5, $$6 a head") is False


def test_the_equation_is_written_back_to_its_own_range_or_taken_out():
    change = re.search(r"function mathFieldChange\(.*?\n}\n", FIELD, re.S).group(0)
    got = _node(
        f"""{change}
        const text = "a\\n$$ x $$\\nb"; const span = {{ from: 2, to: 9, delim: "$$" }};
        console.log(JSON.stringify([mathFieldChange(text, span, "y"), mathFieldChange(text, span, ""), mathFieldChange("edited", span, "y")]));"""
    )
    assert got == [{"from": 2, "to": 9, "insert": "$$y$$"}, {"from": 2, "to": 9, "insert": ""}, None]


def test_the_slash_row_opens_the_field_and_a_chart_opens_its_maker():
    assert "openMathInPlace.block(t)" in frontend_text("editor.js")
    assert "docMathRender.chartField(CM)" in frontend_text("documents-live-table.js")
    assert "drawAskChart.maker.open({ text: source, onInsert:" in MATH
    assert "chartMaker.parse(text).kind" in CHART, "the maker opens on the kind the chart has"


def test_the_lines_of_a_columns_block_are_its_headings_while_it_is_written_in():
    """`:::columns` was the one block the "/" menu left as markup on the screen (L-general-5515)."""
    edges = COLUMNS[COLUMNS.index("const edges = (state, block, ranges)") : COLUMNS.index("const build = (state, tr)")]
    assert "new DocColumnsEdge(i < block.columns.length ? i + 1 : 0)" in edges
    assert "if (sel.from <= line.to && sel.to >= line.from) return;" in edges, "the caret on a line shows the line"
    assert "edges(state, block, ranges);" in COLUMNS[COLUMNS.index("const build = (state, tr)") :]
