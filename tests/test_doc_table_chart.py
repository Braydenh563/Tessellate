"""Source text: the chart is a markdown fence built by pure string work, so it is run in node from the table region; the menu row and help are read as text (the render is measured in CHANGELOG).

"Chart this table" in a document (L-general-727)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import documents_text
from tests.test_doc_tables import table_model_source

_DRIVER = r"""
const out = {};
const build = (text) => {
  const table = docTableParse(text, 0);
  const edits = docTableParse.chart({ text, table });
  return edits && { edits, text: docTableApplyEdits(text, edits) };
};
out.one = build("| Month | Sales |\n| --- | --- |\n| Jan | 1,200 |\n| Feb | $900 |\n| Total | =SUM(B) |\n\nAfter.");
out.two = build("| Q | Units | Cost |\n| --- | --- | --- |\n| a \"x\" | 3 | 4.5 |\n| b | n/a | 6 |");
out.words = build("| a | b |\n| --- | --- |\n| x | y |");
out.single = build("| a |\n| --- |\n| 1 |");
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not available")
    script = tmp_path_factory.mktemp("chart") / "run.js"
    script.write_text(table_model_source() + _DRIVER, encoding="utf-8")
    done = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_one_number_column_is_bars_and_a_formula_row_is_left_out(built):
    text = built["one"]["text"]
    assert text.startswith("| Month | Sales |")
    assert '    x-axis ["Jan", "Feb"]' in text and "    bar [1200, 900]" in text
    assert '    y-axis "Sales"' in text and "```mermaid\nxychart-beta" in text
    assert text.endswith("```\n\nAfter."), "the table's own text and the paragraph after it are kept, one blank line apart"


def test_more_number_columns_are_lines_and_a_quote_in_a_label_is_softened(built):
    text = built["two"]["text"]
    assert '    x-axis ["a \'x\'", "b"]' in text
    assert "    bar [3, 0]" in text and "    line [4.5, 6]" in text, "a word in a number column counts as 0"
    assert '    y-axis "Value"' in text


def test_a_table_with_no_numbers_gets_no_chart(built):
    assert built["words"] is None and built["single"] is None


def test_the_table_menu_offers_it_and_help_says_so():
    menu = documents_text()
    assert 'id: "chart"' in menu and "Chart this table" in menu and "docTableParse.chart(context)" in menu
    from tessellate.ai import help_topics_core

    assert "Chart this table" in Path(help_topics_core.__file__).read_text(encoding="utf-8")
