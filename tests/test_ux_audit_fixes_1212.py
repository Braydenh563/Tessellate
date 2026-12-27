"""Source text: the audit fixes (L-ui-modernisation-436 to 453) are CSS and click wiring a fast test cannot render; each guard names the line the measured probe changed."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_436_capture_save_has_in_flight_guard():
    src = read("frontend/js/capture-save.js")
    assert src.count("if (saveEntry.busy) return;") == 2
    assert src.count("saveEntry.busy = false;") >= 3
    assert "captureSaveBusy" not in src


def test_437_click_away_reads_the_dispatch_path():
    src = read("frontend/js/phone-shell.js")
    assert 'composedPath().some((node) => node.matches?.(".notif-wrap, .action-menu"))' in src
    assert 'event.target.closest(".notif-wrap, .action-menu")' not in src


def test_438_board_card_title_track_yields_on_phones():
    """The title squeezed to nothing beside its counts and menu. A board is the Library's row since 2026-12-22: below 820
    the title takes every column but the menu's, with its facts on a line of their own under it."""
    css = read("frontend/css/library-lazy.css")
    i = css.index("/* A phone, and a window zoomed to twice its size: the title over one line of facts")
    block = css[i : i + 1800]
    assert "@media (max-width: 819.98px)" in block and "minmax(0, 1fr)" in block
    title = block[block.index(".library-list .library-card-title") :]
    assert "grid-column: 2 / 4" in title[: title.index("}")] and "grid-row: 1" in title[: title.index("}")]


def test_439_phone_note_meta_wraps_and_may_shrink():
    forms = read("frontend/css/01-forms-settings.css")
    assert ".entry-meta.note-meta:not(.is-measuring) {\n    flex-wrap: wrap;" in forms
    misc = read("frontend/css/07-whiteboard-misc.css")
    # The shrink moved from a phone-only rule to the card rule itself (fonts-a, 1440), and with L-general-1300 (the card is a
    # column again, the details always a row under the links) to the card's parts: `min-width: 0` on each, no flex basis on
    # the line, so it is never wider than the card and `fitNoteMetas` still sees the overflow to fold.
    part = misc.index("#entry-list:not(.is-rows) > li:not(.list-window-sentinel) > * {")
    assert "min-width: 0;" in misc[part : part + 200]
    i = misc.index("li:not(.list-window-sentinel, :has(textarea)) > .entry-meta {")
    assert "flex:" not in misc[i : misc.index("}", i)]


def test_440_ai_status_popup_anchors_to_the_bar_on_phones():
    css = read("frontend/css/10-responsive.css")
    i = css.index("L-ui-modernisation-440")
    block = css[i : i + 700]
    assert "position: static" in block and "left: var(--space-4)" in block


def test_441_documents_dock_today_is_an_icon_on_phones():
    # In the library bundle's own sheet, which comes with the button (out of the boot budget).
    css = read("frontend/css/library-lazy.css")
    i = css.index("L-ui-modernisation-441")
    block = css[i : i + 1200]
    assert "#library-docs-today > .ph-text" in block
    # The '?' stays by its title, as on every other tab: New document floats now, so the row has the room.
    assert "#library-docs-help-toggle" not in block and '"library-docs-new",' in read("frontend/js/phone-shell.js")


def test_443_reminder_removal_says_bin_like_the_toast():
    shell = read("frontend/js/shell-reminders.js")
    assert '{ label: "ph:trash Move to bin", run: late(() => loadReminders.binOne(reminder))' in shell
    assert 'label: "ph:trash Delete"' not in shell
    assert "to the bin?`" in read("frontend/js/reminder-triage.js")


def test_445_partial_map_toast_only_on_the_graph_tab():
    """Source text: the toast is one line behind a tab check; it lives with the drawing that finds the map cut short."""
    src = read("frontend/js/graph-canvas-pane.js")
    assert 'if (part && !document.getElementById("tab-graph")?.classList.contains("hidden")) toast("Showing part' in src


def test_450_no_en_dash_in_skill_and_sort_copy():
    assert "–" not in read("src/tessellate/ai/skills.py")
    assert 'value="az">A to Z<' in read("frontend/index.html")


def test_451_menu_sheet_pads_its_last_row():
    css = read("frontend/css/09-editor.css")
    i = css.index(".action-menu-card > .action-menu {")
    assert "padding: 0 0 var(--space-2);" in css[i : i + 700]
