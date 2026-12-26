"""Source text: the row layout is a CSS grid and a media rule that only a browser lays out, so the test pins the rules that the measurement came from.

L-chat-143: a derived fact's row is one line (tick, text and meta, actions). Measured in the app: 142px a row
before, 63px. Since 2026-12-22 the kind is a word of the meta line, not a pill in a column of its own, and a phone
keeps the same line with every act in the row's menu (190px a row before, 61 to 131px after), so the narrow stack
this file used to pin is gone for the rows with a tick."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")  # moved with the Settings bundle
JS = (ROOT / "frontend" / "js" / "settings-controls-learned.js").read_text(encoding="utf-8")


def test_the_row_is_a_grid_of_tick_text_actions_at_every_width():
    row = re.search(r"\.learned-row \{([^}]*)\}", CSS).group(1)
    assert "display: grid" in row and '"pick text acts" "pick meta acts"' in row
    assert "acts" in re.search(r"\.learned-row > .learned-acts \{([^}]*)\}", CSS).group(1)
    assert "pick" in re.search(r"\.learned-row > .learned-select \{([^}]*)\}", CSS).group(1)
    assert not re.search(r"@media \(max-width: 599.98px\) \{\s*\.learned-row \{", CSS)
    for name in ("text", "meta"):
        rule = re.search(r"\.learned-%s \{([^}]*)\}" % name, CSS).group(1)
        assert f"grid-area: {name}" in rule and "margin: 0;" in rule


def test_the_kind_is_said_in_the_line_and_a_phone_has_one_button():
    body = JS[JS.index("function learnedRow(fact)") : JS.index("async function renderLearnedList")]
    assert "const parts = [learnedKindLabel(fact.kind)];" in body and '"chip"' not in body
    assert "matchMedia(PHONE_ACTION_SHEET).matches ? kebabMenu(acts, more)" in body
