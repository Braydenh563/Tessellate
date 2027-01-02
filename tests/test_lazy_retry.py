"""A failed lazy load is not cached (notes audit 1031, N41).

Offline, `lazyScript` resolved false and the Map kept that answer, so the
capture bar stayed dead until a reload. The loader drops a failed file (and a
failed module), and the capture bar says why instead of throwing.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
NOTES = frontend_text("notes-list.js")
#: `lazyFiles` (a bundle's scripts, one request per run) lives in lazy-entries.js, which loads straight after app.js.
ENTRIES = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")

node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")

HARNESS = """
const src = require('fs').readFileSync(process.argv[2], 'utf8');
const grab = (start, end) => src.slice(src.indexOf(start), src.indexOf(end));
const code = grab('const lazyFileLoads', 'const LAZY_UNUSED_END');
let online = false, appended = [];
const document = { head: { appendChild(el) { appended.push(el); setTimeout(() => (online ? el.onload() : el.onerror()), 0); el._in = true; } },
  createElement: () => ({ remove() { this._in = false; } }) };
const window = { addEventListener() {}, removeEventListener() {} };
const lazyAssetStamp = () => '';
const LAZY_MODULES = { m: ['/js/a.js', '/js/b.js'] };
const lazyModuleLoads = new Map();
eval(code + ';globalThis.lazyScript = lazyScript; globalThis.ensureModule = ensureModule;');
(async () => {
  const first = await lazyScript('/js/a.js');
  online = true;
  const second = await lazyScript('/js/a.js');
  const mod1 = await (online = false, ensureModule('m'));
  online = true;
  const mod2 = await ensureModule('m');
  console.log(JSON.stringify({ first, second, mod1, mod2, leftover: appended.filter((e) => e._in).length, total: appended.length }));
})();
"""


@node
def test_a_failed_load_is_retried_and_leaves_no_dead_tag(tmp_path):
    marker = "const LAZY_UNUSED_END"
    text = APP.replace("function ensureModule(name) {", "function ensureModule(name) {", 1)
    end = text.index("//: **The note editor's door, kept at boot.**")
    patched = tmp_path / "app-slice.js"
    loader = ENTRIES[ENTRIES.index("function lazyBundleRuns(") :]
    patched.write_text(text[:end] + "\n" + loader + "\n" + marker + "\n", encoding="utf-8")
    runner = tmp_path / "run.js"
    runner.write_text(HARNESS, encoding="utf-8")
    out = subprocess.run(["node", str(runner), str(patched)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["first"] is False
    assert got["second"] is True, "a failed file must be fetched again"
    assert got["mod1"] is False
    assert got["mod2"] is True, "a failed module must be fetched again"
    assert got["leftover"] == 2, "failed tags are removed; only the two good ones stay"


def test_the_capture_bar_checks_the_load_and_says_why():
    block = NOTES[NOTES.index("The capture bar's card is the lazy capture-card.js") :][:3500]  # the picture pick (`captureBarPick`) grew the block between the comment and the load check
    # said once per press, not per keystroke (INBOX 1592: the check is inline in `captureBar`, one global fewer)
    assert 'else if (event.type !== "input") lazyLoadFailed("The capture bar");' in block
    assert 'ensureModule("captureCard")' in block


#: The table is lazy-entries.js's, the next script: a press that lands between the two waits for it (L-general-7881).
EARLY = """
const src = require('fs').readFileSync(process.argv[2], 'utf8');
const code = src.slice(src.indexOf('function whenScriptsLoaded()'), src.indexOf('ensureModule.ready = new Set();'));
let ready;
const document = { readyState: 'loading', addEventListener: (type, fn) => (ready = fn) };
const lazyModuleLoads = new Map(), lazyFiles = (files) => files.map(() => Promise.resolve(true));
eval(code.replace('const TAB_MODULES', 'var TAB_MODULES') + `
  ensureModule.ready = new Set();
  const early = ensureModule('m');
  const LAZY_MODULES = { m: ['/js/a.js'] };
  document.readyState = 'interactive';
  ready();
  early.then((ok) => console.log(JSON.stringify(ok)));
`);
"""


@node
def test_a_bundle_asked_for_before_the_table_arrives_is_still_loaded(tmp_path):
    runner = tmp_path / "early.js"
    runner.write_text(EARLY, encoding="utf-8")
    out = subprocess.run(["node", str(runner), str(ROOT / "frontend" / "js" / "app.js")], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) is True


@node
def test_a_table_that_never_came_answers_no_rather_than_asking_for_ever(tmp_path):
    script = EARLY.split("eval(")[0].replace("'loading'", "'complete'") + (
        "eval(code.replace('const TAB_MODULES', 'var TAB_MODULES') + `ensureModule.ready = new Set();"
        " ensureModule('m').then((ok) => console.log(JSON.stringify(ok))); const LAZY_MODULES = {};`);"
    )
    (tmp_path / "never.js").write_text(script, encoding="utf-8")
    out = subprocess.run(["node", str(tmp_path / "never.js"), str(ROOT / "frontend" / "js" / "app.js")], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) is False
