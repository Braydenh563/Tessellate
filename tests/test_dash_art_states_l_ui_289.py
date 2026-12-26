"""Source text: which state a failed or slow answer ends in is the shape of a browser-only render (the sweep refuses
each request in turn).

The constellation's empty, first-run and error states (L-ui-modernisation-289).

The owner: "this panel looks like a demo and not professional". The panel is
the Notebook constellation: a new notebook got a wide card of a near-empty sky,
and a failed count drew the same sky.
"""

import re

from tests._app_js import JS_DIR, frontend_text

CSS_DIR = JS_DIR.parent / "css"


def _render():
    art = frontend_text("dash-art.js")
    start = art.index("async function renderArtWidget(body) {")
    return art, art[start : art.index("const holder", start)]


def test_counts_are_read_before_any_sky_is_drawn():
    _, head = _render()
    assert "await Promise.all([fetchDashStats()," in head and "catch" in head
    assert "artFailed(body," in head, "a failed count is the error state, never an empty sky"


def test_a_new_notebook_gets_the_empty_state_with_one_action():
    art, head = _render()
    assert "const ART_MIN_NOTES = 3;" in art
    assert "total < ART_MIN_NOTES || !filed" in head
    assert "dashEmpty(" in head and 'run: "capture"' in head
    assert "more note" in head, "the first run says how many notes are left"


def test_the_error_state_offers_retry_and_drops_the_controls():
    art = frontend_text("dash-art.js")
    failed = art[art.index("function artFailed(") :][:900]
    assert "Try again" in failed and "renderArtWidget(body)" in failed
    assert ".art-foot" in failed and ".art-legend" in failed, "the line, the buttons and the key go with the sky"


def test_no_step_can_leave_the_card_waiting():
    """The owner, 2026-12-22: "constellation not loading??", and it was the skeleton, for ever. The sky is
    drawn in the same task as its card from answers that both have a deadline, and a drawing that throws
    is the error state with Retry; there is no library to wait for and no empty holder to shimmer."""
    art = frontend_text("dash-art.js")
    _, head = _render()
    assert re.search(r"const ask = \(path\) => apiJson\(path, \{ timeoutMs: ART_NAMES_MS \}\)\.catch\(\(\) => null\)", head)
    for asked in ("/insights/sky", "/insights/sky/between"):
        assert f'ask("{asked}")' in head, "slow names cost the names only"
    assert "notes ||= [];" in head and "The notes behind the stars didn't load" in art, "and the caption owns up to it"
    assert int(re.search(r"const ART_NAMES_MS = (\d+);", art).group(1)) <= 8000
    stats = frontend_text("dashboard-widgets.js") + frontend_text("dashboard.js") + frontend_text("dashboard-cards.js")
    assert re.search(r"/insights/stats[^;]*timeoutMs", stats, re.S)
    start = art[art.index("function startArt(holder, view = null) {") :]
    assert "async function startArt" not in art and "await" not in start[: start.index("Object.assign(window")]
    assert re.search(r"try \{\s+artInstance = artStill\(sketch, holder\);\s+\} catch \(error\) \{[^}]*artFailed\(", start)
    assert ".art-holder:empty" not in "".join(p.read_text(encoding="utf-8") for p in CSS_DIR.glob("*.css"))


def test_help_says_when_it_appears():
    from tessellate.ai import help_topics_more

    art = next(t for t in help_topics_more.MORE_TOPICS if t["id"] == "constellation")
    assert "once three notes are written" in art["body"]
