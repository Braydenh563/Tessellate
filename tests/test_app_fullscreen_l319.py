"""Source text: full screen is a window state that needs a real window (measured in the app, 12 checks: top bar button, F11 and
the palette action enter and leave; F11 on a document stays Focus mode; a full screen taken from the bar survives leaving the
editor's focus view and the Documents tab; the editor's own full screen is given back with its focus view). L-documents-319."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIRING = (ROOT / "frontend/js/app-fullscreen.js").read_text(encoding="utf-8")
#: What a press runs, fetched at the first one (2026-12-24, the start-up scripts' size).
PRESS = (ROOT / "frontend/js/fullscreen-soft.js").read_text(encoding="utf-8")
FOCUS = (ROOT / "frontend/js/documents-focus.js").read_text(encoding="utf-8")
FEATURES = (ROOT / "frontend/js/app-features.js").read_text(encoding="utf-8")
HTML = (ROOT / "frontend/index.html").read_text(encoding="utf-8")


def test_one_state_serves_the_bar_and_the_editor_button() -> None:
    assert "function appFsState()" in WIRING
    body = FOCUS[FOCUS.index("function docDesktopFs()"):]
    assert body[: body.index("}")].strip().endswith("return appFullscreen.state();"), "the editor reads the app's state, not its own copy"


def test_f11_is_the_editors_while_a_document_is_on_screen() -> None:
    keys = WIRING[WIRING.index('event.key !== "F11"'):]
    keys = keys[: keys.index("toggle();")]
    assert '$("tab-documents")?.classList.contains("hidden")' in keys, "outside the Documents tab only"
    assert "event.defaultPrevented" in keys


def test_the_bar_button_and_the_palette_row_call_the_one_toggle() -> None:
    assert 'id="fullscreen-btn"' in HTML and 'aria-pressed="false"' in HTML
    assert '$("fullscreen-btn")?.addEventListener("click", () => toggle())' in WIRING
    assert "toggle: appToggleFullscreen" in PRESS
    assert "act: () => appFullscreen.toggle()" in FEATURES


def test_the_editors_focus_view_gives_back_only_what_it_took() -> None:
    toggle = PRESS[PRESS.index("async function appToggleFullscreen()"):]
    assert "docFocusOwnsFullscreen" not in toggle[: toggle.index("\n  }\n")], "a full screen taken from the bar is not the editor's to release"


def test_the_bar_icon_follows_the_editors_full_screen_in_the_desktop_window() -> None:
    """Owner 2026-12-20: bar full screen, the editor's focus view, its own leave-full-screen button, then Exit left the
    bar showing "leave full screen". The editor asks the desktop window through `appDesktopFsToggle`, which updated the
    shared state but never redrew the bar; every answer now redraws it, and the boot answer goes through `appFsSet`."""
    toggle = PRESS[PRESS.index("async function appDesktopFsToggle()"):]
    toggle = toggle[: toggle.index("catch")]
    assert toggle.index("Object.assign(appFullscreen.state()") < toggle.index("appFullscreen.sync();")
    assert "docDesktopFs().full =" not in FOCUS, "a state written past appFsSet leaves the bar's icon stale"
