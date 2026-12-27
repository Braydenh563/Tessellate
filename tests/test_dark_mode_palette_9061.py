"""Source text: the order of the paint, the keys and the stylesheet is the behaviour; each was measured in the app.

One palette by day, another in dark mode (L-ui-modernisation-8501): kept, shared, reset, previewed and painted first."""

from __future__ import annotations

import re

from tests._app_js import app_js_text
from tests._repo_files import ROOT

JS = ROOT / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_dark_mode_s_palette_is_worn_from_the_first_paint():
    boot = _read("theme-boot.js")
    first = boot.index('_r.dataset.mode =')
    line = boot.index('(_r.dataset.mode === "dark" && pref("palette-dark", "")) || pref("palette", "default")')
    assert first < line, "the mode is known before the palette is chosen from it"


def test_the_mode_changing_changes_the_palette():
    body = _read("settings.js").split("function applyResolvedMode()", 1)[1].split("\n}", 1)[0]
    assert body.index("dataset.mode = resolvedTheme()") < body.index("applyPalette(activePalette(), false)")
    active = _read("settings.js").split("function activePalette()", 1)[1].split("\n}", 1)[0]
    assert 'resolvedTheme() === "dark" && appearancePref("palette-dark")' in active


def test_no_path_wears_the_light_palette_in_the_dark():
    """Every re-application goes through `activePalette`: one reading "palette" alone put the light one back."""
    assert 'applyPalette(appearancePref("palette")' not in app_js_text()
    for name in ("settings-late.js", "settings-appearance.js"):
        assert 'applyPalette(appearancePref("palette")' not in _read(name)


def test_choosing_a_look_is_worn_in_both_modes():
    apply = _read("ai-tools.js").split("function applyPalette(", 1)[1].split("\n}", 1)[0]
    assert re.search(r'if \(remember\) .*prefs\.remove\("palette-dark"\)', apply)
    assert 'prefs.remove("palette-dark")' in _read("settings-late.js").split("function applyThemePreset", 1)[1].split("\n}", 1)[0]
    wear = _read("settings-appearance.js").split("settingsLook.wear = ", 1)[1].split("\n  };", 1)[0]
    assert '"palette-dark": ""' in wear, "a look tried on in the dark showed the dark mode palette instead"


def test_it_travels_with_the_look():
    assert '"palette-dark"' in _read("ai-tools.js").split("const OVERRIDABLE_KEYS", 1)[1].split("];", 1)[0]
    looks = _read("settings-looks.js")
    assert '"palette-dark": oneOf(' in looks and 'for (const key of ["palette", "palette-dark"])' in looks
    assert '"palette-dark"' in _read("settings-appearance.js").split("colour: () => [", 1)[1].split("]", 1)[0]
    page = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert '<label for="palette-dark">Dark mode palette</label>' in page


def test_the_emblem_and_an_open_appearance_page_follow_the_mode():
    """The top bar's button left the emblem and the page's swatches in the other mode's accent (measured: Fjord's blue on
    Cocoa in the dark); one place now redraws them for every way the mode changes."""
    body = _read("settings.js").split("function applyResolvedMode()", 1)[1].split("\n}", 1)[0]
    assert "renderBrandLogo(), LOOK.drawn?.()" in body
