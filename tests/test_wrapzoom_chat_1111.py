"""Chat and Graph keep their rows, their rings and their panels apart at every
zoom and resolution (the owner, 2026-11-11: "make sure the wrapping and ui
issues arent an issue anywhere else from zoom or resolution").

Measured by `scratchpad/ui-sweeps/wrapzoom-chat.js` over ten viewports
(1280x720 to 2560x1440 at 100 %, 125 %, 150 % and 200 %, and 768x1024).
These pin what the fixes rest on; the ring rooms are in
`tests/test_ring_room.py`, the chat strip's band in `tests/test_chat_dock.py`
and the panel observer in `tests/test_graph_popup_room.py`.
"""

from __future__ import annotations

from tests._css_paths import FORMER_08, sheets  # 08-consistency.css was dissolved (UI plan 13b)

import re
from pathlib import Path

from tests._css_paths import CSS_DIR
from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parent.parent
HTML = index_html_text()
GRAPH_CSS = (CSS_DIR / "02-chat-graph.css").read_text(encoding="utf-8")
WIDGETS_CSS = (CSS_DIR / "03-dashboard-widgets.css").read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_the_selection_dock_is_at_the_foot_not_over_the_columns_panels():
    """At the height of the topic's card it covered its name: 137px at 1280x720, all of it at 768x1024.
    Intent moved 2026-12-22: at the map's foot (tests/test_graph_selection_dock_fit_l113.py)."""
    rule = _rule(GRAPH_CSS, ".dock.graph-selection-dock")
    assert "top:" not in rule and "bottom: var(--space-3)" in rule


def test_the_selection_dock_keeps_one_row_by_losing_its_words():
    """792px with its words: two rows and 114px tall at 768."""
    bar = re.search(r'id="graph-selection-dock".*?</div>', HTML, re.S).group(0)
    buttons = re.findall(r"<button [^>]*>.*?</button>", bar, re.S)
    worded = [b for b in buttons if "icon-only" not in b]
    #: Seven since Link to one (L-graph-29); measured one row at 768 (592px), 900, 1099 and 1440 (2026-12-06).
    assert len(worded) == 7
    assert all('<span class="dock-word">' in b for b in worded)
    band = GRAPH_CSS[GRAPH_CSS.index("@media (max-width: 1099.98px) {\n  .graph-selection-dock .dock-word") :]
    band = band[: band.index("\n}\n")]
    assert "clip-path: inset(50%)" in band and "display: none" not in band
    assert ".graph-selection-dock > button:has(> .ph-lead + .dock-word)" in band


def test_the_map_dock_keeps_one_row_with_a_highlight_on():
    """Clear highlight's 144px sent the actions to a second row at 768."""
    #: Exit focus left the dock for the focus chip (L-graph-32: one way out, and the chip names the note).
    assert '<span class="dock-word">Clear highlight</span></button>' in HTML
    assert '.dock[data-dock-name="graph"] .dock-find .dock-word' in GRAPH_CSS
    band = GRAPH_CSS[GRAPH_CSS.index("@media (min-width: 600px) and (max-width: 1099.98px) {\n  .dock[data-dock-name=\"graph\"] > .dock-find") :]
    assert "flex-basis: 8rem" in band[: band.index("\n}\n")]


def test_an_option_rows_clip_skips_the_picker_shell():
    """The label clip matched `span.select-shell` too, and cut the opener's
    whole focus ring on four pickers at every viewport."""
    assert ".graph-option-row > span:not(.select-shell) {" in WIDGETS_CSS
    assert not re.search(r"\.graph-option-row > span \{", WIDGETS_CSS)
    assert not re.search(r"\.graph-option-row > span,", WIDGETS_CSS)


def test_a_code_or_table_bar_keeps_its_actions_on_one_row():
    """In a 331px chat bubble the label took two lines and the actions
    wrapped under each other: an 81px head over a two-row table."""
    themes = (CSS_DIR / "05-sidebars-themes.css").read_text(encoding="utf-8")
    actions = _rule(themes, ".code-actions")
    assert "flex-wrap: nowrap" in actions and "flex: none" in actions
    label = _rule(themes, ".code-lang")
    assert "text-overflow: ellipsis" in label and "min-width: 0" in label and "white-space: nowrap" in label
    js = (ROOT / "frontend" / "js" / "table-block.js").read_text(encoding="utf-8")
    assert "label.title = label.textContent;" in js


CONSISTENCY_CSS = sheets(*FORMER_08)
FOOT_CSS = (CSS_DIR / "answer-foot-lazy.css").read_text(encoding="utf-8")


def test_the_chat_subline_shrinks_after_the_title_instead_of_running_under_the_actions():
    """With the web panel open the head is 350px wide: the title gave up to its
    4rem floor and the model, turns, window and token chips (330px, held at
    `flex: 0 0 auto`) ran 53px past it, the token count under Fork and
    Compress (wrapzoom-chat, chat-web-panel 1280x720: scroll 404 in 350)."""
    title = _rule(CONSISTENCY_CSS, ".chat-toolbar .chat-headline > :first-child")
    assert re.search(r"flex: 0 \d{2,} auto", title), "the title must yield before the subline does"
    subline = _rule(CONSISTENCY_CSS, ".chat-toolbar .chat-subline")
    assert "flex: 0 1 auto" in subline and "min-width: 0" in subline
    assert "flex: 0 0 auto" not in subline
    chip = _rule(CONSISTENCY_CSS, ".chat-toolbar .chat-subline > .chat-usage:not(.chat-context-pill)")
    assert "overflow: hidden" in chip and "text-overflow: ellipsis" in chip
    # The window pill keeps its width: its separator dot is drawn outside its box.
    assert "flex-shrink: 0" in _rule(CONSISTENCY_CSS, ".chat-toolbar .chat-subline > .chat-context-pill")


def test_every_chip_in_the_subline_names_itself_when_it_is_cut():
    """A chip that can end in an ellipsis carries its full words in `title`."""
    row = HTML[HTML.index('class="chat-subline"') :]
    row = row[: row.index("chat-compressed")]
    for ident in ("chat-active-model", "chat-private-mark", "chat-turns", "chat-context"):
        tag = re.search(r'<(?:button|span)[^>]*id="%s"[^>]*>' % ident, row, re.S).group(0)
        assert 'title="' in tag, ident


def test_the_ask_answers_foot_row_does_not_bleed_past_its_column():
    """`.answer-foot-bar` bleeds a ring's width (4px) each side so its chips sit
    where the text does; in Ask's column, which has no padding of its own, the
    right bleed was 4px of scrollable overflow (client 451, scroll 455 at
    1280x720; 726/730 at 1920). The column's bar keeps its left bleed only."""
    rule = _rule(FOOT_CSS, ".chat-half > .answer-foot-bar")
    assert re.search(r"margin-right: 0", rule)
