"""A control folded into a dock's ⋯ menu keeps its own short word (audit 1028 S21).

Select is one of the notes dock's folded actions (`data-fold-narrow`). Its
word ("Select", class `dock-word`) is clipped below 1400px, so the fold added
the control's title as a second word: "Select several notes to move, tag, or
delete together". Nowrap, that phrase made the phone menu 452px wide at 390
(left 8, right -70: clipped), and the view segment's two buttons 202px square
(`aspect-ratio: 1` at the menu's width). Measured after: the menu is 256px
wide inside the window, Select 241x44, the view buttons 104x44, and the sort
select, view segment and notes-per-page select are all the same width (216px at
390, 338 at 1280).
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import frontend_text
from tests._css_paths import sheets

ROOT = Path(__file__).resolve().parents[1]
PHONE = frontend_text("phone-shell.js")
CSS = re.sub(r"/\*.*?\*/", "", sheets("04-chat-dock-appearance.css", "07-whiteboard-misc.css"), flags=re.S)


def _fold() -> str:
    start = PHONE.index("function foldDockActions(")
    return PHONE[start : PHONE.index("\n}\n", start)]


def test_the_fold_reuses_a_controls_own_word_and_gives_it_back():
    body = _fold()
    assert 'querySelector(".dock-word")' in body
    assert 'classList.replace("dock-word", "dock-folded-word")' in body
    assert 'classList.replace("dock-folded-word", "dock-word")' in body, "unfolding restores the word"
    #: The title is the second word only for a control with no word of its own.
    assert body.index('querySelector(".dock-word")') < body.index("control.title")


def test_the_notes_sort_select_is_capped_only_in_the_row_not_in_the_menu():
    assert '[data-dock-name="notes"] .dock-arrange:not(.dock-arrange-folded) .select-shell' in CSS
    assert '[data-dock-name="notes"] .dock-arrange .select-shell' not in CSS


def test_a_dock_word_is_collapsed_by_the_screen_reader_clip_never_by_removal():
    """The exception for L429, written down: `.dock-word` is hidden below 1400px
    by the visually-hidden clip (1px box, `clip-path: inset(50%)`), so the word
    stays in the accessibility tree and names the icon-only control. Measured at
    320, 390, 820, 1024: the filter menu's word is 1x1 inside a 52x44 (touch) or
    52x28 button, and Select, 28x28 at 1024, is folded into the menu at 820 and
    below. Reads source text because the rule is CSS; the numbers are a browser run.
    """
    rule = re.search(r'\[data-dock-name="notes"\] \.dock-word \{(.*?)\}', CSS, flags=re.S).group(1)
    for declaration in ("position: absolute", "inline-size: 1px", "block-size: 1px", "overflow: hidden", "clip-path: inset(50%)"):
        assert declaration in rule
    assert "display: none" not in rule
