"""Source text: the sweep (companionentry.js) needs a browser and a long run; the wiring it depends on is read here.

L-general-1766: the companion's far ways are fetched before its first far move, and the portal's exit is a fade."""
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_mind_file_is_asked_for_when_the_companion_is_scheduled():
    text = (JS / "avatars-act.js").read_text()
    schedule = text.split("function nameMarkBuddySchedule()", 1)[1].split("const buddy =", 1)[0]
    assert 'ensureModule("companionMenu")' in schedule and "menuAsked" in schedule
    assert "menuAsked" in (JS / "avatars-state.js").read_text()


def test_portal_exit_fades_in_over_more_than_one_frame():
    text = (JS / "companion-travel.js").read_text()
    portal = text.split("portal(buddy, dx, dy, ctx)", 1)[1].split("ctx.ms = T;", 1)[0]
    assert "opacity: 0, offset: 0.6 }" in portal
    assert "opacity: 1, offset: 0.68 }" in portal
