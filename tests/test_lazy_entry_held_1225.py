"""A lazy bundle's door opens when the whole bundle is in, not when the door's own file is.

CI, 2026-12-25: Ask pressed in the app's first second threw `digestMore is not defined` (ask-compose.js had run,
ask-digest.js behind it had not), so nothing was asked and the button read Stop for good. A bundle's files run one by
one; `ensureModule.hold` (lazy-entries.js) keeps each entry point a stand-in until the last of them.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._js_run import function, run

_NODE = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _run(steps: str) -> dict:
    app = (JS_DIR / "app.js").read_text(encoding="utf-8")
    entries = (JS_DIR / "lazy-entries.js").read_text(encoding="utf-8")
    start = app.index("\nfunction installStandIns(table) {")
    held = entries.index("ensureModule.hold = (() => {")
    body = app[start : app.index("\n}\n", start) + 3] + entries[held : entries.index("\n})();\n", held) + 7]
    script = (
        "const window = globalThis; const document = { currentScript: null }; const log = [];\n"
        "const lazyModuleLoads = new Map(); let finish; function lazyLoadFailed() { log.push('failed'); }\n"
        "function ensureModule(m) {\n"
        "  if (!lazyModuleLoads.has(m)) lazyModuleLoads.set(m, new Promise((r) => (finish = () => { ensureModule.ready.add(m); ensureModule.hold(); r(true); })));\n"
        "  return lazyModuleLoads.get(m);\n}\n"
        "ensureModule.ready = new Set();\n"
        + body
        + "(async () => {\n" + steps + "\n})().catch((e) => { console.error(e); process.exit(1); });"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    return json.loads(out)


FIRST = """
installStandIns({ ask: ["askIt"] });
ensureModule("ask");
//: The first file runs, as a classic script does: a global of its own over the stand-in, calling a later file's name.
const real = function (words) { log.push(lateName(words)); return "asked"; };
window.askIt = real; askIt.menu = "kept"; ensureModule.hold();
"""


@_NODE
def test_a_call_in_the_gap_waits_for_the_files_behind_it():
    out = _run(
        FIRST
        + """
const pressed = askIt("hello");
const early = [...log];
askIt.more = "added by a later file";
window.lateName = (words) => "later " + words; finish();
const said = await pressed;
process.stdout.write(JSON.stringify({ early, log, said, back: window.askIt === real, menu: real.menu, more: real.more }));
"""
    )
    assert out == {"early": [], "log": ["later hello"], "said": "asked", "back": True, "menu": "kept", "more": "added by a later file"}


@_NODE
def test_a_call_from_a_file_as_it_loads_goes_straight_through():
    """A bundle's own load code may use an earlier file's function and its answer, as it always could."""
    out = _run(
        FIRST
        + """
window.lateName = (words) => "at load " + words;
document.currentScript = {}; const said = askIt("x"); document.currentScript = null;
process.stdout.write(JSON.stringify({ said, log }));
"""
    )
    assert out == {"said": "asked", "log": ["at load x"]}


@_NODE
def test_an_entry_with_a_front_of_its_own_is_answered_by_it_until_the_last_file():
    """CI, 2027-01-02: search.js in, its bundle not, and Ctrl+K waited where the box should have opened at once."""
    out = _run(
        """
installStandIns({ ask: ["askIt"] });
const load = window.askIt, front = (words) => (log.push("shown"), load(words));
window.askIt = front; installStandIns.doors.get("askIt").push(front);
const first = askIt("one"); ensureModule.hold();
const real = (words) => log.push("real " + words);
window.askIt = real; ensureModule.hold(); ensureModule.hold();
const second = askIt("two");
const early = [...log];
finish(); await first; await second;
process.stdout.write(JSON.stringify({ early, log, back: window.askIt === real }));
"""
    )
    assert out == {"early": ["shown", "shown"], "log": ["shown", "shown", "real one", "real two"], "back": True}


@_NODE
def test_every_script_that_lands_is_followed_by_the_hold():
    #: The real `lazyScript` and `ensureModule`, with the script elements landed by hand: the hold runs before the
    #: load is told done, also for a file that threw as it ran, and again once a bundle's last file is in.
    stands = """
    const log = [], added = [], heard = {};
    const window = { addEventListener: (type, fn) => (heard[type] = fn), removeEventListener: () => {} };
    const put = (el) => added.push(el);
    const document = { createElement: () => ({}), body: { appendChild: put }, head: { appendChild: put } };
    const lazyFileLoads = new Map(), lazyModuleLoads = new Map(), lazyAssetStamp = () => "";
    const toast = () => log.push("said"), location = {};
    const LAZY_MODULES = { pair: ["/a.js", "/b.js"] };
    """
    source = "\n".join(
        [function("app.js", "lazyScript"), function("app.js", "ensureModule")]
        + [function("lazy-entries.js", name) for name in ("lazyBundleRuns", "lazyFiles")]
    )
    seen = run(source, stands, """
    ensureModule.ready = new Set();
    lazyFiles.warm = new Map();
    ensureModule.hold = () => log.push("hold");
    const land = async (el) => { el.onload(); await new Promise((done) => setTimeout(done, 0)); return log.splice(0); };
    lazyScript("/one.js").then(() => log.push("resolved"));
    const whole = await land(added.at(-1));
    lazyScript("/threw.js").then(() => log.push("resolved"));
    heard.error({ filename: added.at(-1).src });
    const threw = await land(added.at(-1));
    added.length = 0;
    ensureModule("pair").then(() => log.push("ready " + ensureModule.ready.has("pair")));
    const first = await land(added[0]), last = await land(added[1]);
    return { whole, threw, first, last };
    """)
    assert seen == {
        "whole": ["hold", "resolved"], "threw": ["said", "hold", "resolved"], "first": ["hold"], "last": ["hold", "hold", "ready true"],
    }
