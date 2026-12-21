"""The guided tour follows what it points at, reaches folded settings and
says when there is no mind map (INBOX 426 y, images 87, 95, 96).

Measured with `scratchpad/ui-sweeps/tourfollow.js`: with content growing
above the companion step's control (no scroll, no resize), the old tour left
its ring 180px off the control; now 0. `tourfirst.js` walks basics into Notes
and the Settings section at 1184 to 1600 wide: the card covers its control in
no 50ms sample from the moment it shows, and the companion step (in the
closed "Atlas and faces" fold on a fresh notebook, so dropped from every run
before) is shown. `tourmaps.js`: with no map the maps section is one card that
says so.
"""

from __future__ import annotations

from pathlib import Path
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent
TOUR = frontend_text("tour.js")


def _body(name: str) -> str:
    start = TOUR.index(f"function {name}(")
    return TOUR[start : TOUR.index("\n}\n", start)]


def test_placement_keeps_the_wanted_box_and_never_nudges_a_frame_later() -> None:
    place = _body("tourPlaceFixed")
    assert "el._tourWant =" in place
    assert "requestAnimationFrame" not in place


def test_a_showing_step_is_watched_by_events_not_a_frame_loop() -> None:
    watch = _body("tourWatchFrame")
    assert "requestAnimationFrame(tourWatchFrame)" not in watch
    arm = _body("tourWatch")
    # No observer of its own (tests/test_frontend_wake_sources.py): the one body watch in status-bar.js calls its hook.
    assert "ResizeObserver" not in arm and "MutationObserver" not in arm
    assert "bodyNodesAdded.hook = ask" in arm and '"transitionend"' in arm and '"resize"' in arm
    assert "requestAnimationFrame(tourWatchFrame)" in arm
    assert "_tourWant" in watch
    assert "tourPosition()" in watch
    show = _body("tourShow")
    assert "tourWatch();" in show


def test_a_settings_step_opens_the_fold_its_control_is_in_and_the_close_folds_it() -> None:
    assert "tourOpenFoldsAround(step);" in _body("tourNavigate")
    assert "fold.open = true;" in _body("tourOpenFoldsAround")
    assert "fold.open = false;" in _body("tourClose")


def test_the_maps_section_says_when_there_is_no_map() -> None:
    assert 'unless: "map",' in TOUR
    assert "run.step.unlessText" in _body("tourRender")


def test_atlas_in_the_guide_head_is_a_disc_sized_to_the_title() -> None:
    """Image 86: the bust drawn in the guide head's 32px mark painted 47 by
    62px, hung 28px below the head and sat 15px under the middle of its two
    lines. The head's mark is a 2.5rem disc that keeps the drawing inside it
    (`guidehead.js`: centred on the words to 0px, inside the head, at 1440
    and 390)."""
    import re

    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rule = re.search(r"\.sheet-card-corner \.sheet-title > \.atlas-mark\s*\{([^}]*)\}", css)
    assert rule, "the guide head's mark has no rule of its own"
    assert "overflow: hidden" in rule.group(1)
    assert "height: 2.5rem" in rule.group(1)


def test_the_settings_steps_name_the_width_the_section_strip_changes_at() -> None:
    """The tour's Settings steps said the section strip showed from 640 and the
    picker below it; the strip is hidden below 820 and the picker shown there
    (`.settings-jump`, 07-whiteboard-misc.css; `p9.js`-style probe: strip hidden
    and picker 300x44 at 700, strip 212x32 at 820). Between 641 and 819 the
    three strip steps were planned and not shown (5 planned, 2 shown, so the
    count changed card to card) and the picker step was left out. The two
    `media` values are the CSS's own 820."""
    assert TOUR.count('media: "(min-width: 820px)"') == 3
    assert TOUR.count('media: "(max-width: 819.98px)"') == 1
    assert "640.02px" not in TOUR
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "@media (max-width: 819.98px) {\n  /* Beside the search field, not under it." in css


def test_a_hover_only_target_is_revealed_by_its_card_for_the_step() -> None:
    """INBOX 745 (d): "the hover menu button doesn show on the tour". The
    Library step "A card's menu" framed an empty square. Measured on the
    running app: the menu is 28px wide at opacity 1 during the step, and the
    class is gone after Next (0 `.tour-reveal`)."""
    wait = _body("tourWaitForTarget")
    assert wait.index("tourReveal(found.el)") < wait.index("tourVisible(found.el)")
    assert '.closest?.(".library-card")' in _body("tourReveal")
    assert "tourReveal(null)" in _body("tourClose")
    assert "tourReveal(null)" in _body("tourShow")
    root = ROOT / "frontend" / "css"
    shell = (root / "library-lazy.css").read_text(encoding="utf-8")
    assert ".library-card.tour-reveal .library-card-menu" in shell


def test_the_library_create_step_falls_back_to_the_empty_states_create() -> None:
    # An empty library hides the dock's Create (library.js `offerCreate`), so
    # the step must name the empty state's own button or it is dropped mid-walk
    # and the count goes from 4 to 3 (tour.js sweep, fresh notebook).
    """Source text: which button the tour finds depends on a running library; this pins the fallback selector."""
    at = TOUR.index('target: "#library-new-doc"')
    step = TOUR[at : TOUR.index("},", at)]
    assert 'or: "#library-empty-create"' in step
    assert "orText:" in step


def test_the_board_notes_step_is_left_out_of_a_phone_run() -> None:
    # The phone's top bar hides #wb-add-note (max-width 599.98px), so the step
    # carries the matching media query instead of being dropped when reached.
    """Source text: a phone run is a browser at phone width; this pins the step's phone guard."""
    at = TOUR.index('target: "#wb-add-note"')
    step = TOUR[at : TOUR.index("},", at)]
    assert 'media: "(min-width: 600px)"' in step


def test_a_tab_step_opens_the_fold_round_its_control_but_not_its_own_menu() -> None:
    """toursteps at 1440: Quick set sits in Reminders' closed More options (L-ui-modernisation-603), so the step was
    dropped mid-run ("3 cards walked of 4"); the fold round it opens, the Quick set menu itself stays shut."""
    navigate = _body("tourNavigate")
    tab = navigate[navigate.index("if (step.tab) {") :][:200]
    assert 'tourOpenFoldsAround(step, "parent");' in tab
    assert 'if (around === "parent") el = el?.parentElement;' in _body("tourOpenFoldsAround")
