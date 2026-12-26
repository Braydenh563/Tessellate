"""L-documents-2581: a keystroke in a long code file copies no whole document for the p5 check.

`docP5Source` tested `DOC_P5_SKETCH` against the whole text on every completion query,
so each key built the 10,000-line string again. The answer is remembered per rope node
(CodeMirror shares the untouched ones between edits).
"""

from tests._app_js import with_pieces
from tests.test_code_documents import _fn, _node

PRELUDE = """
let copied = 0;
const leaf = (s) => ({ children: null, toString() { copied += s.length; return s; } });
const node = (...children) => ({ children, toString() { throw new Error("whole text copied"); } });
"""


def _prelude():
    code = with_pieces("documents-code.js")
    at = code.index("const DOC_P5_SKETCH")
    pattern = code[at : code.index("\n", at)]
    harness = """
const DOC_P5_NAMES = [];
const source = docP5Source();
const found = (doc) => source({ explicit: false, state: { doc },
  matchBefore: (re) => (re.source.startsWith("\\\\.") ? null : { from: 0, to: 1 }) }) !== null;
"""
    return "\n".join([PRELUDE, pattern, _fn(code, "docP5Source"), harness])


def test_an_edit_reads_only_the_new_leaf():
    expr = """(() => {
      const a = leaf("x".repeat(100000)), b = leaf("y".repeat(100000));
      const first = found(node(node(a), node(b)));
      const before = copied;
      const second = found(node(node(a), node(leaf("z"))));
      return [first, second, copied - before];
    })()"""
    assert _node(_prelude(), expr) == [False, False, 1]


def test_a_sketch_is_found_and_forgotten_when_removed():
    expr = """(() => {
      const a = leaf("let n = 1;\\n");
      return [found(node(a, leaf("function setup() {}"))), found(node(a, leaf("gone"))),
        found(leaf("function draw () {}"))];
    })()"""
    assert _node(_prelude(), expr) == [True, False, True]
