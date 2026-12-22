"""Source text: runs the real app.js text in node on stubs, because the race is a script-order one no unit can time. The 3 s module warm waits for the scripts (L-world-class-955).

On a slow load the timer in app.js fired while lazy-entries.js, which defines `lazyFiles`, was
still being fetched: "ReferenceError: lazyFiles is not defined". Run in node on stubs: a page
still loading, the timer firing, then the scripts finishing.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "app.js").read_text(encoding="utf-8")

HARNESS = r"""
const vm = require("vm");
const src = process.argv[1];
const fn = (name) => { const a = src.indexOf(`function ${name}(`); let d = 0;
  for (let i = src.indexOf(") {", a) + 2; i < src.length; i++) { d += src[i] === "{"; d -= src[i] === "}"; if (!d) return src.slice(a, i + 1); } };
//: The timer is set after the parse (the L-world-class-949 lint's form): before it there is none to fire.
const timer = src.slice(src.indexOf('whenScriptsLoaded().then(() => setTimeout(() => ["quickNote"'));
const timerLine = timer.slice(0, timer.indexOf("\n"));
let fire, ready, warmed = [], errors = [];
const ctx = {
  Promise, console,
  document: { readyState: "loading", addEventListener: (e, f) => { if (e === "DOMContentLoaded") ready = f; } },
  setTimeout: (f) => { fire = f; },
  warmed, errors,
};
vm.createContext(ctx);
vm.runInContext(`function ensureModule(n) { if (typeof lazyFiles === "undefined") errors.push("lazyFiles is not defined"); warmed.push(n); }\n` + fn("whenScriptsLoaded") + "\n" + timerLine, ctx);
try { if (fire) fire(); } catch (e) { errors.push(String(e)); }
const before = warmed.length;
vm.runInContext("var lazyFiles = () => []", ctx);
ctx.document.readyState = "interactive";
ready();
Promise.resolve().then(() => Promise.resolve()).then(() => { fire(); console.log(JSON.stringify({ before, after: warmed.length, errors })); });
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_warm_timer_waits_for_lazy_entries_to_load() -> None:
    run = subprocess.run(["node", "-e", HARNESS, SRC], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-2000:]
    import json

    out = json.loads(run.stdout)
    assert out["before"] == 0 and out["errors"] == []
    # Every module the timer names, however many it names: the list grows, the order of loading must not.
    named = re.search(r"whenScriptsLoaded\(\)\.then\(\(\) => setTimeout\(\(\) => \[([^\]]*)\]", SRC).group(1)
    assert out["after"] == named.count(",") + 1 >= 10
