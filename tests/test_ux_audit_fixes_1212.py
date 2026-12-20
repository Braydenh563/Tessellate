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
    css = read("frontend/css/library-lazy.css")
    i = css.index("On a phone the title track gives way")
    block = css[i : i + 900]
    assert "@media (max-width: 599.98px)" in block
    #: L-whiteboard-110 gave the title what is left of the line with the counts on their own; the merged rule
    #: (this lane's basis, so a narrow title wraps instead of squeezing to nothing) still yields. 4rem since
    #: lane W (2026-12-13): at 8rem the menu, not the title, wrapped to a line of its own at 390.
    assert "flex: 1 1 4rem" in block and "flex-wrap: wrap" in block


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


def test_441_documents_dock_today_is_an_icon_and_help_goes_last_on_phones():
    # In the library bundle's own sheet, which comes with the button (out of the boot budget).
    css = read("frontend/css/library-lazy.css")
    i = css.index("L-ui-modernisation-441")
    block = css[i : i + 1200]
    assert "#library-docs-today > .ph-text" in block
    assert "#library-docs-help-toggle {" in block and "order: 9" in block


def test_443_reminder_removal_says_bin_like_the_toast():
    shell = read("frontend/js/shell-reminders.js")
    assert '{ label: "ph:trash Move to bin", run: deleteReminder' in shell
    assert 'label: "ph:trash Delete", run: deleteReminder' not in shell
    assert "to the bin?`" in read("frontend/js/reminder-triage.js")


def test_445_partial_map_toast_only_on_the_graph_tab():
    src = read("frontend/js/graph-render.js")
    assert 'if (part && !document.getElementById("tab-graph")?.classList.contains("hidden")) toast("Showing part' in src


def test_450_no_en_dash_in_skill_and_sort_copy():
    assert "–" not in read("src/tessellate/ai/skills.py")
    assert 'value="az">A to Z<' in read("frontend/index.html")


def test_451_menu_sheet_pads_its_last_row():
    css = read("frontend/css/09-editor.css")
    i = css.index(".action-menu-card > .action-menu {")
    assert "padding: 0 0 var(--space-2);" in css[i : i + 700]
