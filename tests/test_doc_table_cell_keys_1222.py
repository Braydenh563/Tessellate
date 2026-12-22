"""The keys stay inside a Live table's cell (bug hunt, 2026-12-22).

The grid hides the pipes and the keys ran through them: Home then a word wrote in front of the row, End wrote in the
last column, a held Backspace ate the border and moved every value one column over, Delete joined the paragraph below
onto the table, `|` made a column one row had, and a press in a cell could not be dragged into a selection.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import documents_text

DOCS = documents_text()
TABLE = "| Name | Qty |\n| --- | --- |\n| Apple | 3 |\n|  | 4 |\nAfter"

#: A view with the four things the cell's keys use: the text, one selection, `lineAt`, and `dispatch`.
VIEW = """
const docView = "live";
const text0 = %s;
function makeView(text, from, to = from) {
  const view = {
    composing: false,
    state: null,
    set(next, anchor, head) {
      const starts = [0]; for (let i = 0; i < next.length; i += 1) if (next[i] === "\\n") starts.push(i + 1);
      const line = (n) => { const f = starts[n - 1]; const t = n < starts.length ? starts[n] - 1 : next.length; return { number: n, from: f, to: t, text: next.slice(f, t) }; };
      const main = { anchor, head, from: Math.min(anchor, head), to: Math.max(anchor, head), empty: anchor === head };
      this.state = { selection: { main, ranges: [main] }, sliceDoc: (a, b) => next.slice(a, b),
        doc: { length: next.length, lines: starts.length, line, sliceString: (a, b) => next.slice(a, b),
          lineAt: (at) => line(starts.filter((s) => s <= at).length) }, text: next };
    },
    dispatch({ changes = [], selection }) {
      const edits = (Array.isArray(changes) ? changes : [changes]).map((e, i) => ({ to: e.from, insert: "", ...e, i })).sort((a, b) => b.from - a.from || b.i - a.i);
      let next = this.state.text;
      for (const e of edits) next = next.slice(0, e.from) + e.insert + next.slice(e.to);
      const old = this.state.selection.main;
      const at = selection || { anchor: old.anchor };
      this.set(next, at.anchor, at.head ?? at.anchor);
    },
  };
  view.set(text, from, to);
  return view;
}
let docCmView = null;
const CM = { state: { Prec: { high: (x) => x } }, view: { EditorView: { inputHandler: { of: (f) => f } } } };
const at = (word, end) => text0.indexOf(word) + (end ? word.length : 0);
const open = (from, to) => (docCmView = makeView(text0, from, to));
const press = (key, times = 1, shift = false) => { const b = docTableKeyMove.cell.keys.find((k) => k.key === key); let took; for (let i = 0; i < times; i += 1) took = (shift ? b.shift : b.run)(docCmView); return took; };
const type = (text) => { const { from, to } = docCmView.state.selection.main; return docTableKeyMove.cell.typed(CM)(docCmView, from, to, text); };
const said = () => { const { from, to } = docCmView.state.selection.main; return [docCmView.state.text, from, to]; };
"""


def _run(body: str, table: str = TABLE):
    if not shutil.which("node"):
        pytest.skip("needs node")
    model = DOCS[DOCS.index("// DOC-TABLE-BEGIN") : DOCS.index("// DOC-TABLE-END")]
    start = DOCS.index("docTableKeyMove.cell = {")
    cell = DOCS[start : DOCS.index("//: **A click in a live-view table cell lands", start)]
    script = f"{model}\nconst docTableKeyMove = {{}};\n{cell}\n{VIEW % json.dumps(table)}\nconst out = (() => {{ {body} }})();\nconsole.log(JSON.stringify(out));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_home_and_end_go_to_the_ends_of_the_cells_words():
    apple = TABLE.index("Apple")
    assert _run(
        'open(at("pple")); const a = press("End"); const e = said()[1]; press("Home"); return [a, e, said()[1]];'
    ) == [True, apple + 5, apple]
    assert _run('open(at("pple")); press("End", 1, true); return said().slice(1);') == [
        apple + 1,
        apple + 5,
    ]


def test_backspace_and_delete_stop_at_the_cells_border():
    for key, where in (
        ("Backspace", 'at("3")'),
        ("Delete", 'at("3", true)'),
        ("Mod-Backspace", 'at("3")'),
        ("Mod-Delete", 'at("4", true)'),
    ):
        assert _run(f'open({where}); return [press("{key}"), said()[0] === text0];') == [
            True,
            True,
        ], key
    #: An empty cell too, and inside the words the key is the editor's own.
    assert _run(
        'open(at("|  | 4") + 2); return [press("Backspace"), press("Delete"), said()[0] === text0];'
    ) == [True, True, True]
    assert _run('open(at("pple")); return [press("Backspace"), press("Delete")];') == [False, False]


def test_a_row_typed_by_hand_keeps_its_pipes_as_text():
    """No closing pipe yet, or the caret after it: the person is writing the pipes."""
    table = TABLE.replace("|  | 4 |\nAfter", "| x | y")
    assert _run(
        'open(at("| y") + 2); return [press("Backspace"), type("|"), press("Home")];', table
    ) == [False, False, False]
    assert _run(
        'open(at("| 3 |", true)); return [press("Backspace"), type("|"), press("End")];'
    ) == [False, False, False]


def test_a_pipe_typed_in_a_cell_is_one_of_its_characters():
    assert _run('open(at("Apple", true)); return [type("|"), said()[0].split("\\n")[2]];') == [
        True,
        "| Apple\\| | 3 |",
    ]
    assert _run('open(at("Apple", true)); return type("x");') is False
    #: Written by hand as `\|`, it is not escaped twice.
    assert _run(
        'open(at("Apple\\\\", true)); return [type("|"), said()[0].split("\\n")[2]];',
        TABLE.replace("Apple", "Apple\\"),
    ) == [True, "| Apple\\| | 3 |"]


def test_a_selection_over_cells_clears_the_words_and_keeps_the_grid():
    rows = '.split("\\n").slice(2, 4)'
    assert _run(
        f'open(at("pple"), at("4", true)); return [press("Backspace"), said()[0]{rows}];'
    ) == [True, ["| A |  |", "|  |  |"]]
    assert _run(
        f'open(at("pple"), at("4", true)); return [type("n"), said()[0]{rows}, said()[1]];'
    ) == [True, ["| An |  |", "|  |  |"], TABLE.index("Apple") + 2]


def test_the_whole_table_or_text_past_it_is_the_editors_to_delete():
    assert _run('open(0, at("\\nAfter")); return press("Backspace");') is False
    assert _run('open(at("pple"), text0.length); return press("Delete");') is False


def test_a_press_in_a_cell_can_be_dragged_into_a_selection():
    click = DOCS[DOCS.index("function docTableCellClick(") :][:1700]
    assert 'window.addEventListener("mousemove"' in click and "anchor: pos, head" in click
    assert 'window.addEventListener("mouseup", () => letGo.abort()' in click


def test_the_editor_asks_the_cell_first():
    keys = DOCS[DOCS.index("function docCmKeymap(CM)") :]
    assert keys.index("...docTableKeyMove.cell.keys") < keys.index('key: "Mod-/"')
    assert DOCS.index("docTableKeyMove.cell.typed(CM),") < DOCS.index("docProseToolExtensions(CM),")
