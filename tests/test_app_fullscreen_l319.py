"""Source text: full screen is a window state that needs a real window (measured in the app, 12 checks: top bar button, F11 and
the palette action enter and leave; F11 on a document stays Focus mode; a full screen taken from the bar survives leaving the
editor's focus view and the Documents tab; the editor's own full screen is given back with its focus view). L-documents-319."""
from pathlib import Path
from tests._js_run import function, run
import re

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


#: The two files of full screen, run whole against a page of stand-ins: what is pressed and what the bar then shows.
_WINDOW = """
const posted = [], presses = {}, window = globalThis, attrs = {};
const icon = { className: "" };
const button = {
  classList: { toggle: () => {} }, setAttribute: (name, value) => (attrs[name] = value),
  querySelector: () => icon, addEventListener: (type, press) => (presses[type] = press),
};
const $ = (id) => (id === "fullscreen-btn" ? button : null);
const document = { fullscreenEnabled: false, fullscreenElement: null, hidden: true, documentElement: { dataset: {} }, addEventListener: () => {} };
const prefs = { get: () => "", set: () => {} };
const setFullscreenSurface = () => {}, reducedMotionWanted = () => true, toast = () => {};
let full = false;
const apiJson = async (path, options) => (posted.push([options.method, path]), { available: true, fullscreen: (full = !full) });
const ensureModule = async () => true;
"""


def _window(body):
    whole = "\n".join((ROOT / "frontend/js" / name).read_text(encoding="utf-8") for name in ("app-fullscreen.js", "fullscreen-soft.js"))
    start = "appFullscreen.set({ available: true, fullscreen: false });"
    return run("", _WINDOW + whole, start + body + ' await new Promise((done) => setTimeout(done, 20)); return { posted, attrs, icon: icon.className };')


def test_the_bar_button_and_the_palette_row_call_the_one_toggle() -> None:
    """Source text: the button's first state is markup and the palette row is one entry of a list; the presses run."""
    button = re.search(r'<button[^>]*id="fullscreen-btn"[^>]*>', HTML).group(0)
    assert 'aria-pressed="false"' in button
    row = next(line for line in FEATURES.split("\n") if "Toggle full screen" in line).strip().rstrip(",")
    palette = f"const row = (function () {{ return {row}; }})(); row.act();"
    for press in ("presses.click();", palette):
        got = _window(press)
        assert got["posted"] == [["POST", "/desktop/fullscreen"]] and got["attrs"]["aria-pressed"] == "true", press


def test_the_editors_focus_view_gives_back_only_what_it_took() -> None:
    toggle = PRESS[PRESS.index("async function appToggleFullscreen()"):]
    assert "docFocusOwnsFullscreen" not in toggle[: toggle.index("\n  }\n")], "a full screen taken from the bar is not the editor's to release"


def test_the_bar_icon_follows_the_editors_full_screen_in_the_desktop_window() -> None:
    """Owner 2026-12-20: bar full screen, the editor's focus view, its own leave-full-screen button, then Exit left the
    bar showing "leave full screen". The editor asks the desktop window through `appFullscreen.desktopToggle`, which
    updated the shared state but never redrew the bar; every answer now redraws it.

    Source text: the two full screen files are read whole to be run in node."""
    editor = "\n".join(function("documents-focus.js", name) for name in ("docDesktopFs", "docFocusToggleFullscreen"))
    stands = "const docFocusSyncFullscreen = () => {}, docSurface = () => null; let docFocusOwnsFullscreen = false;"
    press = stands + editor + " await docFocusToggleFullscreen();"
    entered = _window(press)
    assert entered["attrs"]["aria-pressed"] == "true" and "arrows-in" in entered["icon"]
    left = _window(press + " await docFocusToggleFullscreen();")
    assert left["attrs"]["aria-pressed"] == "false" and "arrows-out" in left["icon"]
