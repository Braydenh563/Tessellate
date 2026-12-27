"""What a frontend script puts in the one shared scope (ranked row 37a).

A classic script's top-level `function`, `let`, `var`, `const` and `class`
are globals every other script can call or overwrite. A script wrapped whole
in one closure (`(() => {` on its first code line, `})();` on its last) keeps
its names to itself and puts on `window` only what its foot lists:

    Object.assign(window, { renderEmbedChoices });

Not named `test_*.py` on purpose, as `_app_js.py` and `_repo_files.py`.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from tessellate.api.asset_strip import strip_js_comments

_OPEN = re.compile(r"^\(\(\) => \{$")
_CLOSE = re.compile(r"^\}\)\(\);$")
_EXPORT = re.compile(r"^  Object\.assign\(window, \{ ([\w$, ]+) \}\);$", re.M)
_WINDOW_SET = re.compile(r"^  window\.([A-Za-z_$][\w$]*) =", re.M)
_TOP_LEVEL = re.compile(
    r"^(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)|^(?:let|var|const|class)\s+([A-Za-z_$][\w$]*)",
    re.M,
)


_EXPORTED = re.compile(r"^export (?=(?:async )?(?:function|const|let|class)\b)", re.M)
_EXPORTED_NAME = re.compile(r"^export (?:async )?(?:function\s*\*?|const|let|class)\s+([A-Za-z_$][\w$]*)", re.M)


def is_module(source: str) -> bool:
    """A real ES module (lazy-entries.js `lazyScript.modules`): it exports at top
    level, and only what it exports reaches `window`."""
    return bool(_EXPORTED.search(source))


def is_wrapped(source: str) -> bool:
    """The whole script is one closure: nothing but comments before its opening
    line, nothing after its closing one."""
    lines = [line for line in strip_js_comments(source).split("\n") if line.strip()]
    return bool(lines) and bool(_OPEN.match(lines[0])) and bool(_CLOSE.match(lines[-1]))


def listed(source: str) -> set[str]:
    """The names a wrapped script's `Object.assign(window, {...})` foot lists."""
    if not is_wrapped(source):
        return set()
    return {n.strip() for match in _EXPORT.findall(source) for n in match.split(",")} - {""}


def exported(source: str) -> set[str]:
    """Every name a wrapped script puts on `window`: its listed foot, and a
    namespace object set whole (`window.SketchPad = {...}`)."""
    if not is_wrapped(source):
        return set()
    return listed(source) | set(_WINDOW_SET.findall(source))


def global_names(source: str) -> set[str]:
    """What the script adds to the shared scope: a wrapped script's exports,
    any other script's top-level declarations."""
    if is_wrapped(source):
        return exported(source)
    if is_module(source):
        return set(_EXPORTED_NAME.findall(source))
    return {a or b for a, b in _TOP_LEVEL.findall(strip_js_comments(source))}


def template_lines(src: str) -> set[int]:
    """The 0-based lines that begin inside a multi-line template literal: a wrapper
    indents the code, never a string's own text."""
    inside = set()
    stack = []
    i = 0
    line = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            if stack and stack[-1] == "T":
                inside.add(line)
            i += 1
            continue
        top = stack[-1] if stack else None
        if top == "T":
            if c == "\\":
                i += 2
                continue
            if c == "`":
                stack.pop()
            elif c == "$" and src[i + 1 : i + 2] == "{":
                stack.append("B")
                i += 1
            i += 1
            continue
        if c == "/" and src[i + 1 : i + 2] == "/":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if c == "/" and src[i + 1 : i + 2] == "*":
            j = src.index("*/", i + 2)
            line += src.count("\n", i, j)
            i = j + 2
            continue
        before = src[max(0, i - 200) : i].rstrip() if c == "/" else ""
        #: After an arrow too: `(line) => /["']/` was read as a division and its quote as a string's.
        if c == "/" and (before[-1:] in "(,=:[!&|?{};+" or before.endswith("=>")) or (c == "/" and not src[:i].strip()):
            # a regex literal: its quotes and backticks are not string starts
            j = i + 1
            in_class = False
            while src[j] != "\n" and (in_class or src[j] != "/"):
                if src[j] == "\\":
                    j += 1
                elif src[j] == "[":
                    in_class = True
                elif src[j] == "]":
                    in_class = False
                j += 1
            i = j + 1
            continue
        if c in "'\"":
            j = i + 1
            while src[j] != c:
                if src[j] == "\\":
                    j += 1
                j += 1
            i = j + 1
            continue
        if c == "`":
            stack.append("T")
        elif c == "{" and top == "B":
            stack.append("B")
        elif c == "}" and top == "B":
            stack.pop()
        i += 1
    return inside


