"""Typing "dark" in the palette offers the theme switch first, not a screensaver.

Measured in the app before the fix: seven screensaver and settings rows stood
above it, because "light/dark" held the word only after a slash (scored as a
mid-word match and then dropped) and no row claimed the word as its name.
"""

from __future__ import annotations

import pytest

from tests._app_js import frontend_text
from tests.test_palette_command_leads_l3233 import _order
from tests.test_palette_guide_after_action_1449 import _ranked

TOGGLE = {"group": "Features", "label": "ph:circle-half Toggle light/dark", "keywords": "theme night", "names": ["dark", "dark mode", "light", "light mode"]}
ROWS = [
    {"group": "Everywhere", "label": "ph:image Screensaver: Dark room"},
    {"group": "Everywhere", "label": "ph:palette Appearance panel", "keywords": "dark theme"},
    TOGGLE,
]


@pytest.mark.parametrize("typed", ["dark", "dark mode", "light mode"])
def test_the_theme_switch_is_first(typed: str) -> None:
    assert _ranked(typed, ROWS)[0] == TOGGLE["label"]


def test_a_word_after_a_slash_starts_a_word() -> None:
    rows = [{"group": "Everywhere", "label": "ph:image Screensaver: Night hill"}, {"group": "Features", "label": "ph:x Toggle light/dark"}]
    assert "ph:x Toggle light/dark" in _ranked("dark", rows + [{"group": "Everywhere", "label": "ph:image Dark room"}])


def test_the_real_toggle_row_claims_its_names() -> None:
    """Source text: the row is built from the app's globals; `names` is what ranks it."""
    source = frontend_text("app-features.js")
    row = source[source.index('"ph:circle-half Toggle light/dark"') :][:300]
    assert 'names: ["dark", "dark mode", "light", "light mode"]' in row


def test_the_palette_chips_stand_under_its_head_row() -> None:
    """Source text: they were put after the input, inside `.search-field`, and drew over the typed words."""
    assert 'quickAddAttach($("finder-input"), "palette", { after: $("finder-input").closest(".finder-head")' in frontend_text("quickadd.js")


def test_words_that_made_an_act_get_no_nearest_guess() -> None:
    """"remind me to call mum friday 3pm" listed "Call the companion back" as the nearest command."""
    nearest = [{"label": "Call the companion back", "group": "Nearest", "held": True}]
    assert "Call the companion back" in _order("remind me to call mum friday", nearest), "with no act the guess stays"
    assert "Call the companion back" not in _order("remind me to call mum friday", nearest, act={"label": "Remind you"})
    assert "Call the companion back" not in _order("12*44+7 please", nearest, worked=[{"label": "12*44+7 is 535"}])
