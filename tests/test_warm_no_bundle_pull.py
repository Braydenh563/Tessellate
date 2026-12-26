"""A warmed file waits for its bundle and fetches no stylesheet (L-general-109); bundles warm on intent (L-general-154).

The owner's lag log: `input 376ms ... pointerover on span.status-zone in #status-bar`
on an idle dashboard. Traced at 4x CPU (scratchpad probe, Atlas shown): the
warm-up evaluated `documents-view.js`, whose top level called
`ensureModule("library")`; that fetched the rest of the bundle at once and
`library-lazy.css`, whose `@property` restyles the whole page (2,447 elements,
373ms in one frame, a pointer move waiting behind it). The file now waits for
the bundle to be run by a real visit (`ensureModule.when`), which fetches nothing.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

_NODE = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _app_js() -> str:
    return (JS_DIR / "app.js").read_text(encoding="utf-8")


def _library_files() -> list[str]:
    block = re.search(r"^  library: \[(.*?)\]", (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8"), re.S | re.M)
    assert block, "LAZY_MODULES.library is gone from lazy-entries.js"
    return re.findall(r'"/js/([\w-]+)\.js"', block.group(1))


def test_no_warmed_file_starts_a_bundle_as_it_runs():
    """A top-level `ensureModule(` in a warmed file pulls its whole bundle and the bundle's stylesheets."""
    found = []
    for stem in _library_files():
        path = JS_DIR / f"{stem}.js"
        if not path.exists():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith("ensureModule("):
                found.append(f"{stem}.js:{number}")
    assert found == [], found


