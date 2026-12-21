"""Source text: the empty notebook's dashboard line is the next action (L-chat-957): "Write your first note", a button that
opens a new note with the capture field focused (`startNewNote`)."""

from pathlib import Path

JS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "js"
DASH = (JS_DIR / "dashboard.js").read_text(encoding="utf-8")
CARDS = (JS_DIR / "dashboard-cards.js").read_text(encoding="utf-8")


def test_an_empty_notebook_says_write_your_first_note_as_a_button_that_starts_a_note():
    assert 'if (n === 0 && !space) bits.push(["first", "Write your first note."]);' in DASH
    body = CARDS[CARDS.index("refreshAiGreeting.firstNote = function (bit)"):]
    body = body[: body.index("\n};\n")]
    assert 'addEventListener("click", () => startNewNote())' in body and 'type = "button"' in body


def test_the_pleasantry_lines_are_gone_from_an_empty_dashboard():
    assert '"No notes yet"' not in DASH[DASH.index("async function renderDashSubmessage"):DASH.index("function renderDashboardGreeting")]
