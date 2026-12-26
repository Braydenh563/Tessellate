"""Source text: the rules pinned are CSS declarations and call-site strings a browser-free test cannot render; each was
measured in the running app when it landed.

L-ui-modernisation-496: Settings opens on General, and the palette's empty list ranks places first and leaves
out the tab you are on."""

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_settings_opens_on_general_without_a_section():
    assert 'async function openSettingsModal(section = "general", scrollToId = null)' in (JS / "settings.js").read_text(encoding="utf-8")


def test_the_empty_palette_ranks_places_first_and_drops_the_current_tab():
    src = (JS / "app-palette.js").read_text(encoding="utf-8")
    assert 'prefs.get("activeTab", "")' in src and "c.tab === here" in src
    assert "place(b) - place(a) || used(b) - used(a)" in src


def test_the_onboarding_card_has_one_height_floor_and_a_pinned_footer():
    """L-ui-modernisation-483: measured 480 px at 1440 and 560 px at 390 on every step, Next at the same y."""
    css = (JS.parent / "css" / "first-run-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index("#onboarding-card {") :].split("}", 1)[0]
    #: Capped since 2026-12-22: the floor outgrew a 420 px window and cut the card off.
    assert "min-block-size: min(30rem, 88dvh);" in rule and "flex-direction: column;" in rule
    assert "#onboarding-card > .onboarding-footer {\n  margin-top: auto;" in css
    assert "min-block-size: 35rem;" in css


def test_the_timeline_vocabulary_is_one_set_of_words():
    js = (Path(__file__).resolve().parents[1] / "frontend/js/timeline.js").read_text()
    html = (Path(__file__).resolve().parents[1] / "frontend/index.html").read_text()
    css = (Path(__file__).resolve().parents[1] / "frontend/css/06-timeline-dialogs.css").read_text()
    assert '"Boards & maps"' in js and 'board: "Board"' in js
    assert 'placeholder="Find anything here"' in html
    assert ".timeline-table th:nth-child(4)" in css


def test_a_narrow_dock_never_clips_its_title_and_a_pointer_phone_reserves_no_empty_row():
    css = (Path(__file__).resolve().parents[1] / "frontend/css/07-whiteboard-misc.css").read_text()
    assert ".dock .dock-identity {\n    flex: 1 1 auto;\n    min-width: 0;" in css
    #: The row's ⋯ stands in the row's own line on a phone, so no line is kept for hover actions (2026-12-22).
    #: One rule for every row since 2026-12-26 (`.row-quick`).
    rows = (Path(__file__).resolve().parents[1] / "frontend/css/01-forms-settings.css").read_text()
    assert "@media (hover: none), (max-width: 599.98px) {\n  .row-quick {\n    display: none;" in rows


def test_a_gist_that_is_the_notes_own_opening_is_not_drawn_twice():
    js = (Path(__file__).resolve().parents[1] / "frontend/js/entry-card.js").read_text()
    tabs = (Path(__file__).resolve().parents[1] / "frontend/js/note-cards-late.js").read_text()
    assert "function gistRepeatsOpening(gist, content)" in tabs
    assert "entry.gist && isLong && !gistRepeatsOpening(entry.gist, entry.content)" in js


def test_a_connector_label_stays_on_the_targets_line():
    css = (Path(__file__).resolve().parents[1] / "frontend/css/diagram-lazy.css").read_text()
    assert 'content: "·\\00a0";' in css
    assert ".dgm-join-label {\n  flex: none;\n  max-inline-size: 50%;\n  overflow-wrap: break-word;" in css
