"""Source text: a skeleton is left behind only by a caller, and the callers are found by reading them.

A placeholder is never left behind.

Boards in an empty space, second visit: four stayed for ever beside "No boards yet" (the hub, 2026-12-22), and a board's
note panel kept five when the notes could not be read. Every caller of `showSkeletons` now ends them on every path: it
hands over its `work`, clears in a `finally`, or awaits nothing that can throw and returns nowhere before it clears.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

CALL = re.compile(r"(?<!function )(?<![\w.])showSkeletons\(")
#: A stale answer leaves the list to the newer render, which clears it; `waits` is a grid with a field open in it, so with
#: tiles and no placeholders.
STALE = re.compile(r"\.waits\(grid|(!==|!=) \S*(gen|Gen|renders|token|\.n|Ask)\b")
SAFE = re.compile(r"\.catch\(|loadSurface\(|lazyScript\(|ensureModule\(|loadDocTypeTable\(|loadMapBoardIndex\(")
#: No clear in the same function: who ends them instead.
ENDED_ELSEWHERE = {
    ("chat.js", "suggest"): "chatEmptySettle, at the next tick or at 3s",
    ("library-selectbars.js", '$("library-boards-grid")'): "renderLibraryBoardsGallery (boards-gallery.js)",
    ("notes-list-view.js", "list"): "renderEntries, or surfaceFailed",
    ("settings.js", '$("models-skeleton")'): "status-settings.js, up or down",
    ("status-settings.js", '$("models-skeleton")'): "the next status answer, up or down",
    ("timeline-calendar.js", "loading"): "its own box, removed whole",
    ("whiteboard-library.js", 'document.getElementById("wb-lib-list")'): "wbRenderLibrary, or surfaceFailed",
    ("dashboard.js", "body"): "done, at the widget's end, its failure or its stall",
}


def _args(source: str, at: int) -> list[str]:
    depth, start, out = 0, at, []
    for i in range(at, len(source)):
        c = source[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return [*out, source[start:i].strip()]
            depth -= 1
        elif c == "," and depth == 0:
            out.append(source[start:i].strip())
            start = i + 1
    raise AssertionError("unclosed call")


def _faults(name: str, source: str) -> list[str]:
    code = re.sub(r"(?m)^\s*//.*$", "", source)
    faults = []
    for call in CALL.finditer(code):
        args = _args(code, call.end())
        if len(args) > 3 or (name, args[0]) in ENDED_ELSEWHERE:
            continue
        where = f"{name}: showSkeletons({args[0]})"
        rest = code[call.end() :]
        end = rest.find(f"clearSkeletons({args[0]})")
        if end < 0:
            faults.append(f"{where} is never cleared")
            continue
        between = rest[:end]
        body, _, after = rest[end:].partition("} catch")
        handler = after.partition("{")[2].partition("}")[0]
        caught = re.search(r"\btry \{", between) and not set(body) & set("{}") and f"clearSkeletons({args[0]}" in handler
        if caught or re.search(r"finally \{[^}]*$", between) or ".finally(" in between[-60:]:
            continue
        for statement in between.split(";"):
            if "await" in statement and not SAFE.search(statement):
                faults.append(f"{where}: `{' '.join(statement.split())[:80]}` can throw past the clear")
            if re.search(r"\breturn\b", statement) and "=> " not in statement and not STALE.search(statement):
                faults.append(f"{where}: `{' '.join(statement.split())[:80]}` returns before the clear")
    return faults


def test_every_caller_ends_its_placeholders_on_every_path():
    faults = [f for path in sorted(JS_DIR.glob("*.js")) for f in _faults(path.name, path.read_text(encoding="utf-8"))]
    assert not faults, "hand `showSkeletons` the load as `work`, or clear in a `finally`:\n  " + "\n  ".join(faults)


def test_the_check_sees_a_leak():
    assert _faults("x.js", "showSkeletons(list); const a = await read(); clearSkeletons(list);")
    assert _faults("x.js", "showSkeletons(list); if (same) return; clearSkeletons(list);")
    assert _faults("x.js", "showSkeletons(list);")
    assert not _faults("x.js", "showSkeletons(list, 3, 'li', work);")


def test_a_failed_load_takes_its_placeholders_with_it():
    body = frontend_text("js/load-failed.js").split("function surfaceFailed(", 1)[1]
    assert body.index("clearSkeletons(list)") < body.index("_surfaceFailedContents.has(el)")


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the shared functions")
def test_the_shared_functions():
    show = "function showSkeletons" + frontend_text("js/notes-list-view.js").split("function showSkeletons", 1)[1].split("\n}\n", 1)[0] + "\n}\n"
    load = frontend_text("js/notes-list-load.js")
    clear = "function skeletonRemember" + load.split("function skeletonRemember", 1)[1].split("/* ---", 1)[0].split("\nfunction clearSkeletons", 1)[0]
    clear += "\nfunction clearSkeletons" + load.split("\nfunction clearSkeletons", 1)[1].split("\n}\n", 1)[0] + "\n}\n"
    script = (
        """
let store = {}, idle = [], timers = [], empty = false;
const prefs = { get: () => "", json: () => store, setJSON: (k, v) => { store = JSON.parse(JSON.stringify(v)); } };
const activeSpaceId = () => "all", innerHeight = 900, pageArrives = { over: () => null }, resizeNextFrame = () => {};
const requestIdleCallback = (f) => idle.push(f), setTimeout = (f, ms) => timers.push([f, ms]);
const window = { requestIdleCallback };
const kid = (cls, list) => ({ className: cls, style: {}, setAttribute() {}, isConnected: true, offsetHeight: 40,
  matches: (s) => s.includes("." + el_(cls)), getBoundingClientRect: () => ({ top: 0, bottom: 40 }), remove() { list.children = list.children.filter((c) => c !== this); this.isConnected = false; } });
const el_ = (c) => c;
const list = { id: "x", children: [], ariaBusy: null, classList: { add() {}, remove() {}, contains: () => false },
  setAttribute() { this.ariaBusy = "true"; }, removeAttribute() { this.ariaBusy = null; },
  appendChild(e) { this.children.push(e); }, querySelectorAll() { return this.children.filter((c) => c.className === "skeleton"); },
  parentElement: { querySelector: (s) => (empty && !s.includes(":scope") ? {} : null) } };
const document = { createElement: () => kid("skeleton", list) };
const afterFrames = () => {};
const held = () => list.children.length;
"""
        + show
        + clear
        + """
showSkeletons.most = 20000;
(async () => {
  const out = {};
  showSkeletons(list, 3); out.shown = held();
  timers.find(([, ms]) => ms === 20000)[0](); out.outlived = held();
  showSkeletons(list, 3, "li", Promise.reject(new Error("no"))); out.again = held();
  await new Promise((r) => setImmediate(r)); out.failed = held();
  empty = true; showSkeletons(list, 3); clearSkeletons(list); idle.splice(0).forEach((f) => f());
  showSkeletons(list, 3); out.knownEmpty = held(); out.busy = !!list.ariaBusy;
  empty = false; clearSkeletons(list); list.children = [kid("row", list)]; idle.splice(0).forEach((f) => f());
  list.children = []; showSkeletons(list, 3); out.filledAgain = held();
  console.log(JSON.stringify(out));
})();
"""
    )
    ran = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    assert json.loads(ran.stdout) == {
        "shown": 3, "outlived": 0, "again": 3, "failed": 0, "knownEmpty": 0, "busy": True, "filledAgain": 1,
    }
