"""Half-window pass (owner, 2026-10-25): the rules that keep the shell inside a narrow window.

Each test pins one measured fix from `scratchpad/ui-sweeps/halfwindow.js`
(overflow, off-viewport controls, overlaps, blank bars). They read the CSS
text because the suite cannot see a layout; the sweep is the measurement.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import FORMER_10, sheets

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def test_settings_pane_dock_with_only_a_hidden_title_is_hidden():
    """Settings, Models at half width was a blank bordered bar: the jump list hides the title."""
    text = _css("settings-controls-lazy.css")
    assert "h3.jump-echo:only-child" in text
    # P32: clipped, not display: none, so the pane keeps its heading in the accessibility tree.
    assert "clip-path: inset(50%)" in text.split("h3.jump-echo:only-child", 1)[1].split("}", 1)[0]


def test_focus_mode_thumb_bar_sits_on_the_bottom_edge():
    """Focus mode draws over the tab bar, so the bar must not leave its band blank."""
    text = _css("library-lazy.css")
    assert "#tab-documents.doc-focus .doc-phone-bar" in text


def test_note_row_end_cluster_is_in_the_flow_under_600():
    """The note's menu button stood on its time and hung below the card (measured at 560)."""
    text = sheets(*FORMER_10)
    block = text.split("#entry-list > li :is(.entry-actions, .entry-meta-end) {", 1)[1].split("}", 1)[0]
    assert "position: static" in block
    assert "#entry-list > li .menu-wrap > button" in text


def test_answer_folds_are_flat_not_boxed_buttons():
    """Sources, Grounded in and Why this answer sit in a framed card: no resting box."""
    text = _css("07-whiteboard-misc.css")
    # The other branch adds `.story-mode-btn` to the same list.
    assert re.search(r":not\(\.fold-summary, \.chat-sources-summary[^)]*\) \{", text)


def test_chat_suggestions_wrap_under_600_instead_of_fading():
    text = "\n".join(_css(n) for n in ("02-chat-graph.css", "03-dashboard-widgets.css", "07-whiteboard-misc.css"))
    # One rule at every width now: the starters are a grid of cards, a list on a phone.
    block = text.split("\n.chat-empty #chat-suggest > .chip {", 1)[1].split("}", 1)[0]
    assert "white-space: normal" in block
    assert "overflow-x: auto;\n    scrollbar-width: none;\n    mask-image" not in text.split("choice controls, the owner", 1)[0]


def test_ask_box_hides_the_lone_sparkle_and_the_model_picker_takes_the_row():
    assert ".ask-composer-icon {\n    display: none;" in "\n".join(_css(n) for n in ("02-chat-graph.css", "03-dashboard-widgets.css", "07-whiteboard-misc.css"))
    # The picker is the arrange zone of Ask's dock now (L-ui-modernisation-6953): folded, it has the menu's whole width.
    folded = _css("07-whiteboard-misc.css").split(".dock-menu-list > .dock-arrange-folded > .select-shell,", 1)[1]
    assert "width: 100%;\n  max-width: none;" in folded.split("}", 1)[0]


def test_documents_dock_closes_up_so_the_more_menu_stays_on_the_row():
    text = _css("library-lazy.css")
    block = text.split("dock's own share of a 44px target stays. */\n", 1)[1].split("\n}\n", 1)[0]
    assert "column-gap: var(--space-1)" in block
    assert ".doc-view-cluster .seg > button" in block


def test_companion_blocks_browser_touch_scroll_so_a_drag_is_not_cancelled():
    text = _css("characters-lazy.css")  # the companion rules moved there (L-world-class-350)
    assert "#nm-buddy { transition: opacity var(--motion-base) var(--ease-out); touch-action: none; }" in text


def test_ask_header_group_shrinks_and_wraps_instead_of_running_past_the_card():
    # Every dock's fold keeps it inside the card now, Ask's with the rest (L-ui-modernisation-6953).
    from tests._app_js import index_html_text

    assert '<div class="dock" data-dock-name="ask" data-dock-more="ask-more-menu"' in index_html_text()
    assert "ask-header-actions" not in _css("01-forms-settings.css"), "the group's own rule went with it"
