"""The line under Save is where a save is confirmed, and after a long note it opened off the bottom of a phone."""

from tests._js_run import function, run

STANDS = """
let typed = ""; const $ = () => ({ value: typed }); const captureNeedsWords = {}; const shown = [];
const line = (textContent, error = false) => ({ textContent, classList: { contains: () => error }, scrollIntoView: (o) => shown.push(o.block) });
"""


def seen(body: str) -> list:
    return run(function("capture-ask.js", "captureNeedsWords.seen"), STANDS, body + " return shown;")


def test_a_line_that_says_something_is_brought_on_screen():
    assert seen('captureNeedsWords.seen(line("Saved."));') == ["nearest"]
    assert seen('captureNeedsWords.seen(line(""));') == []


def test_the_page_does_not_move_under_the_next_note_but_an_error_is_shown():
    assert seen('typed = "next"; captureNeedsWords.seen(line("Filed under Home."));') == []
    assert seen('typed = "kept"; captureNeedsWords.seen(line("Tessellate is not answering.", true));') == ["nearest"]