#: One result per distinct script text, keyed by its digest (not the text, which would keep a second
#: copy alive): about 400 modules unwrap the same scripts, and each held its own result (98 MB a worker).
_UNWRAPPED: dict[bytes, str] = {}


def unwrapped(source: str) -> str:
    """The shared copy of `_unwrapped(source)`."""
    key = hashlib.blake2b(source.encode("utf-8", "surrogatepass"), digest_size=20).digest()
    hit = _UNWRAPPED.get(key)
    if hit is None:
        hit = _UNWRAPPED[key] = _unwrapped(source)
    return hit


def _unwrapped(source: str) -> str:
    """A wrapped script's text as it was before it was wrapped: the closure
    lines off and the two-space indent taken back (not inside a template
    literal, which the wrapper never indented), so a test that slices a
    function by its head and `\n}\n` tail, or runs it in a vm and calls a
    private name, checks the same code. Any other script is returned as it is.
    Only the wrapper changed, so nothing a test asserts is weaker; the closure
    itself is covered by the ratchet. The foot's `Object.assign(window, ...)`
    goes too: unwrapped, every name is a global already."""
    if is_module(source):
        #: As a classic script would declare them, for a test that runs or slices the code.
        return _EXPORTED.sub("", source)
    if not is_wrapped(source):
        return source
    lines = source.split("\n")
    first = next(i for i, line in enumerate(lines) if _OPEN.match(line))
    last = max(i for i, line in enumerate(lines) if _CLOSE.match(line))
    inside = template_lines(source)
    body = [
        line if n in inside or not line.startswith("  ") else line[2:]
        for n, line in enumerate(lines)
        if first < n < last
    ]
    body = [
        line for line in body if not re.match(r"Object\.assign\(window, \{ [\w$, ]+ \}\);$", line)
    ]
    if _KIT_LINE in source:
        body = _without_kit(body)
    if _SC_LINE in source:
        body = _without_sc_kit(body)
    return _without_avatar_kit("\n".join([*lines[:first], *body, *lines[last + 1 :]]))


#: The character files share one `window.AvatarKit` (L-world-class-914). Unwrapped, they read as the one closure they were
#: carved from: the kit's plumbing lines go, `window.AvatarKit.st`'s entries become the `let`s they were, and `K.name` and
#: `kst.name` are `name` again, so a test that slices a function or runs the joined files in a vm checks the same code.
_AVATAR_KIT_LINES = re.compile(r"^(?:const K = window\.AvatarKit;|const kst = K\.st;|const \{[^}]*\} = K;|Object\.assign\(K, \{[^}]*\}\);)$", re.M)
_AVATAR_KIT_STATE = re.compile(r"^window\.AvatarKit = \{\n  st: \{\n(.*?)\n  \},\n\};$", re.M | re.S)


def _without_avatar_kit(text: str) -> str:
    if "const K = window.AvatarKit;" not in text:
        return text
    text = _AVATAR_KIT_STATE.sub(
        lambda m: "\n".join(re.sub(r"^\s+([\w$]+): (.*),$", r"let \1 = \2;", row) for row in m.group(1).split("\n")),
        text,
    )
    text = _AVATAR_KIT_LINES.sub("", text)
    return re.sub(r"\b(?:K|kst)\.(?=[A-Za-z_$])", "", text)


#: The graph canvas is one kit shared by `graph-canvas*.js` (L-world-class-914): a sibling reaches
#: another's function as `GC.name` (or destructures it from the kit at its top) and the three `let`s two
#: files both write live on `GC.s`. Unwrapped, the text reads as the one closure it was, so a test that
#: slices a function or asserts what a body does or does not call checks the same code.
_KIT_LINE = "const GC = window.GraphCanvasKit;"
_KIT_DECL = re.compile(r"^(?:window\.GraphCanvasKit = \{ s: \{\} \};|const GC = window\.GraphCanvasKit;|const \{ [\w$, ]+ \} = GC;|Object\.assign\(GC, \{ [\w$, ]+ \}\);)$")


def _without_kit(body: list[str]) -> list[str]:
    text = "\n".join(line for line in body if not _KIT_DECL.match(line))
    text = re.sub(r"^GC\.s\.(gcTokens|graphPaneSurface|graphPaneShownId) = ", r"let \1 = ", text, flags=re.M)
    text = re.sub(r"\bGC\.s\.", "", text)
    text = re.sub(r"\b([\w$]+): GC\.\1\b", r"\1", text)
    text = re.sub(r"\bGC\.(?=[A-Za-z_$])", "", text)
    return text.split("\n")


