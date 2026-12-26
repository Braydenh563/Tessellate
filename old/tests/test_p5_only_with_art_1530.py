"""INBOX 1530 (d), audit 1031 ranked row 21: the app itself never loads p5.
It loaded only while background art was on, for the dashboard's constellation;
the constellation now runs on dash-art-still.js's small canvas driver in every
case (2026-12-22: a megabyte stood between the card and its first star, and
the card waited on it), so the vendored p5 is left to the code runner's
sandbox, where a script asks for it."""

import re

from tests._app_js import INDEX_HTML, JS_DIR, frontend_text

BOOT = re.findall(r'<script src="/js/([A-Za-z0-9_.-]+\.js)', INDEX_HTML.read_text(encoding="utf-8"))


def test_no_boot_script_names_p5():
    assert "dash-art.js" not in BOOT
    for name in BOOT:
        text = (JS_DIR / name).read_text(encoding="utf-8")
        assert "/vendor/p5.min.js" not in text, name
        assert "function ensureP5" not in text, name


def test_the_constellation_is_a_lazy_bundle_behind_a_stand_in():
    entries = frontend_text("lazy-entries.js")
    bundle = re.search(r"dashArt: \[(.*?)\]", entries, re.S).group(1)
    files = re.findall(r'"(.*?)"', bundle)
    #: dash-art.js reads the others as it runs, so it comes last, and the driver first (L624).
    assert files == ["/css/dash-art-lazy.css", "/js/dash-art-still.js", "/js/dash-art-sky.js", "/js/dash-art-touch.js", "/js/dash-art.js"]
    assert 'dashArt: ["renderArtWidget"],' in entries
    art = frontend_text("dash-art.js")
    assert "Object.assign(window, { renderArtWidget, dashArtRefresh: refreshArtForTheme });" in art


def test_the_constellation_never_fetches_p5():
    art = frontend_text("dash-art.js")
    assert "p5.min.js" not in art and "new p5(" not in art and "ensureP5" not in art
    assert "artInstance = artStill(sketch, holder);" in art
    asks = [p.name for p in JS_DIR.glob("*.js") if "/vendor/p5.min.js" in p.read_text(encoding="utf-8")]
    assert all(name.startswith("run") for name in asks), asks


def test_the_still_sky_is_a_plain_canvas_and_no_chance_is_left_in_it():
    """It had p5's own generator, so that the still and the moving sky were one arrangement. Each category and
    star throws dice of its own seed now (`artDice`), so it is one arrangement whatever draws it."""
    art = frontend_text("dash-art.js")
    #: artStill moved to dash-art-still.js (L624 size cap); frontend_text joins it on.
    still = art[art.index("window.dashArtStill = function artStill(sketch, holder) {") :]
    still = still[: still.index("\n};\n")]  # unwrapped, as above
    assert "random" not in still
    assert "Math.random" not in frontend_text("dash-art-sky.js") + art
    assert "Math.ceil(window.devicePixelRatio) || 1" in still
    assert "new p5(" not in still


def test_the_constellation_moves_by_its_own_switches_not_the_background_arts():
    """It moved only with background art on, as that was what loaded p5. It is a picture of the notes
    rather than a background, so the switches that stop it are the ones that ask for less motion or power."""
    art = frontend_text("dash-art.js")
    assert "bgArtOn" not in art
    still = art[art.index("function artHoldsStill() {") :][:400]
    for switch in ("reducedMotionWanted()", 'uiMotion === "off"', "perfModeOn()", "batteryModeOn()", 'Power.allows("art")'):
        assert switch in still, switch


def test_switching_the_art_on_starts_it_once():
    """Audit 1029 X15: `applyAppearance` reaches `applyPalette`, which restarts
    the art when it is wanted, so `toggleBgArt` starting it again built it
    twice per switch (a 125 ms click at 1x, 466 ms at 4x CPU). Only Off needs
    its own call."""
    settings = frontend_text("settings.js")
    body = settings[settings.index("function toggleBgArt(on) {") :]
    body = body[: body.index("\n}\n")]
    assert "startBgArt" not in body.replace("`startBgArt`", "")
    assert "if (!on) stopBgArt();" in body
    palette = frontend_text("ai-tools.js")
    palette = palette[palette.index("function applyPalette(") :]
    assert "if (bgArtOn()) startBgArt();" in palette[: palette.index("\n}\n")]
    applied = settings[settings.index("function applyAppearance() {") :]
    assert "applyPalette(activePalette(), false);" in applied[: applied.index("\n}\n")]
