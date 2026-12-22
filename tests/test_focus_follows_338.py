"""L-ui-modernisation-338: focus goes into what a command opens, and back to the opener on close."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_palette_run_settles_focus_into_what_it_opened():
    src = frontend_text("app-palette.js")
    run = src.split("function paletteRun(match) {")[1].split("function paletteSettleFocus() {")[0]
    assert "paletteSettleFocus();" in run
    body = src.split("function paletteSettleFocus() {")[1][:1500]
    assert (
        "#tab-bar" in body
        and "dialog[open]" in body
        and "#space-menu" in body
        and ".help-popover" in body
    )


def test_the_settle_looks_for_a_control_that_is_drawn_and_looks_again():
    """Bug hunt 2026-12-22: a hidden first control or panel took no focus and a board arrives after the first look, so
    opening the Library or a board from the palette left the focus on the old page's tab."""
    body = (
        frontend_text("app-palette.js")
        .split("function paletteSettleFocus() {")[1]
        .split("async function openPalette")[0]
    )
    assert ".find(drawn)?.focus(" in body and '[role=tabpanel]:not(.hidden)")].find(drawn)' in body
    assert "settle([350, 650, 1000]);" in body and "own.signal.aborted" in body, (
        "a key pressed since ends the looking"
    )


def test_ocr_workspace_and_recovery_dialog_return_focus():
    assert "overlay.ocrOpener = document.activeElement" in frontend_text("library-ocr-workspace.js")
    assert "focusBackTo(overlay.ocrOpener" in frontend_text("library-ocr-pages.js")
    assert "focusBackTo(back, \"#tab-bar [aria-selected='true']\")" in frontend_text(
        "account-recovery.js"
    )
