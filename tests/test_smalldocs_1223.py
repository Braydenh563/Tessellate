"""w-smalldocs-1223: small faults in documents, the answer foot, prints and connections."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_node(code: str) -> str:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60, cwd=ROOT)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_a_new_documents_first_save_keeps_no_empty_version(client):
    """L-ui-modernisation-3082: Restore of an empty version blanks the page."""
    made = client.post("/documents", json={"title": "T", "content": ""}).json()
    client.put(f"/documents/{made['id']}", json={"content": "Milk and eggs"})
    assert client.get(f"/documents/{made['id']}/revisions").json() == []


def test_the_live_view_quotes_only_the_lines_print_does():
    """L-ui-modernisation-3083: a plain line under `> Milk` was drawn quoted while editing only."""
    source = (ROOT / "frontend/js/documents-cm.js").read_text(encoding="utf-8")
    loop = source.split("// QUOTE-LINES-BEGIN")[1].split("// QUOTE-LINES-END")[0]
    js = """
    const text = "> Milk\\nEggs";
    const lineAt = (at) => { const from = text.lastIndexOf("\\n", at - 1) + 1; const to = text.indexOf("\\n", from);
      const end = to < 0 ? text.length : to; return { from, to: end, text: text.slice(from, end) }; };
    const doc = { lineAt }, node = { from: 0, to: text.length }, ranges = [];
    const Decoration = { line: () => ({ range: (at) => at }) };
    const cites = false, kind = null, cls = "q", lastLine = lineAt(0), first = lineAt(0);
    """ + loop + "\nconsole.log(JSON.stringify(ranges));"
    assert run_node(js) == "[0]"


@pytest.mark.parametrize("answer, text", [("why %% this", "==Milk== %%why % % this%% and eggs"), ("", "Milk and eggs")])
def test_comment_asks_for_the_remark_and_writes_nothing_on_cancel(answer, text):
    """L-ui-modernisation-3080: Comment wrote `==words== %%%%` into the sentence and showed no box to type in."""
    source = (ROOT / "frontend/js/documents-comments.js").read_text(encoding="utf-8")
    body = "async function docAnnotateSelection" + source.split("async function docAnnotateSelection")[1].split("\n  }\n")[0] + "\n}"
    js = f"""
    const surface = {{ text: "Milk and eggs", selection: () => ({{ from: 0, to: 4 }}), setSelectionRange() {{}} }};
    const asSurface = (b) => b, toast = () => {{}}, finishMarkdownEdit = () => {{}};
    const promptDialog = async () => {answer!r};
    const docReplaceRange = (s, from, to, put) => {{ s.text = s.text.slice(0, from) + put + s.text.slice(to); }};
    {body}
    docAnnotateSelection(surface).then(() => console.log(surface.text));
    """
    assert run_node(js) == text


def test_a_missing_picture_is_not_asked_for_again_at_every_redraw():
    """L-documents-3700: 86 requests for one absent picture in one scroll."""
    source = (ROOT / "frontend/js/documents-cm-widgets.js").read_text(encoding="utf-8")
    widget = "const failedPictures" + source.split("const failedPictures")[1].split("\n    //: **A bullet's dash")[0]
    js = """
    let asked = 0, fail;
    class WidgetType {}
    const imageOptionsFromAlt = () => ({}), imageLayout = { isVideo: () => false }, imageApplyOptions = (e) => e;
    const mediaSrc = (s) => s, replaceMissingMedia = { tile: () => "gone" };
    const document = { createElement: () => ({ set src(v) { asked += 1; }, addEventListener: (n, f) => { fail = f; }, appendChild() {}, dataset: {} }) };
    """ + widget + """
    new DocImageWidget("/nope.png", "p", true).toDOM({}); fail();
    for (let i = 0; i < 5; i += 1) new DocImageWidget("/nope.png", "p", true).toDOM({});
    console.log(asked);
    """
    assert run_node(js) == "1"
