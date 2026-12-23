"""Source text: each fix is wiring or CSS that only a running browser shows; measured there first.

Small faults a new person met, most on a phone (rows L-ui-modernisation-3002 to 3243 and neighbours, 2026-12-22)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"


def read(rel: str) -> str:
    return (FRONT / rel).read_text(encoding="utf-8")


def test_a_note_box_says_and_keeps_the_way_out_of_tab():
    """L-ui-modernisation-3002: Escape then Tab left a note box only within 2 s, and nothing said it."""
    keys = read("js/documents-wiring.js")
    keymap = keys[keys.index("function noteSurfaceKeymap") :]
    assert 'key: "Escape", run: docCmKeymap.arm' in keymap
    assert "docTakeTabEscape()) return false" in keymap
    assert "docCmHands.disarm(CM)" in keys
    assert "capture-tab-hint" in read("surfaces/notes.html")
    assert '"Esc then Tab"' in read("js/shortcut-fixed.js")


def test_the_tour_is_taken_up_where_it_was_left():
    """L-ui-modernisation-3005: left at step 2 of 4, Take the tour began at step 1 again."""
    tour = read("js/tour.js")
    assert "index: tourResumeAt(steps, sectionId)" in tour
    assert "tourRemember(run, finished)" in tour
    assert "function tourResumeAt(" in read("js/tour-sections.js")


def test_one_long_contents_group_runs_in_columns():
    """L-ui-modernisation-2952: thirty notes in one category made one column 1,770px wide."""
    css = read("css/library-lazy.css")
    rule = css[css.index(".contents-column:only-child > .contents-section:only-child > .contents-list") :][:400]
    assert "repeat(auto-fill, minmax(min(22rem, 100%), 1fr))" in rule


def test_atlas_tucks_away_on_a_phone_with_no_clear_place():
    """L-ui-modernisation-3103: at 390 wide it stayed over the chat's controls when no step along its edge cleared them."""
    place = read("js/avatars-place.js")
    assert 'tab === "chat" && innerWidth < 600' in place and 'buddy.toggleAttribute("data-crowded", crowded)' in place
    assert "#nm-buddy[data-crowded] { visibility: hidden; }" in read("css/characters-lazy.css")
    assert 'buddy.removeAttribute("data-crowded")' in read("js/avatars-travel.js")


def test_the_phone_chat_notice_folds_once_an_answer_is_on_screen():
    """L-general-3102: at 390 the no-model banner stayed after the first answer."""
    css = read("css/09-editor.css")
    assert "#tab-chat:has(#chat-messages > .msg.assistant) #chat-offline {\n    display: none;" in css


def test_a_phones_expand_all_shares_the_section_tabs_row():
    """L-ui-modernisation-3120: it took 52px above the tabs for one button."""
    css = read("css/settings-controls-lazy.css")
    block = css[css.index("L-ui-modernisation-3120") :][:1200]
    assert "max-width: 599.98px" in block
    assert ".settings-fold-all:only-child" in block
    assert "& + .pane-tabs-bar" in block and "padding-inline-end: var(--target-min)" in block


def test_a_phones_page_picker_takes_most_of_its_row():
    """L-ui-modernisation-3242: "Background tas…" beside a search field as wide."""
    css = read("css/07-whiteboard-misc.css")
    block = css[css.index("L-ui-modernisation-3242") :][:600]
    assert "flex: 30 1 9rem" in block and "flex: 1 1 7rem" in block


def test_a_zoomed_layout_keeps_its_names_and_its_messages():
    """L-general-3132: 260px cut the category names at 200% text; a short window gave the notice the messages' room."""
    js = read("js/sidebar-resize.js")
    assert "getComputedStyle(document.documentElement).fontSize) / 16" in js and "SIDEBAR_VIEWPORT_SHARE * textScale()" in js
    assert "@media (max-width: 599.98px), (max-height: 499.98px)" in read("css/09-editor.css")


def test_heat_map_days_can_be_aimed_at_and_the_first_shade_shows():
    """L-general-4802: 12px days on touch, and one note looked like none (1.42:1)."""
    css = read("css/03-dashboard-widgets.css")
    assert "--heat-cell-max: 1.25rem" in css[css.index("L-general-4802") :][:200]
    assert "opacity: 0.45" in css[css.index(".heat-1 {") :][:80]