#: The Settings listeners are one kit too (`settings-controls*.js`, L-world-class-914): a sibling reaches
#: another's function as `SC.name` or destructures it from `SettingsControlsKit` at its top.
_SC_LINE = "const SC = window.SettingsControlsKit;"
_SC_DECL = re.compile(r"^\s*(?:window\.SettingsControlsKit \|\|= \{\};|const SC = window\.SettingsControlsKit;|const \{ [\w$, ]+ \} = SC;|Object\.assign\(SC, \{ [\w$, ]+ \}\);)$")


def _without_sc_kit(body: list[str]) -> list[str]:
    text = "\n".join(line for line in body if not _SC_DECL.match(line))
    text = re.sub(r"\b([\w$]+): SC\.\1\b", r"\1", text)
    text = re.sub(r"\bSC\.(?=[A-Za-z_$])", "", text)
    return text.split("\n")


#: A script carved into sibling files that load right after it and attach to its names (LEDGER L624, the 800-line bar):
#: a test that means "the file's code" reads the parent and its siblings joined, as it read the one file before the carve.
SPLIT_SIBLINGS = {"atlas-life.js": ("atlas-flat.js", "atlas-morph.js", "atlas-props.js"), "atlas-motion.js": ("atlas-toss.js",), "menus.js": ("menus-help.js",), "app-palette.js": ("palette-utility.js",), "atlas.js": ("atlas-classic.js",), "whiteboard-view.js": ("whiteboard-cull.js",), "whiteboard-map-more.js": ("whiteboard-map-grammar.js",), "whiteboard-map-radial.js": ("whiteboard-map-chrome.js",), "whiteboard-map-edges.js": ("whiteboard-map-ribbons.js",), "whiteboard-handles.js": ("whiteboard-path-move.js",), "whiteboard-map-strip.js": ("whiteboard-map-multi.js",), "whiteboard-map-record.js": ("whiteboard-map-crosslink.js",), "whiteboard-ctxmenu.js": ("whiteboard-ctxmenu-wire.js",), "documents-commands.js": ("documents-block-move.js",), "documents-wiring.js": ("documents-format-bar.js",), "reveal-targets.js": ("shortcut-sheet.js", "shortcut-fixed.js"), "help-chat.js": ("help-chat-stream.js",), "whiteboard-commands.js": ("whiteboard-help-sheet.js",), "whiteboard-export.js": ("whiteboard-map-propose.js",), "library.js": ("library-media-select.js",), "panel-movable.js": ("panel-stacking.js",)}



#: L-general-111 folded fourteen L624 siblings whole into small files of the same lazy pack (the boards
#: pack's request count): each sits after a `// Folded in whole from NAME.js` line in its host. `js_text`
#: reads a script as its own file again: a host without the sections folded into it, a folded name as its
#: section, so the tests and harnesses written for one file still read one file.
FOLDED = {"whiteboard-map-chrome.js": "whiteboard-map-waypoints.js", "whiteboard-map-multi.js": "whiteboard-map-waypoints.js",
          "whiteboard-map-ribbons.js": "whiteboard-map-notes.js", "whiteboard-map-crosslink.js": "whiteboard-map-stamps.js",
          "whiteboard-map-grammar.js": "whiteboard-map-stamps.js", "whiteboard-cull.js": "whiteboard-render.js",
          "whiteboard-path-move.js": "whiteboard-items-drag.js", "whiteboard-map-propose.js": "whiteboard-present.js",
          "whiteboard-ctxmenu-wire.js": "whiteboard-place.js", "whiteboard-help-sheet.js": "whiteboard-keys.js",
          "library-media-select.js": "library-readings.js",
          "documents-block-move.js": "documents-tablemenu.js", "documents-format-bar.js": "documents-callouts.js",
          "whiteboard-shapes-js.js": "whiteboard-shape-more.js", "documents-code-indent.js": "documents-code-css.js"}
_FOLD_LINE = re.compile(r"^// Folded in whole from ([\w.-]+\.js) .*\n", re.M)


def js_text(path) -> str:
    """A frontend script's text as its own file (see `FOLDED`)."""
    path = Path(path)
    if not path.exists() and path.name in FOLDED:
        text = (path.parent / FOLDED[path.name]).read_text(encoding="utf-8")
        marks = list(_FOLD_LINE.finditer(text))
        for i, m in enumerate(marks):
            if m.group(1) == path.name:
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                return text[m.end() : end]
        raise FileNotFoundError(path)
    text = path.read_text(encoding="utf-8")
    first = _FOLD_LINE.search(text)
    return text[: first.start()].rstrip("\n") + "\n" if first else text


def unwrapped_whole(path) -> str:
    """`unwrapped` of a script, then of each sibling carved out of it (`SPLIT_SIBLINGS`)."""
    from pathlib import Path

    path = Path(path)
    parts = [unwrapped(js_text(path))]
    parts += [unwrapped(js_text(path.parent / name)) for name in SPLIT_SIBLINGS.get(path.name, ())]
    return "\n".join(parts)


