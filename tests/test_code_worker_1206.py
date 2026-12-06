"""Source text: the editor runs in a browser the suite has not got; the sweeps measure it.

Code editor rows L-documents-164 to 175 (worker pass, 2026-12-06)."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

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
    assert "new MutationObserver(function(rs)" in html and "iframe,frame,object,embed" in html
    assert "typeof document!=='undefined'" in html  # the worker shares the prelude and has no document


def test_a_rejected_promise_is_formatted_by_the_console_shim():
    # `F` lives inside the shim's closure: the handler outside it threw "F is not defined" (code-run tla, p5-error).
    from tessellate.api import run_sandbox

    html = run_sandbox.RUN_SANDBOX_HTML
    assert "'Uncaught (in promise) '+C.fmt([r])" in html and "+F(r)" not in html


def test_a_preview_type_says_preview_and_a_prefix_is_what_completes():
    # L-documents-166: the button said "Run" for a stylesheet and a drawing; `tot` offered TimeoutError.
    tools = frontend_text("documents-code-tools.js")
    shown = tools.split("docRunSyncAvailability.shown = {", 1)[1].split("};", 1)[0]
    assert 'word: "Preview"' in shown and 'word: "Table"' in shown
    assert "docRunSyncAvailability.shown[type.ext]" in tools
    for name in ("documents-code.js", "documents-ide.js"):
        assert "maxRenderedOptions: 60, filterStrict: true" in frontend_text(name)
    theme = frontend_text("documents-cm-theme.js")
    box = theme.split('".cm-tooltip.cm-tooltip-autocomplete": {', 1)[1].split("},", 1)[0]
    assert "fontFamily" in box


def test_the_phone_lane_hides_until_used_167():
    """The phone lane hides until used 167: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    block = css.split("L-documents-167", 1)[1].split("}\n}", 1)[0]
    assert "max-width: 599.98px" in block and ":has(.cm-debug-gutter .cm-gutterElement ~ .cm-gutterElement .cm-debug-bp, .cm-run-panel)" in block
    assert "width: 0;" in block and "overflow: hidden" in block


def test_a_clean_document_reloads_when_another_window_saved_164():
    """A clean document reloads when another window saved 164: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    js = (ROOT / "frontend" / "js" / "documents-save.js").read_text(encoding="utf-8")
    body = js.split("async function docRefreshIfMoved()", 1)[1].split("\n  }\n", 1)[0]
    assert "docDirty" in body and "fresh.content_hash === currentDoc.content_hash" in body
    assert 'document.addEventListener("visibilitychange", docRefreshIfMoved)' in js
    assert "docTakeTheirs(fresh)" in body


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
