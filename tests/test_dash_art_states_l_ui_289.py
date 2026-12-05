"""The constellation's empty, first-run and error states (L-ui-modernisation-289).

The owner: "this panel looks like a demo and not professional". The panel is
the Notebook constellation: a new notebook got a wide card of a near-empty sky,
and a failed count drew the same sky.
"""

from pathlib import Path

from tests._app_js import frontend_text


def _render():
    art = frontend_text("dash-art.js")
    start = art.index("async function renderArtWidget(body) {")
    return art, art[start : art.index("const holder", start)]


def test_counts_are_read_before_any_sky_is_drawn():
    _, head = _render()
    assert "await fetchDashStats()" in head and "catch" in head
    assert "artFailed(body," in head, "a failed count is the error state, never an empty sky"


def test_a_new_notebook_gets_the_empty_state_with_one_action():
    art, head = _render()
    assert "const ART_MIN_NOTES = 3;" in art
    assert "notes < ART_MIN_NOTES || !filed" in head
    assert "dashEmpty(" in head and 'run: "capture"' in head
    assert "more note" in head, "the first run says how many notes are left"


def test_the_error_state_offers_retry_and_drops_the_controls():
    art = frontend_text("dash-art.js")
    failed = art[art.index("function artFailed(") :][:900]
    assert "Retry" in failed and "renderArtWidget(body)" in failed
    assert ".art-controls" in failed and ".art-caption" in failed
    assert 'artFailed(holder.parentElement || holder, "The drawing library' in art
    assert "The art library didn't load." not in art


def test_help_says_when_it_appears():
    from tessellate.ai import help_topics_more

    text = Path(help_topics_more.__file__).read_text(encoding="utf-8")
    assert "once three notes are written" in text
