"""A document with properties opens with the caret in its words. The caret sat
on the block's hidden `---`, so Enter in the title and one letter typed made
`Z---`, and every property became a line of text."""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

DOC = "---\nstatus: draft\n---\n# One\n"


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def run(body: str):
    props = _js("documents-props.js")
    start = props.index("docFrontmatterParse.bodyStart = (text) =>")
    code = props[start : props.index(";\n", start) + 2]
    load = _js("documents-cm-load.js")
    first = load.index("docFrontmatterParse.blockMark = ")
    code += load[first : load.index("\n  };\n", first) + 6]
    view = _js("documents-view.js")
    at = view.index("docCmKeymap.home = {")
    home = view[at : view.index("\n};\n", at) + 4]
    script = f"""
let prose = true, docView = "live";
const docFileType = () => ({{ previewable: prose }});
const docFrontmatterParse = (text) => (/\\n---\\n/.test(text) ? {{ textFrom: text.indexOf("\\n---\\n") + 5 }} : null);
const docCmKeymap = {{}};
{code}
{home}
const press = (text, head) => {{
  let to = null;
  const view = {{ state: {{ doc: {{ sliceString: () => text }}, selection: {{ main: {{ head }} }} }}, dispatch: (t) => {{ to = t.selection.anchor; }} }};
  return [docCmKeymap.home.run(view), to];
}};
const DOC = {json.dumps(DOC)};
console.log(JSON.stringify((() => {{ {body} }})()));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_start_of_a_prose_document_is_past_its_properties():
    start = DOC.index("# One")
    assert run('const s = docFrontmatterParse.bodyStart; return [s(DOC), s("# One"), s("---\\nno close")];') == [start, 0, 0]


def test_a_code_file_starts_at_its_first_line():
    assert run("prose = false; return [docFrontmatterParse.bodyStart(DOC), docFrontmatterParse.bodyCaret('# a comment')];") == [0, 0]


def test_typing_starts_after_the_first_lines_marks():
    """L-documents-3250: Enter in the title then a letter made `# One` into the words "Z# One"."""
    heads = {
        "# One": "# ", "- item": "- ", "- [ ] task": "- [ ] ", "1. first": "1. ", "> - quoted": "> - ", "> [!note] Read": "> [!note] ",
        "plain # words": "", "#tag first": "", "": "", "```js\nx\n```": "```js\n", "$$\nx\n$$": "$$\n", "| a | b |": "| ", DOC: DOC[: DOC.index("One")],
    }
    got = run(f"return {json.dumps(list(heads))}.map((text) => docFrontmatterParse.bodyCaret(text));")
    assert got == [len(mark) for mark in heads.values()]


def test_ctrl_home_stops_at_the_words_then_at_the_top():
    start = DOC.index("# One")
    assert run(f"return [press(DOC, DOC.length), press(DOC, {start}), press('# One', 3)];") == [[True, start], [False, None], [False, None]]
    assert run('docView = "source"; return press(DOC, DOC.length);') == [False, None]


def test_opening_and_leaving_the_title_both_use_it():
    """The callers build the whole editor, which node cannot, so the calls are read."""
    assert "selection: { anchor: docFrontmatterParse.bodyCaret(text) }" in _js("documents-cm-load.js")
    title = _js("documents-surface.js").split('$("doc-title").addEventListener("keydown"')[1].split("\n  });")[0]
    assert len(re.findall(r"docFrontmatterParse\.bodyCaret\(docText\(\)\)", title)) == 2
    assert "anchor: 0" not in title and "setSelection(0)" not in title
