"""Source text: the panel is wired at load across lazy files, so what runs alone is run in node and the rest read.

Appearance in thirty seconds (brief magic-1226, points 13, 2 and 3).

Owner: "it must be seamless and instinctual to use. I should be able to figure
it out in 30 seconds". The first view is the look in use drawn as the app, the
mode, six looks and "All looks"; every card is a drawing made from the look's
own tokens; the grids have mood chips, arrow keys and a preview on a rest.
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR
from tests._app_js import with_pieces
from tests._js_run import function, run

ROOT = CSS_DIR.parents[1]
SETTINGS = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
APPEARANCE = (ROOT / "frontend" / "js" / "settings-appearance.js").read_text(encoding="utf-8")
LOOKS = (ROOT / "frontend" / "js" / "settings-looks.js").read_text(encoding="utf-8")
LAZY_CSS = (CSS_DIR / "settings-controls-lazy.css").read_text(encoding="utf-8")


def body(name: str) -> str:
    return function("settings-appearance.js", name)


def test_the_first_view_is_the_look_in_use_the_mode_and_six_looks():
    look = SETTINGS.index("data-look-now")
    themes = SETTINGS.index('settings-fold" data-fold-key="appearance-themes"')
    first = SETTINGS[look:themes]
    for part in ("data-look-stage", 'id="theme-seg"', "data-look-suggest", "data-look-all", "Undo puts yours back"):
        assert part in first, part
    assert SETTINGS.count('id="theme-seg"') == 1
    # The full grid sits one press down.
    assert not re.search(r'data-fold-key="appearance-themes"[^>]*\sopen\b', SETTINGS)


def test_six_suggestions_are_looks_the_app_has():
    names = re.search(r"const SUGGESTED_LOOKS = \[([^\]]+)\]", APPEARANCE).group(1)
    six = re.findall(r'"(\w+)"', names)
    assert len(six) == len(set(six)) == 6
    presets = with_pieces("settings.js").split("const THEME_PRESETS", 1)[1]
    for name in six:
        assert re.search(rf"^\s*{name}: \{{", presets, re.M), name
        assert name not in ("gold", "navy")


def test_themes_and_palettes_each_say_what_they_change():
    assert "A theme changes colours, font, corners and glass together." in SETTINGS
    assert "Colours only: your font, corners and glass stay." in SETTINGS


def test_every_card_is_drawn_from_the_looks_own_tokens():
    for where, text in (("themes", body("renderThemePresets")), ("palettes", body("renderPaletteGrid")), ("saved", LOOKS)):
        assert "miniPage(" in text, where
    for gone in ("theme-dot", "themeSwatch", "saved-look-dot"):
        assert gone not in with_pieces("settings.js") + with_pieces("settings-controls.js") and gone not in LAZY_CSS, gone
    # One source: the drawing reads tokens, and no colour is typed beside it.
    drawing = LAZY_CSS[LAZY_CSS.index("\n.look-mini {") : LAZY_CSS.index("\n.look-now {")]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsl\(", drawing)
    assert not re.search(r"#[0-9a-fA-F]{6}", body("buildLookSheet"))


def test_a_rule_for_a_look_is_read_from_the_sheets_never_retyped():
    made = run(
        body("harvest"),
        """
        const rule = (selectorText, props) => ({ selectorText, style: { getPropertyValue: (p) => props[p] || "" } });
        const MINI_TOKENS = ["--page", "--accent"];
        const sheet = { cssRules: [
          rule(':root[data-palette="ember"]', { "--page": "p", "--accent": "a" }),
          rule(':root[data-palette="ember"][data-mode="dark"]', { "--page": "q" }),
          { media: {}, cssRules: [rule(':root[data-palette="ember"]', { "--page": "print" })] },
        ] };
        """,
        "return harvest([sheet]).found;",
    )
    assert "print" not in str(made)
    assert made["ember|"] == {"--page": "p", "--accent": "a"} and made["ember|dark"] == {"--page": "q"}


def test_the_mood_chips_are_worked_out_not_typed():
    moods = APPEARANCE[APPEARANCE.index("  const LOOK_MOODS") : APPEARANCE.index("  //: The hue and strength")]
    said = run(
        moods,
        "",
        """
        const pick = (m) => Object.keys(LOOK_MOODS).filter((k) => LOOK_MOODS[k][1](m));
        return [pick({ hue: 40, chroma: 0.2, contrast: 8 }), pick({ hue: 250, chroma: 0.05, contrast: 16 })];
        """,
    )
    assert said == [["all", "warm", "vivid"], ["all", "calm", "cool", "contrast"]]
    for name in ("All", "Calm", "Warm", "Cool", "Vivid", "High contrast"):
        assert f'["{name}",' in moods


def test_a_rest_previews_and_nothing_is_stored():
    pause = APPEARANCE[APPEARANCE.index("const LOOK_GRIDS") : APPEARANCE.index("function renderAppearance")]
    assert int(re.search(r"PAUSE_PREVIEW_MS = (\d+)", pause).group(1)) >= 600
    assert "prefs.set" not in pause and "prefs.remove" not in pause
    # A move, so a card scrolled under a still pointer previews nothing.
    assert '"pointermove"' in pause and '"pointerover"' not in pause
    for key in ("ArrowRight", "ArrowDown", "Home", "End", "Escape"):
        assert key in pause, key
    # The held preview ends on every way out.
    maintenance = (ROOT / "frontend" / "js" / "settings-controls-maintenance.js").read_text(encoding="utf-8")
    panel = (ROOT / "frontend" / "js" / "appearance-panel.js").read_text(encoding="utf-8")
    assert maintenance.count("endPause") >= 3 and "endPause" in panel


def test_one_press_changes_a_look_and_offers_undo():
    for name in ("chooseTheme", "buildPaletteGrid"):
        assert "changeWithUndo(" in body(name), name
    maintenance = (ROOT / "frontend" / "js" / "settings-controls-maintenance.js").read_text(encoding="utf-8")
    assert "changeWithUndo(" in maintenance.split('wire("theme-surprise")', 1)[1]


def test_undo_puts_back_only_what_the_press_changed():
    said = run(
        function("settings-looks.js", "changeLookWithUndo"),
        """
        const store = { palette: "a", font: "x" };
        let restored, offered;
        const settingsLook = {};
        const lookSnapshot = () => ({ ...store });
        const restoreLook = (snap) => { restored = snap; Object.assign(store, snap); };
        const pushUndo = () => ({});
        const settleUndoFromToast = () => {};
        const toastAction = (message, label, press) => { offered = press; };
        const toast = () => {};
        const voiceLine = (kind, line) => line;
        """,
        'changeLookWithUndo("Palette", "m", () => { store.palette = "b"; }); store.font = "later"; offered(); return [restored, store];',
    )
    assert said == [{"palette": "a"}, {"palette": "a", "font": "later"}]


def test_each_fold_says_what_it_is_set_to_and_stays_out_of_its_tab_name():
    assert '"fold-now muted"' in body("renderFoldValues")
    panes = (ROOT / "frontend" / "js" / "settings-controls-panes.js").read_text(encoding="utf-8")
    assert ".fold-now" in panes
