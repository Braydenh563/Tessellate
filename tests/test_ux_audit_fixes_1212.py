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
    block = css[i : i + 700]
    assert "@media (max-width: 599.98px)" in block
    assert "flex: 1 1 8rem" in block and "flex-wrap: wrap" in block


def test_439_phone_note_meta_wraps_and_may_shrink():
    forms = read("frontend/css/01-forms-settings.css")
    assert ".entry-meta.note-meta:not(.is-measuring) {\n    flex-wrap: wrap;" in forms
    misc = read("frontend/css/07-whiteboard-misc.css")
    i = misc.index("L-ui-modernisation-439")
    assert "flex-shrink: 1;" in misc[i : i + 900]
