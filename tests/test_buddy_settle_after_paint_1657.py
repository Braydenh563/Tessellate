"""The companion picks its first perch after a paint, not inside the build (INBOX 1657).

Measured 2026-12-05 at 4x CPU: the character job `syncNameMarkBuddy` ran 241 to 315 ms
at boot, 97 to 112 ms of it one `getBoundingClientRect` in the cover-box scan
(`nameMarkBuddySettle` -> `choose` -> `nameMarkBuddyNextSpot`). That read paid the whole
page's first layout, still dirty from the boot. The figure is hidden until the page holds
still for `NMB_SETTLE_QUIET_MS`, so starting the scan a frame later shows nothing different,
and the paint lays the page out for free.

Reads source text because: the order (scan scheduled after a frame, not inside the
build) is a timing property a unit test cannot observe without a browser; the measured
cost is in the e2e lag budgets.
"""

from __future__ import annotations

from tests._app_js import frontend_text

JS = frontend_text("avatars-views.js")  # a lazy companion file, not in app_js_text()


def test_the_first_perch_is_chosen_after_the_page_has_painted() -> None:
    settle = JS[JS.index("function nameMarkBuddySettle(") : JS.index("function nameMarkBuddyEnter(")]
    tail = settle[settle.index("const begin = () => {") :]
    # Both ways in (fonts still loading, or ready) wait for a painted frame, then a task.
    assert "afterFrames(() => setTimeout(begin), 1)" in tail
    assert "else begin();" not in tail
    assert "document.fonts.ready.then(begin, begin)" not in tail


def test_a_hand_over_nobody_can_see_is_made_at_once() -> None:
    # Measured 2026-12-05 at 4x CPU: the boot mood's hand-over (`setAtlasMood` -> `afterClean` ->
    # `nameMarkBuddyBlend`) was 75 to 107 ms, 80 to 107 of it forced layout, while the companion was still
    # hidden waiting for its perch (`nmb-away`): easing a change nobody can see bought nothing.
    atlas = frontend_text("atlas.js")
    mood = atlas[atlas.index("function setAtlasMood(") :]
    pick = mood[: mood.index("nmb.afterClean(() => nameMarkBuddyBlend(boxes, latest, 700)")]
    assert '!box.closest("#nm-buddy.nmb-away")' in pick
