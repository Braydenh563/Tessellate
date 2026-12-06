"""The library warm-up fetches one file at a time and no stylesheet (L-general-109).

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
    block = re.search(r"^  library: \[(.*?)\]", _app_js(), re.S | re.M)
    assert block, "LAZY_MODULES.library is gone from app.js"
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
def test_a_stand_in_called_by_a_warmed_file_waits_and_fetches_nothing():
    """documents-focus.js's toolbars reached a stand-in as the warm-up ran it; that pulled the bundle (373ms, idle)."""
    app = _app_js()
    start = app.find("\nfunction installStandIns(table) {")
    assert start > 0, "installStandIns is gone from app.js"
    body = app[start : app.index("\n}\n", start) + 3]
    script = (
        "const window = globalThis; const log = [];\n"
        "const document = { currentScript: null };\n"
        "function ensureModule(m) { log.push('fetch ' + m); return Promise.resolve(true); }\n"
        "ensureModule.when = (m) => (log.push('wait ' + m), new Promise(() => {}));\n"
        "function lazyLoadFailed() {}\n"
        + body
        + "installStandIns({ library: ['initMarkdownToolbars'] });\n"
        "document.currentScript = { hasAttribute: (a) => a === 'data-warm' };\n"
        "initMarkdownToolbars();\n"
        "document.currentScript = { hasAttribute: () => false };\n"
        "initMarkdownToolbars();\n"
        "document.currentScript = null;\n"
        "initMarkdownToolbars();\n"
        "process.stdout.write(JSON.stringify(log));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    assert json.loads(out) == ["wait library", "fetch library", "fetch library"]


def test_the_warm_up_marks_each_file_it_fetches():
    """The stand-in tells a warmed file's call apart by its tag's `data-warm`, set as the warm-up appends it."""
    entries = (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8")
    assert "warmFile(files.shift())" in entries
    assert 'document.head.lastElementChild.dataset.warm = ""' in entries
    assert 'document.currentScript?.hasAttribute("data-warm") ? ensureModule.when : ensureModule' in _app_js()
