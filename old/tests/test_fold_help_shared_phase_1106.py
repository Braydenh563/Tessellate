"""Source text: a forced layout is a timing cost no unit test observes; the shape that avoids it is pinned here.

L-general-1106: Settings' fold '?' had an observer of its own. Observers deliver in creation order, and the shared one
(`observeSize`, prefs.js) before it writes `--pane-dock-h` on the pane, which restyles the whole pane: the fold observer's first
rect read paid that style pass inside its callback (52ms median, 102 max at 4x, 5 opens, 300 notes). In the shared observer the
fold's reads run with every other job's reads, before any job's write, as the Graph options folds already do.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = (ROOT / "frontend" / "js" / "settings-sections.js").read_text(encoding="utf-8")


def _body(src: str, head: str) -> str:
    start = src.index(head)
    return src[start : src.index("\n  }\n", start)]


def test_the_fold_help_has_no_observer_of_its_own():
    assert "new ResizeObserver" not in SECTIONS
    assert "foldHelpObserver" not in SECTIONS


def test_the_fold_help_is_a_job_of_the_shared_observer_reading_before_any_write():
    wire = _body(SECTIONS, "function wireFoldHelps()")
    assert "read: () => placeFoldHelp(wrap)" in wire
    assert "write: (write) => write?.()" in wire
    assert "observeSize(wrap, place);" in wire
    assert 'observeSize(wrap.querySelector(":scope > details > summary"), place);' in wire
    place = _body(SECTIONS, "function placeFoldHelp(wrap)")
    assert "help.style" not in place[: place.index("return () => {")]
