"""L-ui-modernisation-338: focus goes into what a command opens, and back to the opener on close."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_palette_run_settles_focus_into_what_it_opened():
    src = frontend_text("app-palette.js")
    run = src.split("function paletteRun(match) {")[1].split("function paletteSettleFocus() {")[0]
    assert "paletteSettleFocus();" in run
    body = src.split("function paletteSettleFocus() {")[1][:1500]
    assert "#tab-bar" in body and "dialog[open]" in body and "#space-menu" in body


def test_ocr_workspace_and_recovery_dialog_return_focus():
    assert "overlay.ocrOpener = document.activeElement" in frontend_text("library-ocr-workspace.js")
    assert "focusBackTo(overlay.ocrOpener" in frontend_text("library-ocr-pages.js")
    assert 'focusBackTo(back, "#tab-bar [aria-selected=\'true\']")' in frontend_text("account-recovery.js")


def test_space_menu_and_lan_panel_take_focus_on_open():
    assert 'menu.querySelector("button, [role=menuitem], [tabindex]")' in frontend_text("spaces-find.js")
    assert '$("lan-popover")?.querySelector(' in frontend_text("lan-watch.js")
