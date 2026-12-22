"""Source text: the editor's functions are lifted out of the app's shared-scope files and run in node against a fake engine, as no browser runs here. L-documents-1340: a long file opens without its grammar, which comes a task later.

Measured (w-docs10, 2026-12-21, `bigopen.js` probe, 5,000-line .py, 1440, unthrottled): the
first open's task held the Lezer parse and ran 50 to 88 ms. Built without the language, the
open's `docResetDocument` fell from 34 to 11 ms and the grammar arrives in its own task.

Driven here in node with the real functions and a fake engine: the state is built with an empty
language compartment, the open's own `docCmSyncFileType` sends nothing (the 47 ms reconfigure that
a first cut still ran inside the open), and the grammar is one reconfigure in the next task,
skipped when another document opened in between. A short file keeps its grammar at build.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _fn(text: str, name: str) -> str:
    match = re.search(rf"^ *function\s+{name}\s*\(", text, re.M)
    assert match, f"{name} is missing"
    #: The body's brace: the one after the parameter list's `) {` (a parameter can destructure).
    depth, i = 0, text.index(") {", match.end()) + 2
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[match.start(): j + 1]
    raise AssertionError(name)


def _source() -> str:
    load = (JS_DIR / "documents-cm-load.js").read_text(encoding="utf-8")
    view = (JS_DIR / "documents-view.js").read_text(encoding="utf-8")
    limit = re.search(r"const DOC_LANGUAGE_DEFER_CHARS = (\d+);", load)
    assert limit, "the threshold is a named constant"
    parts = [_fn(load, n) for n in ("docCmStateBuilt", "docEolOf", "docResetDocument")]
    parts += [_fn(view, n) for n in ("docCmViewLanguage", "docCmLanguageKey", "docCmChanged", "docCmLanguageEffects")]
    return f"const DOC_LANGUAGE_DEFER_CHARS = {limit.group(1)};\nlet docEol = \"\\n\";\n" + "\n".join(parts)


DRIVER = r"""
docCmLanguageKey.grammarLate = false;
let docResetCount = 0, docHistoryOwner = null, docView = "live";
const docCmApplied = new Map(), docHistories = new Map(), log = [];
const docFileType = () => ({ ext: "py" });
const docHistoryRestore = () => {}, docSetLiveDecorations = () => {}, docCmRepaintFindings = () => {}, docFoldMarkedCallouts = () => {};
const docCmParts = { language: { of: (v) => v, reconfigure: (v) => ({ lang: v }) } };
const docCmLanguageFor = (CM, ext) => ["grammar:" + ext];
const docCmExtensions = (CM) => [docCmParts.language.of(docCmViewLanguage(CM))];
const docCmView = {
  state: null,
  setState(s) { this.state = s; log.push(["build", JSON.stringify(s.ext)]); },
  dispatch(tr) { log.push(["dispatch", JSON.stringify(tr.effects)]); },
};
const docFrontmatterParse = { bodyStart: () => 0 };
window = { CM6: { commands: {}, state: { EditorState: { create: (c) => ({ doc: c.doc, ext: c.extensions }) } } } };
function docCmSyncFileType() { const e = docCmLanguageEffects(window.CM6); if (e.length) docCmView.dispatch({ effects: e }); }
const out = {};
docResetDocument("x".repeat(DOC_LANGUAGE_DEFER_CHARS + 1), 1, { repaint: false });
docCmSyncFileType();
out.open = log.splice(0);
setTimeout(() => {
  out.later = log.splice(0);
  docResetDocument("short", 2);
  docCmSyncFileType();
  out.short = log.splice(0);
  docResetDocument("y".repeat(DOC_LANGUAGE_DEFER_CHARS + 1), 3);
  docResetDocument("short again", 4);
  setTimeout(() => { out.superseded = log.splice(0); console.log(JSON.stringify(out)); }, 5);
}, 5);
"""


@pytest.fixture(scope="module")
def run() -> dict:
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    proc = subprocess.run([node, "-e", _source() + DRIVER], capture_output=True, text=True, timeout=60, check=False)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_a_long_file_is_built_without_its_grammar_and_the_open_sends_nothing(run: dict) -> None:
    assert run["open"] == [["build", "[[]]"]]


def test_the_grammar_is_one_reconfigure_in_the_next_task(run: dict) -> None:
    assert run["later"] == [["dispatch", '[{"lang":["grammar:py"]}]']]


def test_a_short_file_keeps_its_grammar_at_build(run: dict) -> None:
    assert run["short"] == [["build", '[["grammar:py"]]']]


def test_a_deferred_grammar_is_dropped_when_another_document_opened(run: dict) -> None:
    assert run["superseded"] == [["build", "[[]]"], ["build", '[["grammar:py"]]']]


IDLE_DRIVER = r"""
let t = 0;
const performance = { now: () => t };
window = { requestIdleCallback: (cb, opts) => { t += 0; cb({ didTimeout: false, timeRemaining: () => 49.9 - t }); return 7; } };
const out = [];
docCapIdleSlices();
const first = window.requestIdleCallback;
docCapIdleSlices();
out.push(first === window.requestIdleCallback);
out.push(window.requestIdleCallback((d) => { out.push(d.timeRemaining()); t = 20; out.push(d.timeRemaining()); t = 40; out.push(d.timeRemaining()); out.push(d.didTimeout); }));
console.log(JSON.stringify(out));
"""


def test_the_engine_caps_an_idle_slice_at_thirty_ms() -> None:
    """CodeMirror's parse worker sizes its slice from `timeRemaining()`; capped, the background parse of a long file is no 50 ms task."""
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    load = (JS_DIR / "documents-cm-load.js").read_text(encoding="utf-8")
    cap = re.search(r"const DOC_IDLE_SLICE_MS = (\d+);", load)
    assert cap and int(cap.group(1)) <= 30
    source = f"const DOC_IDLE_SLICE_MS = {cap.group(1)};\n" + _fn(load, "docCapIdleSlices") + IDLE_DRIVER
    proc = subprocess.run([node, "-e", source], capture_output=True, text=True, timeout=60, check=False)
    assert proc.returncode == 0, proc.stderr
    # Wrapped once; the id passes through; 30 of 49.9 ms, then what is left of the 30, never past the browser's own.
    assert json.loads(proc.stdout) == [True, 30, 10, 0, False, 7]
    assert "docCapIdleSlices();\n        if (window.CM6) resolve(window.CM6);" in load
    assert "if (window.CM6) { docCapIdleSlices(); return" in load
