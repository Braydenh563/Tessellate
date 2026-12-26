"""Source text: the functions of the code editor's second half (Ctrl+\\) are cut out and run in node with stubs, since
the view they build needs a page; the one test that only reads says so.

Each test here was a behaviour seen wrong in the app: the half kept the last
file and typed into the next one, a blank page's first words came out scrambled
in it, its colours and wrap stayed behind, and its Tab left the editor.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _between(name: str, start: str, end: str) -> str:
    source = (JS / name).read_text(encoding="utf-8")
    at = source.index(start)
    return source[at : source.index(end, at)]


def _node(body: str):
    done = subprocess.run(
        ["node", "-e", body + "\n;console.log(JSON.stringify(out));"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


CHECK = """
const heard = {}, out = [], queued = [];
const document = { addEventListener: (name, run) => (heard[name] = run) };
globalThis.queueMicrotask = (run) => queued.push(run);
let currentDoc = { id: 1 }, type = { previewable: false };
const docFileType = () => type, docIde = { split: null, splitDoc: null };
const docIdeToggleSplit = (focus) => { docIde.split = { hasFocus: focus }; docIde.splitDoc = currentDoc?.id ?? null; };
const docIdeCloseSplit = ({ focus }) => { docIde.split = docIde.splitDoc = null; out.push(["closed", focus]); };
const hear = (name, event) => { heard[name](event); queued.splice(0).forEach((run) => run()); out.push(docIde.split && docIde.split.hasFocus); };
"""


def test_the_second_half_closes_with_its_document_and_stays_for_a_new_code_type():
    """Opening another file left the last one in the second half, and a letter typed there went into the file just
    opened. The same file read as another language is split again, with the caret in the half that had it."""
    check = _between(
        "documents-ide.js", "  function docIdeSplitCheck()", "  //: The first half's edits, into"
    )
    got = _node(
        CHECK
        + check
        + """
        docIdeToggleSplit(true); currentDoc = { id: 2 }; hear("doc-shown");
        docIdeToggleSplit(false); hear("doc-typed");
        docIde.split.hasFocus = true; hear("doc-typed");
        type = { previewable: true }; hear("doc-typed");
        """
    )
    closed = ["closed", False]
    assert got == [closed, None, closed, False, closed, True, closed, None]


def test_the_second_half_of_a_blank_page_stays_when_the_page_becomes_a_document():
    """The first letter made the document, the split took it for another one and shut, and the caret went to the
    start: "hello = 1" came out "llo = 1he"."""
    check = _between(
        "documents-ide.js", "  function docIdeSplitCheck()", "  //: The first half's edits, into"
    )
    got = _node(
        CHECK
        + check
        + """
        currentDoc = null; docIdeToggleSplit(true);
        currentDoc = { id: 7 }; hear("doc-made", { detail: currentDoc }); out.push(docIde.splitDoc);
        docIdeCloseSplit({ focus: true }); hear("doc-made", { detail: { id: 8 } }); out.push(docIde.splitDoc);
        """
    )
    assert got == [True, 7, ["closed", True], None, None]


def test_what_changes_how_the_first_half_is_drawn_changes_the_second():
    """Alt+Z wrapped the first half alone, and a theme change left the second in the last one's colours."""
    follow = _between(
        "documents-ide.js", "  function docIdeSplitFollow(update)", "  //: The keybindings sheet"
    )
    got = _node(
        """
        const out = [], currentDoc = { id: 1 }, docCmView = {}, docStr = String, wrap = {}, live = {};
        const doc = { length: 3 };
        const docIde = { sync: { of: () => "sync" }, splitDoc: 1, parts: [wrap], split: { state: { doc }, dispatch: (tr) => out.push(tr.effects?.map((e) => e.value.to)) } };
        const effect = (compartment, to) => ({ value: { compartment, to } });
        """
        + follow
        + """
        docIdeSplitFollow({ view: docCmView, docChanged: false, state: { doc },
          transactions: [{ effects: [effect(wrap, "on"), effect(live, "table"), { value: 4 }] }] });
        docIdeSplitFollow({ view: docCmView, docChanged: false, state: { doc }, transactions: [{ effects: [] }] });
        """
    )
    assert got == [["on"]]


def test_the_second_half_has_the_first_halfs_keys_hands_and_colours():
    """Tab left the editor for the status bar and the next keys went to the app; Ctrl+Shift+K deleted the line under
    the first half's caret; the default colours could not be read on the dark theme. Read from the source: the split
    is a CodeMirror view, which node has no page to build."""
    split = _between(
        "documents-ide.js", "  function docIdeToggleSplit(", "  function docIdeCloseSplit("
    )
    for part in (
        "docCmHighlight(CM),",
        "...docCmHands(CM),",
        "...docCmKeymap(CM, () => cmSurface(docIde.split)),",
    ):
        assert part in split
    assert "deleteLine(docIde.split?.hasFocus ? docIde.split : docCmView)" in (
        JS / "documents-ide.js"
    ).read_text(encoding="utf-8")
    keys = _between("documents-view.js", "function docCmKeymap(CM, surface = docSurface)", "\n}\n")
    for run in (
        "indentDocSelection(surface(), false)",
        "indentDocSelection(surface(), true)",
        "toggleDocComment(surface())",
    ):
        assert run in keys


def test_the_status_bar_reads_the_half_the_caret_is_in():
    """ "Ln 50" stayed on screen while the second half was typed in on line 2."""
    surface = _between("documents-surface.js", "  function asSurface(box)", "  // DOC-SURFACE-END")
    got = _node(
        """
        class Node { constructor(home) { this.home = home; } }
        class HTMLTextAreaElement extends Node {}
        const view = (name) => { const dom = { contains: (n) => n.home === name }; return { name, dom }; };
        const docCmView = view("first"), half = view("second"), out = [];
        const docSurface = () => "first", cmSurface = (v) => v.name;
        const window = { docIdeToggleSplit: { sweep: { split: half } } };
        """
        + surface
        + """
        asSurface.mentions = () => false; // none of these is a box a person writes in
        for (const at of ["first", "second", "elsewhere"]) out.push(asSurface(new Node(at)));
        delete window.docIdeToggleSplit; out.push(asSurface(new Node("second")), asSurface(null));
        """
    )
    assert got == ["first", "second", None, None, None]
