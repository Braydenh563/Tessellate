"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

L-general-76: a companion on the window's bar or hang goes to the new tab's kept spot.

After a reload it sat on the dashboard's bar, and the bar/hang shortcut in
`nameMarkBuddyTabChanged` ("a bar is the window's, it goes on over the new
page") kept it there, so the spot kept on Notes was never taken (2 runs in 3
at 1280x720, a one-off sweep, finding in CHANGELOG).
"""

from pathlib import Path

AVATARS = Path(__file__).resolve().parent.parent / "frontend" / "js" / "avatars.js"


def test_bar_shortcut_yields_to_a_kept_spot() -> None:
    """Source text: the branch order inside nameMarkBuddyTabChanged needs a booted companion, a reload and a tab switch; the throwsettle1402 sweep (scratchpad/ui-sweeps) measures where it lands in a browser."""
    from tests._app_js import raw_with_pieces

    js = raw_with_pieces("avatars.js")  # avatars.js split into avatars-*.js
    start = js.index('if ((nmb.perch === "bar" || nmb.perch === "hang") && !nmb.away) {')
    body = js[start : start + 900]
    kept = body.index("nameMarkBuddySpots()[tab]")
    assert kept < body.index("nameMarkBuddyFollow()"), "the kept spot is checked before following the bar"
    assert "nameMarkBuddyQueuePlace()" in body[kept : kept + 120]
