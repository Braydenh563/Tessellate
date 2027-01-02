"""Source text: a skeleton is left behind only by a caller, and the callers are found by reading them.

A placeholder is never left behind.

Boards in an empty space, second visit: four stayed for ever beside "No boards yet" (the hub, 2026-12-22), and a board's
note panel kept five when the notes could not be read. Every caller of `showSkeletons` now ends them on every path: it
hands over its `work`, clears in a `finally`, or awaits nothing that can throw and returns nowhere before it clears.
"""

from __future__ import annotations

import json
import re
import subprocess


from tests._skeleton_dom import needs_node, run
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


@needs_node
def test_the_shared_functions():
    out = run(
        """
(async () => {
  const list = onPage([]), out = {}, held = () => drawn(list).length;
  showSkeletons(list, 3); out.shown = held();
  timers.find(([, ms]) => ms === 20000)[0](); out.outlived = held();
  showSkeletons(list, 3, "li", Promise.reject(new Error("no"))); out.again = held();
  await new Promise((r) => setImmediate(r)); out.failed = held();
  timers.splice(0);
  showSkeletons(list, 3); arrive(list, []);
  list.appendChild(node([100, 200, 600, 0])); //: nothing drawn: the list is empty
  page.appendChild(node([0, 0, 0, 0], { cls: "empty-state" })); skeletonRemember(list);
  page.children.pop(); list.children = [];
  showSkeletons(list, 3); out.knownEmpty = held(); out.busy = !!list.ariaBusy;
  arrive(list, [node([100, 200, 600, 40])]);
  list.children = []; showSkeletons(list, 3); out.filledAgain = held();
  console.log(JSON.stringify(out));
})();
"""
    )
    assert out == {"shown": 3, "outlived": 0, "again": 3, "failed": 0, "knownEmpty": 0, "busy": True, "filledAgain": 1}


#: Who may build a placeholder: the one list helper, a page's outline, and the file pane's (no list of rows). Each takes
#: its box from `skeletonBox` (navigation-tabs.js: its own class name, and the outline's call).
HAND_DRAWN = {"notes-list-view.js": 1, "navigation-tabs.js": 2, "library-docs-images.js": 1}


def test_no_list_draws_a_placeholder_of_its_own():
    """Source read: a new list that draws its own bars has no memory of its rows (owner, 2026-12-25)."""
    draws = re.compile(r"""(className\s*=\s*|classList\.add\(|class=)["'`]skeleton(?![\w-])|(?<!function )\bskeletonBox\(""")
    found = {path.name: len(draws.findall(path.read_text(encoding="utf-8"))) for path in sorted(JS_DIR.glob("*.js"))}
    assert {name: n for name, n in found.items() if n} == HAND_DRAWN, "draw it with `showSkeletons`"


@needs_node
def test_a_block_to_the_foot_of_the_window_is_drawn_once():
    """The calendar's callers ask for eight rows; its guess is one block, and eight of them stood 6,184px tall."""
    source = frontend_text("js/page-outline.js")
    guess = source[source.index("const ROW_SHAPES = {") : source.index("\n};\n", source.index("window.skeletonGuess = ")) + 4]
    script = (
        "globalThis.window = globalThis; globalThis.innerWidth = 1440; globalThis.innerHeight = 900;\n"
        "globalThis.document = { documentElement: { dataset: {} } };\n" + guess
        + """
const list = (id) => ({ id, firstChild: {}, clientWidth: 1000, getBoundingClientRect: () => ({ top: 100 }) });
const tall = (id, n) => skeletonGuess(list(id), n).map((box) => box[3]);
process.stdout.write(JSON.stringify([tall("timeline-calendar-loading", 8), tall("timeline-cal-loading", 5), tall("timeline-table-loading", 8).length]));"""
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [[784], [784], 9]  # the table: its sort heads, then the eight rows
