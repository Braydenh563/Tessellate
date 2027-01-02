"""Tab entry cost (perf sweep 2026-10-17, scratchpad/ui-sweeps/tabenter.js).

The frame spikes on a tab press were measured with the companion off at 4x
CPU, on a 2,000-note notebook, and traced by Chromium event
(tabtrace.js then, scratchpad/ui-sweeps/tabmotion.js TRACE=1 now). Each test here holds one win that a
source-level check can hold; the numbers are in the commit that added it.
"""

import re
import subprocess
from pathlib import Path
from tests._js_scope import canvas_text
from tests._app_js import frontend_text
from tests._css_paths import sheets

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
CANVAS = canvas_text()


def _body(source: str, signature: str) -> str:
    start = source.index(signature)
    return source[start : source.index("\n}\n", start)]


def test_a_hidden_graph_tab_draws_nothing():
    """Leaving the Graph tab left the canvas drawing for about a second (37
    draws, 60 ms at 1x, 240 ms at 4x) into the next tab's entry window: the
    worker's last ticks still arrived and each asked for a frame of a map
    nobody could see. A draw for the tab's own map is dropped while the page
    is hidden; the next visit renders the map in full (`switchTab`)."""
    hidden = _body(CANVAS, "function gcTabHidden(")
    assert 'tab-graph' in hidden and 'classList.contains("hidden")' in hidden
    request = _body(CANVAS, "function gcRequestDraw(")
    assert request.index("gcTabHidden(s)") < request.index("requestAnimationFrame")
    draw = _body(CANVAS, "function gcDraw(")
    assert re.search(r"if \(gcTabHidden\(s\)\)", draw[:400])


EDITOR = frontend_text("editor.js")


def test_focusing_a_composer_does_not_fetch_the_library_bundle_at_once():
    """Arriving on Chat focuses the composer (`switchTab`), and the warm-up on
    focus used to fetch and run the Library bundle (d3, documents.js, the
    whiteboard files: 17 scripts, ~2 MB) in that same press: the first long
    task of every first Chat visit. It now waits out the arrival and runs when
    the page is idle, and a keystroke that needs the adapter still asks for
    the bundle itself (`editorSurfaceFor`), so the first "/" is not lost."""
    listener = EDITOR[EDITOR.index("if (typeof asSurface === \"function\") return;\n    editorWarmSurfaceModule") :]
    listener = listener[: listener.index("\n);\n")]
    assert "editorWarmSurfaceModule(el)" in listener
    assert "editorEnsureSurfaceModule" not in listener
    warm = _body(EDITOR, "function editorWarmSurfaceModule(")
    assert re.search(r"setTimeout\([^;]*,\s*(\d{4,})\s*\)", warm) or "EDITOR_WARM_DELAY_MS" in warm
    assert "requestIdleCallback" in warm
    assert 'document.activeElement === el' in warm
    assert re.search(r"EDITOR_WARM_DELAY_MS = (\d+)", EDITOR) and int(re.search(r"EDITOR_WARM_DELAY_MS = (\d+)", EDITOR).group(1)) >= 1500
    # The keystroke path is untouched.
    assert "editorEnsureSurfaceModule(box);" in _body(EDITOR, "function editorSurfaceFor(")


def test_a_caret_does_not_resolve_the_surface_adapter():
    """`selectionchange` fires as a composer takes focus; the selection bar
    resolved the surface first, which fetched the Library bundle, to learn
    there was no selection. A collapsed caret in a plain box is answered
    before the adapter is asked for."""
    sync = _body(EDITOR, "function selectionBarSync(")
    assert sync.index("raw.selectionStart === raw.selectionEnd") < sync.index("editorSurfaceFor(")
    assert 'typeof asSurface !== "function"' in sync[: sync.index("editorSurfaceFor(")]


#: The sky moved to the lazy dash-art.js (INBOX 1530 d), indented one level in its IIFE.
DASH = re.sub(r"(?m)^  ", "", (JS / "dash-art.js").read_text(encoding="utf-8"))


def test_the_dashboard_sky_does_not_parse_a_p5_colour_per_shape():
    """Idle on the Dashboard at 4x CPU the constellation was 527 ms of the 540
    ms the page was busy in 5 s, 426 ms of it p5's colour parser (`value`):
    one `fill` per wash strip (55), one `stroke` per connecting line and two
    `fill`s per star, every frame. The scene draws on the canvas context with
    one gradient for the wash and a colour string per shape, and reads the
    accent's hue once."""
    start = DASH.index("    const scene = (t, settled = false, onto = ")
    scene = DASH[start : DASH.index("\n    };\n", start)]
    for call in ("p.fill(", "p.stroke(", "p.rect(", "p.circle(", "p.line(", "p.color("):
        assert call not in scene, call
    #: The wash is painted once per arrangement and copied each frame, so no gradient is made in one.
    assert "createLinearGradient" not in scene and "artBehind(ctx, onto.ground, " in scene
    assert "currentAccentHex()" not in scene


