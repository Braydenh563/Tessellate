"""Source text: the editor runs in a browser the suite has not got; the sweeps measure it.

Code editor rows L-documents-164 to 175 (worker pass, 2026-12-06)."""

from __future__ import annotations

from pathlib import Path

from tessellate.core import runtable
from tests._app_js import frontend_text
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parents[1]


def _purge() -> str:
    return frontend_text("app.js").split("function purgeLockedContent()", 1)[1].split("\nasync function lockNow", 1)[0]


def test_lock_drops_the_debugger_breakpoints_key():
    # L-documents-174: lines and conditions are code; they leave with the lock.
    assert 'localStorage.removeItem("doc-debug-breakpoints")' in _purge()


def test_the_breakpoint_lane_meets_the_24_px_target():
    rules = frontend_text("documents-cm-theme-rules.js")
    lane = rules.split('".cm-debug-gutter .cm-gutterElement": {', 1)[1].split("},", 1)[0]
    assert 'width: "1.5rem"' in lane


def test_the_run_prelude_removes_frames_as_they_are_added():
    # L-documents-172: a nested frame had RTCPeerConnection back; 5 STUN packets left the sandbox.
    from tessellate.api import run_sandbox

    html = run_sandbox.RUN_SANDBOX_HTML
    #: What it does is tested in a browser (test_run_frames_3240.py); this half runs where there is none.
    assert '"(" + noFrames + ")()"' in html and "iframe,frame,object,embed" in html
    assert "noFrames" not in html[html.index("function prelude(") : html.index("function stop(")]  # a worker has no document


def test_a_rejected_promise_is_formatted_by_the_console_shim():
    # `F` lives inside the shim's closure: the handler outside it threw "F is not defined" (code-run tla, p5-error).
    from tessellate.api import run_sandbox

    html = run_sandbox.RUN_SANDBOX_HTML
    assert "'Uncaught (in promise) '+C.fmt([r])" in html and "+F(r)" not in html


def test_a_preview_type_says_preview_and_a_prefix_is_what_completes():
    # L-documents-166: the button said "Run" for a stylesheet and a drawing; `tot` offered TimeoutError.
    tools = frontend_text("documents-code-tools.js")
    #: The words moved to core/runtable.py (L-general-4516): `preview` is the title, and the button says the one word.
    shown = {ext: way.preview for ext, way in runtable.TABLE.items() if way.preview}
    # Intent kept (the design pass, 2026-12-22): a csv says Preview too, as "Table" beside "Grid" named one thing twice.
    assert set(shown) == {"css", "svg", "csv"}
    assert all(title.startswith("Preview ") and "Run" not in title for title in shown.values())
    assert "const shown = way.preview;" in tools and 'const word = shown ? "Preview" : "Run";' in tools
    assert "(shown ? `${shown} (Ctrl+Shift+Enter)`" in tools
    for name in ("documents-code.js", "documents-ide.js"):
        assert "maxRenderedOptions: 60, filterStrict: true" in frontend_text(name)
    theme = frontend_text("documents-cm-theme.js")
    box = theme.split('".cm-tooltip.cm-tooltip-autocomplete": {', 1)[1].split("},", 1)[0]
    assert "fontFamily" in box


def test_the_phone_lane_is_reserved_from_the_first_paint_286():
    """L-documents-286 replaces 167's hide-until-used: a lane that appears on the first Run moves the code by its width."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert "L-documents-286" in css
    assert ":has(.cm-debug-gutter .cm-gutterElement ~ .cm-gutterElement .cm-debug-bp, .cm-run-panel)" not in css


def test_a_clean_document_reloads_when_another_window_saved_164():
    """Coming back to the window: a moved copy is taken and said once; an unsaved edit, or an unmoved copy, is left."""
    stands = """const document = { hidden: false }, docSaveQueue = {}; let currentDoc = { id: 1, content_hash: "a" }, docDirty = false, docConflictOpen = false, docConflictPending = false;
      let now = { content_hash: "a" }; const took = [], said = [], apiJson = async () => now, docTakeTheirs = (d) => took.push(d.content_hash),
        toast = (w) => said.push(w), voiceLine = (k, w) => w;"""
    took, said = run(function("documents-save.js", "docRefreshIfMoved"), stands, """await docRefreshIfMoved(); now = { content_hash: "b" };
      docDirty = true; await docRefreshIfMoved(); docDirty = false; await docRefreshIfMoved(); await docRefreshIfMoved(true); return [took, said];""")
    assert took == ["b", "b"] and len(said) == 1, "a rename's own reload says nothing"
    source = (ROOT / "frontend" / "js" / "documents-save.js").read_text(encoding="utf-8")
    assert 'document.addEventListener("visibilitychange", docRefreshIfMoved)' in source


def test_a_big_file_waits_longer_for_its_facts_173():
    """A big file waits longer for its facts 173: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    js = (ROOT / "frontend" / "js" / "documents-scroll-status.js").read_text(encoding="utf-8")
    assert "len > 300000 ? 1500" in js.split("function docFactsDelay()", 1)[1].split("}", 1)[0]
    wiring = (ROOT / "frontend" / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    assert "for (const _ of value) chars" not in wiring


def test_a_type_change_keeps_the_title_175(client):
    made = client.post("/documents", json={"title": "note", "content": "x = 1", "file_type": "py"}).json()
    changed = client.put(f"/documents/{made['id']}", json={"title": "note", "content": "x = 1", "file_type": "js"}).json()
    assert changed["file_type"] == "js" and changed["title"] == "note"


def test_the_type_change_is_on_the_undo_stack_175():
    """The type change is on the undo stack 175: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    js = (ROOT / "frontend" / "js" / "documents-file-kind.js").read_text(encoding="utf-8")
    assert "offerUndo(`Changed the file type to" in js and "docTypeChoose(before, true)" in js
