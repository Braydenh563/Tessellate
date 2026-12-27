"""avatars.js and atlas.js are a lazy bundle, not boot scripts (audit 1028 S3).

The faces, the companion and Atlas were 133 KB of the 572 KB gzipped the lock
screen waited for. They are `LAZY_MODULES.characters` now, fetched once the
app is open and idle (`loadCharactersIdle`, when the opening curtain lifts).
A boot file that names one of their functions runs before they exist, so each
such mention has to be one of three things (lazy-entries.js says which):

- a stand-in (`installCharacterStandIns`): nobody reads the return value;
- inside `afterCharacters(...)`: it draws a face once they are in;
- a guard, `typeof name === "function"` or `name?.()`: the cue is dropped.

This reads every boot script for a bare mention of a name the two files
declare and fails on one that is none of those, which is the ReferenceError a
boot file would otherwise throw while the page loads.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.api.asset_strip import strip_js_comments
from tests._app_js import with_pieces
from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
INDEX = index_html_text()
ENTRIES = (JS / "lazy-entries.js").read_text(encoding="utf-8")
APP = (JS / "app.js").read_text(encoding="utf-8")

CHARACTER_FILES = ("avatars.js", "avatars-mood.js", "avatars-mark.js", "avatars-parts.js", "avatars-costumes.js", "avatars-wear.js", "avatars-kinds.js", "avatars-draw.js", "avatars-draw-body.js", "avatars-draw-face.js", "avatars-draw-held.js", "avatars-lines.js", "avatars-acts.js", "avatars-state.js", "avatars-world.js", "avatars-shape.js", "avatars-spots.js", "avatars-ride.js", "avatars-follow.js", "avatars-travel.js", "avatars-go.js", "avatars-place.js", "avatars-views.js", "avatars-act.js", "avatars-mind.js", "avatars-work.js", "avatars-notice.js", "avatars-build.js", "avatars-sync.js", "avatars-pace.js", "atlas.js", "atlas-geo.js", "atlas-looks.js", "atlas-parts.js", "atlas-body.js")
DECLARED = re.compile(r"^(?:async\s+)?(?:function\s*\*?\s*|(?:const|let|var)\s+)([A-Za-z_$][\w$]*)", re.M)


def _boot_scripts() -> list[str]:
    html = re.sub(r"<!--.*?-->", "", INDEX, flags=re.S)
    return re.findall(r'<script[^>]*\ssrc="/js/([\w.-]+\.js)', html)


def _character_names() -> set[str]:
    names: set[str] = set()
    for file in CHARACTER_FILES:
        names |= set(DECLARED.findall(strip_js_comments((JS / file).read_text(encoding="utf-8"))))
    return names


def _stand_ins() -> set[str]:
    found: set[str] = set()
    for block in re.findall(r"installCharacterStandIns\(\s*(\[.*?\])", ENTRIES, flags=re.S):
        found |= set(re.findall(r'"([A-Za-z_$][\w$]*)"', block))
    return found


def test_the_characters_are_not_boot_scripts():
    #: The list wraps in lazy-entries.js; read it as one line.
    entries = re.sub(r"\n\s*", " ", ENTRIES)
    boot = _boot_scripts()
    assert len(boot) > 20, "the boot scripts were not found: has index.html moved?"
    for file in CHARACTER_FILES:
        assert file not in boot, f"{file} is back in the boot scripts"
    assert 'characters: ["/css/characters-lazy.css", "/js/avatars.js", "/js/avatars-mood.js", "/js/avatars-mark.js", "/js/avatars-parts.js", "/js/avatars-costumes.js", "/js/avatars-wear.js", "/js/avatars-kinds.js", "/js/avatars-draw.js", "/js/avatars-draw-body.js", "/js/avatars-draw-face.js", "/js/avatars-draw-held.js", "/js/avatars-lines.js", "/js/avatars-acts.js", "/js/avatars-state.js", "/js/avatars-world.js", "/js/avatars-shape.js", "/js/avatars-spots.js", "/js/avatars-ride.js", "/js/avatars-follow.js", "/js/avatars-travel.js", "/js/avatars-go.js", "/js/avatars-place.js", "/js/avatars-views.js", "/js/avatars-act.js", "/js/avatars-mind.js", "/js/avatars-work.js", "/js/avatars-notice.js", "/js/avatars-build.js", "/js/avatars-sync.js", "/js/avatars-pace.js", "/js/atlas.js", "/js/atlas-classic.js", "/js/atlas-geo.js", "/js/atlas-looks.js", "/js/atlas-parts.js", "/js/atlas-body.js", "/js/characters-ready.js"]' in entries
    assert (JS / "characters-ready.js").read_text(encoding="utf-8").strip() == "charactersArrived();"


def test_the_desktop_companion_page_keeps_its_own_script_tags():
    page = (ROOT / "frontend" / "desktop-companion.html").read_text(encoding="utf-8")
    assert page.index("/js/avatars.js") < page.index("/js/atlas.js")


def test_nothing_preloaded_pulls_the_characters_in_before_the_app_opens():
    """The 3 s preload (app.js) and the `CHARACTER_DEPENDENTS` that list the files
    first must not meet, or the lock screen would pay for them after all."""
    preload = re.search(r"setTimeout\(\(\) => \[(.*?)\]\.forEach\(ensureModule\)", APP, flags=re.S).group(1)
    preloaded = set(re.findall(r'"(\w+)"', preload))
    dependents = set(re.findall(r'"(\w+)"', re.search(r"CHARACTER_DEPENDENTS = \[(.*?)\]", ENTRIES).group(1)))
    assert dependents and not (preloaded & dependents), preloaded & dependents


def _mentions(code: str, names: set[str]) -> list[tuple[int, str, str]]:
    pattern = re.compile(r"(?<![\w$.])(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")\b(?!\s*:)")
    lines = code.split("\n")
    out = []
    for number, line in enumerate(lines, 1):
        if DECLARED.match(line):
            continue
        for match in pattern.finditer(line):
            out.append((number, match.group(1), "\n".join(lines[max(0, number - 6) : number])))
    return out


#: Functions only `afterCharacters` reaches: what they draw with is in by then.
DRAWN_AFTER = {"paintNamedHead", "assistantAvatar", "paintDashFace"}


def _enclosing(code: str, number: int) -> str:
    found = re.findall(r"^(?:async\s+)?function\s*\*?\s*([\w$]+)", "\n".join(code.split("\n")[:number]), re.M)
    return found[-1] if found else ""


def test_every_boot_mention_of_a_character_function_waits_for_it():
    names = _character_names()
    stand_ins = _stand_ins()
    assert {"syncNameMarkBuddy", "atlasOn"} <= stand_ins, "the stand-in list was not read"
    loose = []
    for file in _boot_scripts():
        code = strip_js_comments((JS / file).read_text(encoding="utf-8"))
        own = set(DECLARED.findall(code))
        for number, name, context in _mentions(code, names - own):
            line = context.split("\n")[-1]
            if name in stand_ins or f"typeof {name}" in line or f"{name}?." in line:
                continue
            guarded = re.search(r'typeof [\w$]+ === "function"', context)
            if "afterCharacters(" in context or guarded or _enclosing(code, number) in DRAWN_AFTER:
                continue
            loose.append(f"{file}:{number} {name}")
    assert not loose, "a boot file names a character function that is not there yet: " + ", ".join(loose)


def test_a_head_has_a_plain_face_when_the_bundle_cannot_be_fetched():
    """Routed to a 500 in Playwright (dupfetch 1031), the chat's heads stayed
    empty for good: `afterCharacters` waited for a bundle that never came. The
    idle load now says so (`charactersLost`) and each head's fallback runs: the
    app's emblem for its own voice, the name's initial for a persona or you."""
    assert re.search(r"ensureModule\(\"characters\"\)\.then\(\(ok\) => ok \|\| charactersLost\(\)\)", with_pieces("page-ahead.js"))
    assert "function afterCharacters(fn, fallback)" in ENTRIES
    chat_agent = with_pieces("chat-agent.js")
    assert "() => emblemHead(holder, size)" in chat_agent
    assert "() => plainHead(holder, name)" in chat_agent
    assert "() => plainHead(mark, userMarkSeed())" in chat_agent
    assert "() => plainHead(holder, name)" in with_pieces("chat.js")


def test_nmb_sub_objects_exist_before_a_sibling_writes_into_them():
    """The carve (L-world-class-914) left `nmb.measure.obstacles = ...` in
    avatars-world.js, which loads before avatars-shape.js made `nmb.measure`:
    the bundle threw "Cannot set properties of undefined" and the rest of
    avatars-world.js never ran, so your own companion fell back to Atlas
    (owner report, 2026-12-05). A write into `nmb.X` must come after a file,
    in bundle order, that makes `nmb.X` (`nmb.X =` or `nmb.X ||=`)."""
    order = re.search(r"characters:\s*\[([^\]]*)\]", ENTRIES).group(1)
    files = [p.rsplit("/", 1)[-1] for p in re.findall(r'"(/js/[^"]+\.js)"', order)]
    made: set[str] = set()
    bad = []
    for name in files:
        text = strip_js_comments((JS / name).read_text(encoding="utf-8"))
        here = set(re.findall(r"\bnmb\.(\w+)\s*(?:\|\|)?=(?!=)", text))
        here |= set(re.findall(r"\(nmb\.(\w+)\s*\|\|=", text))
        if name == "avatars-state.js":
            literal = re.search(r"const nmb = \{(.*?)\n  \};", text, re.S).group(1)
            here |= set(re.findall(r"^    (\w+):", literal, re.M))
        # Load time only: each sibling is one `(() => { ... })()` indented two
        # spaces, so a write at that depth runs as the file loads.
        for sub in re.findall(r"^  nmb\.(\w+)\.\w+\s*=(?!=)", text, re.M):
            if sub not in made and sub not in here:
                bad.append(f"{name}: nmb.{sub}.… before nmb.{sub} exists")
        made |= here
    assert not bad, bad


def _kit_files(bundle="characters", prefix="avatars"):
    order = re.search(bundle + r":\s*\[([^\]]*)\]", ENTRIES).group(1)
    return [p.rsplit("/", 1)[-1] for p in re.findall(r'"/js/(' + prefix + r'[^"]*\.js)"', order)]


def _kit_text(name):
    text = strip_js_comments((JS / name).read_text(encoding="utf-8"))
    return re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', text)


def _kit_problems(files, kit):
    text = {name: _kit_text(name) for name in files}
    globals_ = set()
    for path in JS.glob("*.js"):
        src = strip_js_comments(path.read_text(encoding="utf-8"))
        for m in re.finditer(r"Object\.assign\(window,\s*\{([^}]*)\}", src):
            globals_ |= set(re.findall(r"\b(\w+)\b(?!\s*:)", m.group(1)))
        globals_ |= set(re.findall(r"window\.(\w+)\s*=(?!=)", src))
        globals_ |= set(re.findall(r"^(?:async\s+)?(?:function\*?|const|let|var|class)\s+(\w+)", src, re.M))
    exported: dict[str, int] = {}
    for i, name in enumerate(files):
        for m in re.finditer(r"Object\.assign\(" + kit + r",\s*\{([^}]*)\}", text[name]):
            for n in re.findall(r"\b(\w+)\b(?!\s*:)", m.group(1)):
                exported.setdefault(n, i)
    bad = []
    for i, name in enumerate(files):
        t = text[name]
        taken = set()
        for m in re.finditer(r"const \{([^}]*)\} = " + kit + r"\b", t):
            for n in re.findall(r"\w+", m.group(1)):
                taken.add(n)
                if n in exported and exported[n] > i:
                    bad.append(f"{name}: takes {n} from {kit} before {files[exported[n]]} puts it there")
        declared = taken | set(re.findall(r"\b(?:function\*?|const|let|var|class)\s+(\w+)", t))
        for n, src in exported.items():
            if files[src] == name or n in declared or n in globals_:
                continue
            if re.search(r"(?<![\w.$])" + n + r"\b(?!\s*:)", t):
                bad.append(f"{name}: uses {n} (from {files[src]}) without taking it from {kit}")
    return bad


def test_each_avatars_sibling_imports_the_kit_names_it_uses():
    """The carve's siblings share names through `window.AvatarKit` (K). A name
    one sibling puts in K that another uses without taking it from K (and that
    is not a global) is a ReferenceError when that line runs: avatars-travel.js
    used `NMB_COVERS_MAX_MS` and avatars-go.js `nameMarkBuddyYoursObstacles`
    so (2026-12-05). A K name taken at load must also be put there by an
    earlier file, or the copy is `undefined`."""
    assert not _kit_problems(_kit_files(), "K"), _kit_problems(_kit_files(), "K")


def test_each_graph_canvas_sibling_imports_the_kit_names_it_uses():
    """The same rule for the graph canvas siblings (`window.GraphCanvasKit`,
    GC). graph-canvas-pane.js named `gcSaveTopicName` in an object literal at
    load without taking it from GC: the file threw, its exports (`gcArriving`)
    never ran, and every Graph open logged two page errors (2026-12-05)."""
    files = _kit_files("graph", "graph-canvas")
    assert len(files) > 5, files
    bad = _kit_problems(files, "GC")
    assert not bad, bad
