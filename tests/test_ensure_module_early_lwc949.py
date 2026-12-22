"""Source text: the boot order lives in index.html and a timer fires only in a page, so the statement is lifted and run under node.

L-world-class-949: a boot script's timer may not reach ensureModule before lazy-entries.js has run.

app.js's 3 s warm-up (quick-note outbox, search, notifications and seven more) called ensureModule,
which needs `lazyFiles` from lazy-entries.js, a later classic script. On a slow boot the timer fired
first: PAGEERROR 'lazyFiles is not defined', and the outbox was not warmed for when the server goes.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _boot_scripts_before_lazy_entries() -> list[str]:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    names = re.findall(r'<script src="/js/([\w-]+\.js)\?v=', html)
    return names[: names.index("lazy-entries.js")]


def _top_level_statements(text: str) -> list[str]:
    """Each statement that starts at column 0, with its indented lines and closing brace."""
    out: list[list[str]] = []
    for line in text.splitlines():
        if line and not line[0].isspace() and not line.startswith(("}", ")", "]", "//")):
            out.append([line])
        elif out:
            out[-1].append(line)
    return ["\n".join(s) for s in out]


def test_no_early_script_times_ensure_module_before_the_parse() -> None:
    bad = []
    for name in _boot_scripts_before_lazy_entries():
        for stmt in _top_level_statements((JS / name).read_text(encoding="utf-8")):
            if stmt.startswith("setTimeout(") and "ensureModule" in stmt:
                bad.append(f"{name}: {stmt[:60]}")
    assert not bad, (
        f"top-level timer reaches ensureModule before lazy-entries.js may have run: {bad}"
    )


def test_the_warm_up_waits_for_the_parse_under_node() -> None:
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        pytest.skip("node is not installed")
    text = (JS / "app.js").read_text(encoding="utf-8")
    when = re.search(r"(?m)^function whenScriptsLoaded\(.*?\n}\n", text, re.S).group(0)
    warm = next(
        s
        for s in _top_level_statements(text)
        if '"quickNote", "quickAdd"' in s and "forEach(ensureModule)" in s
    )
    script = (
        """
const listeners = [], timers = [], asked = [];
const document = { readyState: "loading", addEventListener: (t, fn) => listeners.push([t, fn]) };
const setTimeout = (fn) => timers.push(fn);
function ensureModule(name) { asked.push(name); return lazyFiles([name]); }
"""
        + when
        + warm
        + """
(async () => {
  const out = {};
  await new Promise((r) => setImmediate(r));
  try { timers.splice(0).forEach((fn) => fn()); out.early = "ok"; } catch (e) { out.early = String(e); }
  globalThis.lazyFiles = (files) => files.map(() => Promise.resolve(true));
  document.readyState = "interactive";
  listeners.filter(([t]) => t === "DOMContentLoaded").forEach(([, fn]) => fn());
  await new Promise((r) => setImmediate(r));
  timers.splice(0).forEach((fn) => fn());
  out.asked = asked.length;
  out.outbox = asked.includes("quickNote");
  console.log(JSON.stringify(out));
})();
"""
    )
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout.strip().splitlines()[-1]) == {
        "early": "ok",
        "asked": warm.count('", "') + 1,  # every module the warm-up names
        "outbox": True,
    }