def _run(steps: str) -> list:
    app = _app_js()
    start = app.find("\nfunction ensureModule(name) {")
    assert start > 0, "ensureModule is gone from app.js"
    body = app[start : app.index("\n}\n", start) + 3] + "ensureModule.ready = new Set();\n"
    entries = (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8")
    when = re.findall(r"^ensureModule\.(?:waits|when) = .*\n", entries, re.M)
    assert len(when) == 2, "ensureModule.waits or ensureModule.when is gone from lazy-entries.js"
    body += "".join(when)
    script = (
        "const LAZY_MODULES = { library: ['/css/x.css', '/js/a.js'] };\n"
        "const lazyModuleLoads = new Map();\n"
        "const log = [];\n"
        "function lazyScript(f) { log.push(f); return Promise.resolve(true); }\n"
        "function lazyAssetStamp() { return ''; }\n"
        "function lazyFiles(files) { return files.map(lazyScript); }\n"
        + body
        + "\n(async () => {\n"
        + steps
        + "\n})();"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    return json.loads(out)


@_NODE
def test_waiting_for_a_bundle_fetches_nothing():
    out = _run(
        "let done = false;\n"
        "ensureModule.when('library').then(() => (done = true));\n"
        "await new Promise((r) => setImmediate(r));\n"
        "process.stdout.write(JSON.stringify([log, done]));"
    )
    assert out == [[], False]


@_NODE
def test_the_wait_ends_when_a_visit_runs_the_bundle():
    out = _run(
        "let done = false;\n"
        "ensureModule.when('library').then(() => (done = true));\n"
        "await ensureModule('library');\n"
        "await new Promise((r) => setImmediate(r));\n"
        "const late = await ensureModule.when('library');\n"
        "process.stdout.write(JSON.stringify([log, done, late]));"
    )
    assert out == [["/css/x.css", "/js/a.js"], True, True]


@_NODE
def test_a_stand_in_fetches_its_bundle_and_the_idle_warm_is_gone():
    """L-general-154: the idle warm-up (and its `data-warm` tag) is replaced by intent, so every stand-in call fetches."""
    app = _app_js()
    start = app.find("\nfunction installStandIns(table) {")
    assert start > 0, "installStandIns is gone from app.js"
    body = app[start : app.index("\n}\n", start) + 3]
    script = (
        "const window = globalThis; const log = [];\n"
        "function ensureModule(m) { log.push('fetch ' + m); return Promise.resolve(true); }\n"
        "function lazyLoadFailed() {}\n"
        + body
        + "installStandIns({ library: ['initMarkdownToolbars'] });\n"
        "initMarkdownToolbars();\n"
        "process.stdout.write(JSON.stringify(log));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    assert json.loads(out) == ["fetch library"]
    entries = (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8")
    assert "warmLibraryAfterInput" not in entries and "data-warm" not in app


@_NODE
def test_graph_and_library_bundles_warm_on_intent_only():
    """L-general-154: a note box's focus fetched the graph bundle and d3; only the tab's button or page starts its bundle."""
    entries = (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8")
    start = entries.index("//: `bundle` may be a function")
    body = entries[start : entries.index('warmOnFirst("focusin", "#chat-input"', start)]
    script = (
        "const log = []; const handlers = [];\n"
        "const document = { addEventListener: (t, f) => handlers.push([t, f]), removeEventListener: (t, f) => {\n"
        "  const i = handlers.findIndex((h) => h[0] === t && h[1] === f); if (i >= 0) handlers.splice(i, 1); } };\n"
        "function ensureModule(m) { log.push(m); return Promise.resolve(true); }\n"
        "const window = { loadCodeMirror: () => log.push('codemirror'), mountNoteSurface: { warm: () => log.push('first mount') } };\n"
        + body
        + "const fire = (type, sel) => handlers.filter((h) => h[0] === type).forEach((h) => h[1]({ target: { closest: (s) => s.split(', ').includes(sel) } }));\n"
        "fire('focusin', '#entry-content'); fire('pointerover', '#quick-note-text'); log.push('|');\n"
        "fire('pointerover', '#tab-btn-graph'); fire('pointerover', '#tab-btn-graph'); fire('focusin', '#tab-library');\n"
        "fire('pointerover', 'li[data-id] button[title=\"Edit this note\"]');\n"
        "setTimeout(() => setTimeout(() => process.stdout.write(JSON.stringify(log))));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    # L-ui-modernisation-335: a note's Edit button starts the editor's bundle and engine before the press;
    # L-general-465: then its first mount, which waits for an idle slot (the first open was 1.7 to 2.3 s at 4x CPU, whatever the note).
    assert json.loads(out) == ["|", "graph", "libraryList", "library", "codemirror", "first mount"]


def test_the_rehearsed_first_mount_leaves_nothing_behind():
    """L-general-465: the idle rehearsal of the edit form's editor is one view, destroyed with its shell in the same
    task (CodeMirror keeps window listeners until `destroy`), and never once a note box has mounted."""
    wiring = (JS_DIR / "documents-wiring.js").read_text(encoding="utf-8")
    start = wiring.index("function warmNoteSurface() {")
    body = wiring[start : wiring.index("\n  };\n", start)]
    assert "window.requestIdleCallback?.(() => warmNoteSurface.run(window.CM6));" in body
    assert "if (!CM || docCmBroken || noteSurfaceViews.live.size) return;" in body
    assert body.index("new CM.view.EditorView(") < body.index("} finally {") < body.index("view?.destroy();") < body.index("shell.remove();")
    assert 'NOTE_SURFACES["entry-edit-content"]' in body and "shell.inert = true;" in body
    assert "setTimeout" not in body and "requestAnimationFrame" not in body


@_NODE
def test_a_diagram_builder_door_compiles_mermaid_on_intent():
    """L-ui-modernisation-345: Mermaid's first compile (105 to 181 ms) landed after the builder's press; a row named for it starts it."""
    entries = (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8")
    start = entries.index("function warmOnLabel(")
    body = entries[start : entries.index("//: The chat turn's code", start)]
    script = (
        "const log = []; const handlers = [];\n"
        "const document = { addEventListener: (t, f) => handlers.push([t, f]), removeEventListener: (t, f) => {\n"
        "  const i = handlers.findIndex((h) => h[0] === t && h[1] === f); if (i >= 0) handlers.splice(i, 1); } };\n"
        "function ensureModule(m) { log.push(m); return Promise.resolve(true); }\n"
        "const window = { mermaidRequest: (s) => log.push('draw ' + s.split('\\n')[0]) };\n"
        + body
        + "const row = (text) => ({ target: { closest: () => ({ textContent: text }) } });\n"
        "const fire = (type, ev) => handlers.filter((h) => h[0] === type).forEach((h) => h[1](ev));\n"
        "fire('pointerover', row('Calculator')); fire('pointerover', { target: { closest: () => null } }); log.push('|');\n"
        "fire('focusin', row('ph:flow-arrow Diagram builder')); fire('pointerover', row('New diagram'));\n"
        "setTimeout(() => process.stdout.write(JSON.stringify(log)));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    assert json.loads(out) == ["|", "mermaid", "draw flowchart TD"]