FRONTEND = JS.parent
MOTION_SHEET = "motion-still.css"
CALM = "not all"


def test_the_still_motion_blankets_are_a_sheet_that_exists_only_while_a_switch_is_on():
    """Every tab entry restyles hundreds of elements, and the reduced-motion
    blankets (`:root[data-motion="reduced"] *:where(:not(...))` with 7
    selectors, and the three of `[data-ui-motion="off"]`) were tried
    against each of them while no switch was on: the subject is
    `*:where(:not(:is(...) *))`, so each element walked its ancestors before
    the cheap `:root[...]` test on the far end could reject it. Deleting the
    four rules of the manual pair took the Library's reveal from 22.6 to 13.3
    ms of style at 1x on 2,611 styled elements (about 40%). They live in a
    sheet whose `media` is `not all` until `data-motion="reduced"` or
    `data-ui-motion="off"` is set (theme-boot.js before first paint, then
    `applyAppearance`), so the default state matches none of them."""
    index = (FRONTEND / "index.html").read_text(encoding="utf-8")
    link = re.search(
        r'<link rel="stylesheet" href="/css/%s\?v=[^"]+" media="%s" id="motion-still-sheet">' % (MOTION_SHEET, re.escape(CALM)),
        index,
    )
    assert link, "the still-motion sheet is not linked with `not all` as its media"
    chat = '<link rel="stylesheet" href="/css/02-chat-graph.css'
    assert index.index(chat) < link.start() < index.index('<link rel="stylesheet" href="/css/03-dashboard-widgets.css')
    base = (FRONTEND / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    sheet = (FRONTEND / "css" / MOTION_SHEET).read_text(encoding="utf-8")
    for selector in (
        ':root[data-motion="reduced"] *',
        ':root[data-ui-motion="off"] *',
    ):
        assert selector in sheet and selector not in base, selector
    #: One place sets the sheet's media: `MOTION.apply`, which boot and
    #: `applyAppearance` both call.
    boot = (JS / "theme-boot.js").read_text(encoding="utf-8")
    assert 'getElementById("motion-still-sheet")' in boot
    assert re.search(r'\.media = [^;]*cause[^;]*"off"[^;]*"all" : "%s"' % re.escape(CALM), boot)
    assert "MOTION.apply(" in (JS / "settings.js").read_text(encoding="utf-8")


def _has_with_universal_descendant(selector: str) -> bool:
    """True when a compound holding `:has(` is followed by a descendant or
    child combinator and the subject is `*`, only `:not()`/`:where()` or a
    `::first-line`/`::first-letter` box."""
    from tests.test_css_invalidation import _split_top

    norm = re.sub(r"\s*([>+~])\s*", r" \1 ", selector.strip())
    compounds: list[list] = []
    for token in (t for t in _split_top(norm, " ") if t):
        if token in (">", "+", "~"):
            if compounds:
                compounds[-1][1] = token
            continue
        compounds.append([token, " "])
    if len(compounds) < 2:
        return False
    last = compounds[-1][0]
    open_ended = (
        last == "*"
        or re.fullmatch(r"\*?(:not\([^)]*\)|:where\([^)]*\))+", last) is not None
        or "::first-line" in last
        or "::first-letter" in last
    )
    return open_ended and any(":has(" in c and comb in (" ", ">") for c, comb in compounds[:-1])


def test_the_universal_descendant_detector_knows_the_shape():
    assert _has_with_universal_descendant("a:is(:focus-visible, :has(:focus-visible)) > :not(.x):not(.y)")
    assert _has_with_universal_descendant("a:has(:focus-visible)>*:not(.x)")
    assert _has_with_universal_descendant("li:not(:has(> .t)) > .c::first-line")
    assert not _has_with_universal_descendant("a:has(:focus-visible)")
    assert not _has_with_universal_descendant(".steps:has(> :nth-child(2)) > .step::before")
    assert not _has_with_universal_descendant("a:has(:focus-visible) > .x")


def test_no_has_anchor_carries_a_universal_descendant():
    """Timeline entry at 4x CPU, 2,000 notes, companion off: 46 style recalcs
    of about 11,000 elements, 624 ms median, one per `appendTimelineRows`
    chunk. Each chunk restyled the whole Timeline card, 897 elements with its
    rows locked by `content-visibility` (3,487 without). Cause: a `:has()`
    anchor whose selector ends in a universal child (`> :not(...)`, `> *`) or a
    `::first-line` box is invalidated for every descendant, on any ancestor that
    might hold the anchor, whenever anything under it is inserted. Four rules
    did it (the collapsed sidebars' keyboard peek in 07 and 08, the opened
    row's first line, Atlas's blink). The anchor now sets custom properties the
    children read, and the children are named. One empty append went from 897
    elements and 50-90 ms to 59-61 elements and 11-14 ms. The whole Timeline
    entry (scratchpad/ui-sweeps, same session, old and new stylesheet on one
    server): style 654 to 246 ms and 10,375 to 2,823 restyled elements at 4x,
    84 to 39 ms and 6,830 to 2,271 at 1x; layout 197 to 130 ms and the worst
    task 246 to 178 ms at 4x. The hover twin of the peek is in the same
    anchor rule, so tests/test_hover_focus_pairs.py still reads a twin; the
    token budget paid for the three `--sb-peek*` tokens by inlining
    `--measure` and `--outline-step`, each read once."""
    from tests.test_css_invalidation import _selectors, _split_top

    found = []
    for sheet in sorted((FRONTEND / "css").glob("*.css")):
        for line, prelude in _selectors(sheet.read_text(encoding="utf-8")):
            for selector in _split_top(prelude, ","):
                if _has_with_universal_descendant(selector):
                    found.append("%s:%d %s" % (sheet.name, line, selector.strip()[:120]))
    assert not found, "\n".join(found)


def test_the_peek_and_first_line_and_blink_rules_keep_their_new_shape():
    base = (FRONTEND / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    cons = sheets("01-forms-settings.css", "02-chat-graph.css", "07-whiteboard-misc.css", "characters-lazy.css")
    assert "--sb-peek: 1" in base and "opacity: var(--sb-peek)" in base
    assert "--sb-peek-transform: none" in cons and "transform: var(--sb-peek-transform)" in cons
    assert "li.row-expanded:not(:has(> .entry-title)) > .entry-content::first-line" not in cons
    assert "> .entry-title ~ .entry-content::first-line" in cons
    blink = [ln for ln in cons.splitlines() if "&.atl-layer :is(" in ln]
    assert blink and all(".atl-blink.nm-blinks > *" not in ln for ln in blink)


LIBRARY_CSS = (JS.parent / "css" / "library-lazy.css").read_text(encoding="utf-8")


def test_a_library_card_off_screen_is_not_styled():
    """Showing the Library restyled its 60 cards in one recalc: 1,335 elements,
    median 183 to 225 ms at 4x CPU on 500 notes (scratchpad/ui-sweeps/
    tabtrace.js then, on Library), 18 of the cards on screen. The cards take the
    Notes rows' recipe (`content-visibility: auto`, the measured median height
    8.25rem), in the lazy sheet so the boot CSS cap is untouched, and never
    while a card holds focus (containment clips what a card paints). After: the
    reveal's recalc is 209 elements and 86 to 108 ms. A smaller first paint of
    the same list (25 cards, topped up on frames) was tried on top and gained
    nothing the reveal could see: the Library keeps its 60 cards between
    visits, so the reveal restyles whatever was left, not what is rendered."""
    rule = re.search(r"\.library-grid \.library-card:not\(:focus-within\) \{([^}]*)\}", LIBRARY_CSS)
    assert rule, "the Library card rule is gone"
    assert "content-visibility: auto" in rule.group(1)
    assert "contain-intrinsic-size: auto 8.25rem" in rule.group(1)


def _node(body: str) -> str:
    done = subprocess.run(["node", "-e", body], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_the_root_text_size_is_read_once_for_each_size():
    """A read of the root's font size settles the whole page's style, up to 54 ms of a press at 4x CPU, and ten places read
    it. One read for each text size and zoom (`prefs.rootPx`); which file still reads it: test_lag_presses_1223."""
    out = _node(
        "let reads = 0, zoom = ''; const getComputedStyle = () => (reads++, { fontSize: zoom ? '20px' : '16px' });"
        "const document = { documentElement: { dataset: { fontsize: 'm' }, style: { getPropertyValue: () => zoom } } };"
        "const prefs = {};" + _body(frontend_text("prefs.js"), "prefs.rootPx = () => {").split("\n};\n", 1)[0] + "\n};\n"
        "const got = [prefs.rootPx(), prefs.rootPx()]; zoom = '1.25'; got.push(prefs.rootPx(), prefs.rootPx()); console.log(got.join(), reads);"
    )
    assert out == "16,16,20,20 2"


def test_a_grid_is_dealt_by_the_count_it_had_and_measured_only_by_its_observer():
    """The Library read its grid's width while it was drawn, a layout of the arriving page (30 to 69 ms at 4x CPU). The
    count last measured at this window's width is kept; the observer's width overrules it, and another window's does not count."""
    out = _node(
        "let reads = 0, held = null; const libraryColumnCount = {}, window = { innerWidth: 1000 }, getComputedStyle = () => ({ columnGap: '24px' });"
        "const prefs = { rootPx: () => 16, json: (_, none) => held || none, setJSON: (_, v) => { held = v; } };"
        "const grid = { get clientWidth() { reads++; return 1000; } };"
        + "libraryColumnCount.kept = (" + frontend_text("library-doc-types.js").split("libraryColumnCount.kept = (")[1].split("\n};\n", 1)[0] + "\n};\n"
        "const fit = (width = 0) => libraryColumnCount.kept('n', grid, width, 288, 24);"
        "const got = [fit(), fit(), reads, fit(600), fit(), reads]; window.innerWidth = 1200; got.push(fit(), reads); console.log(got.join());"
    )
    assert out == "3,3,1,2,2,1,3,2"


def test_a_press_shows_the_page_and_the_next_task_draws_it():
    """With its code and its data already in, a first tab was revealed and drawn in the press itself (Graph 113 ms of
    script at 4x CPU). The reveal is the press's; the drawing waits for the frame. What draws after a frame is a task of its
    own too: a stale Notes list (277 ms with its style and layout), a notice's place (75 ms) and a map's first minimap."""
    switch = _body(frontend_text("navigation-tabs.js"), "async function switchTab(name)")
    wait = "await pageArrives.seen(arrival);"
    assert "pageArrives.seen = (a) => (a?.from && !document.hidden ? new Promise((go) => afterFrames(() => setTimeout(go), 1)) : null);" in frontend_text("navigation-tabs.js")
    assert switch.index("revealTab(name);") < switch.index(wait) < switch.index('if (name === "library") drawing')
    stale = frontend_text("phone-shell.js").split('$("entry-list").dataset.stale = "";', 1)[1][:600]
    assert "afterFrames(() => setTimeout(() => {" in stale and "renderEntries();" in stale
    assert re.search(r"afterFrames\(\(\) => setTimeout\(\(\) => \{\s+due = false;\s+place\(\);", frontend_text("toast-place.js"))
    assert "else setTimeout(graphMinimapFrame);" in _body(CANVAS, "function gcRequestDraw(")


def test_a_page_on_its_way_has_the_frames_to_itself():
    """The background art drew among them (one callback of 154 ms at 4x CPU), the documents editor was made in an idle slot of
    a page still held (215 ms), and each late reader of the Notes list fitted its cards' details lines on its own."""
    tick = frontend_text("bg-art.js").split("function tick(now) {", 1)[1].split("draw();", 1)[0]
    assert "window.uiSettlingUntil" in tick and "wait = setTimeout(again, settling)" in tick
    warm = _body(frontend_text("library-contents-more.js"), "function libraryWarmDocEngine(")
    assert "pageArrives.after(() => go(run()))" in warm
    out = _node(
        "let fits = 0; const noteMetaFitDue = new Set(), last = []; let a = { held: true, last };"
        "const pageArrives = { over: () => a }; const noteMetaFit = { unobserve() { fits++; } };"
        "const meta = () => ({ isConnected: false, querySelector: () => null });"
        "function fitNoteMetasDue() { const due = [...noteMetaFitDue]; noteMetaFitDue.clear(); fitNoteMetas(due); }"
        + "fitNoteMetasDue.none = " + frontend_text("note-cards-late.js").split("fitNoteMetasDue.none = ", 1)[1].split("\n};\n", 1)[0] + "\n};\n"
        + _body(frontend_text("note-cards-late.js"), "function fitNoteMetas(metas)").split("\n  const right = ", 1)[0] + "\n}\n"
        "const one = meta(); fitNoteMetas([one, meta()]); fitNoteMetas([one]); const held = [fits, last.length];"
        "a = null; for (const run of last) run(); console.log([...held, fits].join());"
    )
    assert out == "0,1,2"


def test_pictures_are_looked_for_after_the_frame():
    """Asked as the loader ended, the look for pictures in view laid the page out once more (up to 25 ms at 4x CPU)."""
    rule = _body(frontend_text("navigation-tabs.js"), "function pageArrives(")
    assert "pictures" not in rule.split("const drawn = ", 1)[1].split("\n", 1)[0]
    assert "afterFrames(() => setTimeout(() => (drawn() && pictured() ? whole() : a.look())), 1)" in rule


def test_a_first_visits_late_readers_wait_for_its_frame():
    """The row window settled beside the writes of a first Notes (57 ms, 45 of them layout, at 4x CPU) and the chat composer
    was fitted in the suggestions' answer (42 ms, 9 after a frame): each reads what the frame has laid out now."""
    assert "timer = setTimeout(() => afterFrames(settle, 1), 300);" in frontend_text("row-window.js")
    fit = _body(frontend_text("sheets-selects.js"), "async function loadChatSuggestions(")
    assert "if (pageArrives.over(box)) afterFrames(() => setTimeout(refitComposer), 1);" in fit and "else refitComposer();" in fit
