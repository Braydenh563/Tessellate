"""The line under Save is where a save is confirmed, and after a long note it opened off the bottom of a phone."""

from tests._js_run import function, run

STANDS = """
let typed = ""; const $ = () => ({ value: typed }); const saveEntry = {}; const shown = [];
const line = (textContent, error = false) => ({ textContent, classList: { contains: () => error }, scrollIntoView: (o) => shown.push(o.block) });
"""


def seen(body: str) -> list:
    return run(function("capture-save.js", "saveEntry.seen"), STANDS, body + " return shown;")


def test_a_line_that_says_something_is_brought_on_screen():
    assert seen('saveEntry.seen(line("Saved."));') == ["nearest"]
    assert seen('saveEntry.seen(line(""));') == []


def test_the_page_does_not_move_under_the_next_note_but_an_error_is_shown():
    assert seen('typed = "next"; saveEntry.seen(line("Filed under Home."));') == []
    assert seen('typed = "kept"; saveEntry.seen(line("Tessellate is not answering.", true));') == ["nearest"]


def test_every_way_a_save_ends_brings_its_line_on_screen():
    for name in ("saveEntry", "saveEntryAsDraft"):
        body = function("capture-save.js", name)
        #: Nothing written, over the limit, and done (saved or failed).
        assert body.count("saveEntry.seen(status)") == 3, name
