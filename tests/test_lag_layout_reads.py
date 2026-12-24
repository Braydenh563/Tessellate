"""INBOX 1426: opening the whiteboard forced the board's first layout inside
`initWhiteboard` (three panel measurements and the toast lift, 148ms at a 4x
throttle). The panel metrics come from the ResizeObserver, which reports after
layout, and tell their listeners before they write."""

import re

from tests._app_js import frontend_text


def _panel_metrics_block() -> str:
    js = frontend_text("whiteboard.js")
    start = js.index("const panelRead = (entries) =>")
    return js[start : js.index("observeSize(panel, { read: panelRead, write: panelWrite });", start)]


def test_panel_metrics_are_not_measured_synchronously_at_init():
    js = frontend_text("whiteboard.js")
    start = js.index("const panelRead = (entries) =>")
    tail = js[start : start + 2500]
    assert "panelWrite(panelRead());" not in tail
    assert "borderBoxSize" in _panel_metrics_block()


def test_listeners_are_told_before_the_property_is_written():
    #: L-ui-modernisation-401: the toast lift is no longer told by an event; it is a job in the same resize phase
    #: (prefs.js), whose reads all run before any write. Same intent: it reads before the properties are written.
    block = _panel_metrics_block()
    assert block.index("const panelWrite") < block.index("observeSize.vars(")
    assert "observeSize(toolsPanel, { read: liftRead, write: liftWrite });" in frontend_text("whiteboard.js")


def test_toast_lift_is_not_run_synchronously_at_init():
    js = frontend_text("whiteboard.js")
    #: L-ui-modernisation-401: the resize is a job in the one phase (prefs.js); same intent, the marker moved with it.
    i = js.index("onViewportResize({ read: liftRead, write: liftWrite });")
    assert js[i : i + 80].count("liftToasts();") == 0


def test_skeleton_memory_stops_measuring_at_the_fold():
    js = frontend_text("notes-list.js")
    body = js[js.index("function skeletonRemember"):]
    body = body[: body.index("\n}\n")]
    assert "break;" in body
    assert "rows.filter" not in body


# INBOX 1446 (the owner's lag log, 2026-10-29): the worst frames were forced
# layouts from a read after a write inside a loop, one layout per pass. A loop
# body that both writes what the page lays out and reads a measurement is that
# shape; the sites below read first, or write after, instead.
_READS = re.compile(r"\.(?:offset(?:Height|Width|Top|Left)|client(?:Height|Width)|scroll(?:Height|Width)|getBoundingClientRect)\b|getComputedStyle\(|\.getAnimations\(")
_WRITES = re.compile(r"\.hidden\s*=|\.classList\.(?:add|remove|toggle)\(|\.style\.\w+\s*=|\.textContent\s*=|\.append(?:Child)?\(|\.setAttribute\(|\.dataset\.\w+\s*=|\.animate\(|\.scroll(?:Top|Left)\s*[-+]?=(?!=)")


def _braced(js: str, start: int) -> str:
    """The `{ ... }` block whose opening brace is the first one at or after `start`."""
    i = js.index("{", start)
    depth = 0
    for j in range(i, len(js)):
        depth += {"{": 1, "}": -1}.get(js[j], 0)
        if depth == 0:
            return js[i : j + 1]
    raise AssertionError("unbalanced braces")


def _loop_bodies(fn_source: str):
    for m in re.finditer(r"\b(?:for|while)\s*\(", fn_source):
        rest = fn_source[m.end() :]
        depth, k = 1, 0
        while depth and k < len(rest):
            depth += {"(": 1, ")": -1}.get(rest[k], 0)
            k += 1
        # A loop without braces is one statement: not a read-after-write pass.
        if rest[k:].lstrip().startswith("{"):
            yield _braced(rest, k)


def mixed_loops(file: str, fn: str) -> list[str]:
    """Loop bodies in `fn` that write the page and also measure it."""
    js = frontend_text(file)
    body = _braced(js, js.index(f"function {fn}("))
    return [b for b in _loop_bodies(body) if _WRITES.search(b) and _READS.search(b)]


#: (file, function) pairs fixed under INBOX 1446; the next one found goes here.
READ_THEN_WRITE_SITES = [
    ("timeline-calendar.js", "timelineCalFit"),
    ("avatars.js", "nameMarkBuddyBlend"),
    ("library.js", "keepLibraryScroll"),
]