def raw_whole(path) -> str:
    """The script as written, then each sibling carved out of it as written."""
    from pathlib import Path

    path = Path(path)
    parts = [js_text(path)]
    parts += [js_text(path.parent / name) for name in SPLIT_SIBLINGS.get(path.name, ())]
    return "\n".join(parts)


_COPIES: dict = {}


def unwrapped_copy(path):
    """The path of a copy of a script as `unwrapped` gives it, for a test that
    hands a node harness the file's path or reads it with `Path.read_text`.
    The copy lives in a temp directory made once per run."""
    import tempfile
    from pathlib import Path

    path = Path(path)
    if path not in _COPIES:
        folder = _COPIES.setdefault("dir", Path(tempfile.mkdtemp(prefix="unwrapped-")))
        copy = folder / path.name
        copy.write_text(unwrapped_whole(path), encoding="utf-8")
        _COPIES[path] = copy
    return _COPIES[path]


#: `gcDraw` hands one frame to these, in the order they follow it in graph-canvas.js
#: (L14 split the 855-line function; nothing in them is new).
GC_FRAME_PIECES = (
    "gcDraw",
    "gcDrawEdges",
    "gcCollectNodes",
    "gcAddLandmarkLabels",
    "gcPaintNodes",
    "gcDrawRings",
    "gcLabelAlts",
    "gcLabelItems",
    "gcSeatLabels",
    "gcDrawScorePills",
    "gcFrameEnd",
)


def gc_fns(canvas: str, *names: str) -> str:
    """The text of the named (unwrapped) functions of graph-canvas.js, joined."""
    out = []
    for name in names:
        start = re.search(rf"^function {name}\(", canvas, re.M).start()
        out.append(canvas[start : canvas.index("\n}\n", start) + 2])
    return "\n".join(out)


def gc_frame(canvas: str) -> str:
    """The text of `gcDraw` and the helpers it hands the frame to, for a test that
    asserts a string was drawn somewhere in a frame and not where in the split."""
    return gc_fns(canvas, *GC_FRAME_PIECES)


#: `gcStartWorker` and the pieces of it split out in L14 (the worker's tick and end
#: handlers, the fit on a tick, the `init` message).
GC_WORKER_PIECES = ("gcStartWorker", "gcOnWorkerTick", "gcFitOnTick", "gcOnWorkerEnd", "gcWorkerInit")


def gc_worker(canvas: str) -> str:
    return gc_fns(canvas, *GC_WORKER_PIECES)


def nmb_curve_js() -> str:
    """avatars.js's `NMB_CURVE` table, for a node harness that runs a companion file's code alone."""
    src = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "avatars.js").read_text(encoding="utf-8")
    start = src.index("const NMB_CURVE = {")
    return src[start : src.index("\n  };", start) + 5] + "\n"


#: `graph-canvas.js` and the siblings it loads before they run, in the order `lazy-entries.js` lists them.
GRAPH_CANVAS_FILES = (
    "graph-canvas.js",
    "graph-canvas-lines.js",
    "graph-canvas-regions.js",
    "graph-canvas-legend.js",
    "graph-canvas-key.js",
    "graph-canvas-motion.js",
    "graph-canvas-scene.js",
    "graph-canvas-frame.js",
    "graph-canvas-frame-more.js",
    "graph-canvas-overlays.js",
    "graph-row-names.js",
    "graph-canvas-pointer.js",
    "graph-canvas-select.js",
    "graph-canvas-card.js",
    "graph-canvas-worker.js",
    "graph-canvas-render.js",
    "graph-canvas-pane.js",
    "graph-canvas-bubbles.js",
    "graph-canvas-groups.js",
)


def canvas_text() -> str:
    """The graph canvas renderer's code (`graph-canvas.js` and its siblings) as one unwrapped text,
    for the tests that read a function of it by name."""
    js = Path(__file__).resolve().parents[1] / "frontend" / "js"
    return "\n".join(unwrapped((js / name).read_text(encoding="utf-8")) for name in GRAPH_CANVAS_FILES)


def worker_text() -> str:
    """`graph-worker.js` as the worker runs it: each `importScripts("/js/graph-*-worker.js")` line replaced by that
    sibling's text, so a test that reads a function of the simulation by name finds it where it always was."""
    js = Path(__file__).resolve().parents[1] / "frontend" / "js"
    text = (js / "graph-worker.js").read_text(encoding="utf-8")
    return re.sub(
        r'^importScripts\("/js/(graph-[\w-]+-worker\.js)"\);$',
        lambda m: (js / m.group(1)).read_text(encoding="utf-8").rstrip("\n"),
        text,
        flags=re.M,
    )
