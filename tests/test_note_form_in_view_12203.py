"""L-general-12203: a form opened from a low note's menu (Remind me) is brought into view."""

from tests._js_run import function, run

STANDS = """
let inlineAction = null; const did = [];
const notePageClose = null;
const renderEntries = () => did.push("drawn");
const form = { scrollIntoView: (how) => did.push(how.block) };
const $ = () => ({ querySelector: (s) => (s === ".inline-action" && inlineAction ? form : null) });
"""


def test_the_form_is_scrolled_to_after_it_is_drawn() -> None:
    said = run(function("entry-menu.js", "toggleInline"), STANDS, 'toggleInline({ id: 1 }, "remind"); await new Promise((r) => setTimeout(r, 5)); return did;')
    assert said == ["drawn", "nearest"]


def test_closing_it_scrolls_nowhere() -> None:
    body = 'toggleInline({ id: 1 }, "remind"); toggleInline({ id: 1 }, "remind"); await new Promise((r) => setTimeout(r, 5)); return did;'
    assert run(function("entry-menu.js", "toggleInline"), STANDS, body) == ["drawn", "drawn"]