def test_named_lag_sites_do_not_measure_inside_a_writing_loop():
    for file, fn in READ_THEN_WRITE_SITES:
        assert mixed_loops(file, fn) == [], f"{file} {fn}: batch the reads before the writes"


def test_timeline_ticks_take_the_strip_height_from_the_observer():
    """A draw writes the strip and asks for ticks in the same task: a `clientHeight` read
    there laid the page out (248ms in the owner's log). The observer's number is free."""
    js = frontend_text("timeline-ticks.js")
    body = _braced(js, js.index("async function timelineTicks("))
    assert "contentRect.height" in body
    reads = [m.group(0) for m in re.finditer(r"^(?!\s*//)[^\n]*clientHeight[^\n]*", body, re.M)]
    assert reads == ["  const height = timelineTickCache.height ?? strip.clientHeight;"], reads


def test_a_pointer_picked_tab_finds_its_scroller_after_it_has_drawn():
    """`switchTab` awaits before it reveals the page, so a lookup made inside the click found
    the target page still hidden, returned nothing and never moved the focus (measured: the
    focus stayed on the button on every tab). Found two frames on, size test before style."""
    js = frontend_text("phone-shell.js")
    body = _braced(js, js.index("function focusTabPage("))
    assert re.search(r"afterFrames\(\(\) => \{.*tabPageScroller\(.*\}\);", body, re.S)
    scroller = _braced(js, js.index("function tabPageScroller("))
    assert scroller.index("scrollHeight > el.clientHeight") < scroller.index("nearestScrollParent.scrolls(el)")


def test_card_chips_are_fitted_once_after_they_are_all_in():
    """Each chip was inserted and then its line fitted, which reads widths: a layout per card
    (105 layouts in six note jumps at 4x CPU, 800ms). `fitNoteMetas` takes a list for this."""
    js = frontend_text("notes-list.js")
    body = _braced(js, js.index("function ensureOneCardCount("))
    assert not [b for b in _loop_bodies(body) if "fitNoteMetas(" in b], "fit after the loop, once"
    assert "fitNoteMetas(fitted)" in body


def test_companion_beat_keeps_the_page_measure_while_the_page_holds_still():
    """INBOX 1534: every beat dropped the controls' boxes and swept them again (224ms at 4x, 31ms
    forced). The scroll, the resize and the views observer already reset them, and
    `NMB_COVERS_MAX_MS` bounds the rest, so a beat resets only when the measure is gone or old."""
    js = frontend_text("avatars.js")
    body = _braced(js, js.index("function nameMarkBuddyBeat("))
    assert not re.search(r"^  nameMarkBuddyIndexReset\(\);", body, re.M)
    assert "nmb.covers?.tab !== tab || performance.now() - nmb.covers.at >= NMB_COVERS_MAX_MS" in body


def test_atlas_mood_writes_its_ease_after_the_hand_over_has_read():
    """INBOX 1534 (atlas.js setTimeout, 156ms): the ease class written before
    `nameMarkBuddyBlend` read the parts made that read settle style, and the change settled it
    again. Both ease writes are inside `apply`, which the hand-over runs after its reads."""
    js = frontend_text("atlas.js")
    start = js.index("function setAtlasMood(")
    body = js[start : js.index("\n}\n", start)]
    apply = body.index("const apply = () => {")
    #: The ease class is a `toggle` now (it also clears a stale one when no ease is asked); same write, same place.
    for needle in ('classList.toggle("atl-easing"', 'classList.remove("atl-easing")', "atlasState.easeTimer = setTimeout"):
        assert body.index(needle) > apply, needle
    # INBOX 1667: the hand-over runs `latest` (apply, only for the newest call), defined after `apply`.
    assert body.index("nameMarkBuddyBlend(boxes, latest") > body.index("const latest = ") > apply



def test_atlas_tail_beat_reads_before_it_writes():
    """INBOX 1534 (60 s of idle at 4x CPU, forced style in the tail's beat: 493ms, the rest's
    release alone 322ms, max 250): the loops' play and pause and the breath's scale were written
    before the props' opacity read and the rest's release read. Reads first, writes last."""
    js = frontend_text("atlas-life.js")
    body = js[js.index("function atlasTailFrame(") :]
    body = body[: body.index("\n}\n")]
    order = ["atlasPropLoops.frame(box", "atlasTailUnrest(tail)", "atlasBreathFrame(box", "for (const anim of box.atlasLoops"]
    spots = [body.index(o) for o in order]
    assert spots == sorted(spots), order
