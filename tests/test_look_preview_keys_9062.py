"""Source text: the order of the paint, the keys and the stylesheet is the behaviour; each was measured in the app.

A look tried on is kept or taken off by keyboard and on a phone (blind test, 2026-12-26; L-ui-modernisation-8501)."""

from __future__ import annotations

from tests._repo_files import ROOT

JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_preview_s_buttons_are_reached_from_the_keyboard():
    """Its notice is outside the Settings window, which keeps Tab to itself: Apply and Cancel were never reached, and
    Escape closed the window with the preview."""
    js = _read("settings-controls-maintenance.js")
    assert 'if (!event.detail) settingsControlState.themeNotice.querySelector(".toast-action").focus()' in js
    keys = js.split("settingsLook.endHold = releaseThemeHold;", 1)[1].split("}, true);", 1)[0]
    assert "if (!settingsControlState.themeHold) return;" in keys, "Escape and Tab are taken only while a look is on"
    assert "event.stopPropagation()" in keys and "previousElementSibling : at?.nextElementSibling" in keys
    assert "if (note?.contains(document.activeElement)) eyeOf(card)?.focus();" in js


def test_a_notice_goes_above_a_panel_as_wide_as_the_page():
    """On a phone the notice lay on the Appearance sheet and was ghosted there: its buttons could not be pressed."""
    js = _read("toast-place.js")
    assert "const at = on.length ? top(card, on, band)" in js
    phone = (CSS / "appearance-panel-own-lazy.css").read_text(encoding="utf-8").split("@media (max-width: 599.98px)", 1)[1]
    assert "bottom: calc(var(--status-bar-h) + var(--bottom-tabs-h)" in phone.split("}", 1)[0], "the tabs covered its foot"


def test_a_saved_look_is_applied_by_its_name_too_and_named_while_worn():
    js = _read("settings-looks.js")
    card = js.split("function savedThemeCard(theme)", 1)[1].split("\n  }\n", 1)[0]
    assert 'name.addEventListener("click", () => preview.click())' in card
    assert 'changeWithUndo("Saved look"' in card, "a saved look replaced yours with no way back"
    assert "settingsLook.savedInUse() === theme.name" in card
    now = _read("settings-appearance.js").split("function renderLookNow()", 1)[1].split("\n  }\n", 1)[0]
    assert "saved || THEME_PRESETS[active]?.label" in now


def test_a_stored_value_the_look_says_already_is_no_change_of_yours():
    js = _read("settings-appearance.js").split("function manualOverrides()", 1)[1].split("\n  }\n", 1)[0]
    assert "themeValue(key)" in js
