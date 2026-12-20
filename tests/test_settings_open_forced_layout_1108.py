"""Source text: a forced layout is a timing cost no unit test observes; the shape that avoids it is pinned here.

L-general-1108 (L-general-567): opening Settings forced style and layout inside the press: `ensurePaneTabs` read the dock and
tab boxes at once (71ms at 4x), then the fold '?' placement wrote one button and read the next wrap's rect (56ms).
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANES = (ROOT / "frontend" / "js" / "settings-controls-panes.js").read_text(encoding="utf-8")
SECTIONS = (ROOT / "frontend" / "js" / "settings-sections.js").read_text(encoding="utf-8")


def _body(src: str, head: str) -> str:
    start = src.index(head)
    return src[start : src.index("\n  }\n", start)]


def test_the_pane_tabs_are_measured_by_the_observer_not_in_the_press():
    body = _body(PANES, "function ensurePaneTabs(box)")
    assert "observeSize(nav, stick);" in body
    assert "stick.write(stick.read())" not in body


def test_the_fold_help_placement_reads_every_wrap_before_it_writes_any():
    place = _body(SECTIONS, "function placeFoldHelp(wrap)")
    assert "return () => {" in place
    # No style write outside the returned closure.
    before_write = place[: place.index("return () => {")]
    assert "help.style" not in before_write
    # Merged with L-general-650's fix of the same cause: the placement is a `{ read, write }` job on the shared observer
    # (`observeSize`, prefs.js), which runs every job's read before any write, in place of an observer of its own.
    wire = SECTIONS[SECTIONS.index("function wireFoldHelps()") :][:1400]
    assert "const job = { read: () => placeFoldHelp(wrap), write: (place) => place?.() };" in wire
    assert "observeSize(wrap, job);" in wire and "new ResizeObserver" not in SECTIONS


def test_a_new_composer_box_is_judged_by_the_size_observer_not_measured_at_its_build():
    boot = (ROOT / "frontend" / "js" / "editor-boot.js").read_text(encoding="utf-8")
    body = boot[boot.index("function editorHintPlaceholder(") :]
    body = body[: body.index("\n}\n")]
    # The first call joins the hint and returns; no getComputedStyle or clientWidth before that return.
    first = body[: body.index("if (wired) {")]
    assert "observeSize(box, { read: () => editorHintPlaceholder(box) });" in first
    assert "getComputedStyle" not in first and "clientWidth" not in first
    assert "observeSize(box, { read: () => editorHintPlaceholder(box) }, true)" not in body
