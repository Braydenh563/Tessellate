"""Glass controls (INBOX 1409, the owner, 2026-10-27: "those glass styles were
pretty cool, can they be applied as a glass aesthetic globally in the
appearances? also they should only be glass if the glass aesthetic is
enabled").

A switch in Settings, Appearance, off by default, dresses the app's icon
buttons in the image chip's glass (80% panel, a
hairline, ink; no blur of its own since the glass was redone). The rules live in a lazy sheet, fetched only when the switch
is on (the boot CSS is held by tests/test_boot_budget.py), and every one of
them needs the glass look on: with glass off, or Performance mode, nothing
changes.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text
from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "glass-controls-lazy.css").read_text(encoding="utf-8")
INDEX = index_html_text()
GUARD = ':root:not([data-glass="off"])[data-glass-controls="on"]:not([data-contrast="on"])'


def _css():
    return re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)


def _top_level():
    """(selector, body) of each rule at the top level, the media queries opened."""
    out, depth, start, head = [], 0, 0, ""
    css = re.sub(r"@media[^{]*\{(.*?\n)\}", r"\1", _css(), flags=re.S)
    for i, ch in enumerate(css):
        if ch == "{":
            if not depth:
                head, start = css[start:i].strip(), i + 1
            depth += 1
        elif ch == "}":
            depth -= 1
            if not depth:
                out.append((head, css[start:i]))
                start = i + 1
    return out


def test_every_rule_is_glass_only_while_the_glass_look_and_the_switch_are_on():
    """Every top-level block is the guard itself; everything else is nested in one (CSS nesting)."""
    top = _top_level()
    assert top
    assert [s for s, _b in top if s != GUARD] == []
    #: A control never blurs (DESIGN.md, Glass): it sits on glass that already has. tests/test_glass_layers_9051.py
    #: holds that for every sheet; here, the chip is still the card's own tint.
    assert "backdrop-filter" not in _css()
    assert "color-mix(in srgb, var(--card) 80%, transparent)" in _css()


def test_a_chip_leaves_menu_openers_and_chosen_buttons_alone():
    #: Kebab openers are dressed once, in 07-whiteboard-misc.css (test_ui_recipes).
    assert ".kebab-opener" not in _css()
    assert '[aria-haspopup="menu"]' in _css()
    #: A chosen button keeps a fill of its own, the accent through the glass, not the rest state's.
    for state in (".active", '[aria-pressed="true"]', '[aria-expanded="true"]'):
        assert state in _css()


def test_every_state_is_drawn_and_the_light_follows_only_a_mouse():
    css = _css()
    for state in (":is(:hover:enabled, :focus-visible)", ":active:not(:disabled)", ":disabled", "[data-glass-lit]:is(:hover:enabled"):
        assert state in css, state
    assert "@media (hover: hover) and (pointer: fine)" in css
    script = (ROOT / "frontend" / "js" / "glass-controls.js").read_text(encoding="utf-8")
    for guard in ('event.pointerType === "touch"', "reducedMotionWanted()", "uiMotion === \"off\"", "passive: true", "requestAnimationFrame"):
        assert guard in script, guard


def test_the_sheet_is_lazy_not_a_boot_link():
    assert "glass-controls-lazy.css" not in INDEX
    entries = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    assert 'glassControls: ["/css/glass-controls-lazy.css", "/js/glass-controls.js"]' in entries


def test_the_switch_has_a_row_a_default_a_reset_and_a_help_line():
    row = INDEX[INDEX.index('id="glass-controls-row"') :]
    row = row[: row.index("</label>")]
    assert 'id="glass-controls-toggle"' in row and "Glass controls" in row
    settings = frontend_text("settings.js")
    assert '"glass-controls": "off",' in settings
    assert "root.dataset.glassControls = appearancePref(\"glass-controls\");" in settings
    assert 'ensureModule("glassControls")' in settings
    assert 'wire("glass-controls-toggle").addEventListener("change"' in settings
    reset = settings[settings.index("const RESET_KEYS = {") :]
    assert '"glass-controls"' in reset[: reset.index("prefs.remove(key)")]
    rows = (ROOT / "frontend" / "js" / "settings-rows.js").read_text(encoding="utf-8")
    assert '{ key: "glass-controls", id: "glass-controls-toggle", on: "on", off: "off" },' in rows
    #: Without glass there is nothing to dress: the row dims, as the sheen's does,
    #: but stays usable and turns the glass on (the owner, 2026-11-01, wanted to
    #: use it with the blur off; only Performance mode still holds it down).
    assert '"glass-controls-row"' in settings[settings.index("function renderGlassRows(") :]
    assert "if (e.target.checked) glassWake();" in settings


def test_the_guide_knows_the_switch():
    from tessellate.ai import help_chat

    body = " ".join(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "themes" or t.get("badge", {}).get("section") == "appearance")
    assert "Glass controls" in body


def test_the_chosen_lens_is_the_accent_its_words_were_made_for():
    """A 22% tint under `--on-accent` words drew the chosen tab near white on white (owner's shots, 9051). Painted:
    every state of every control 4.5:1 or more, thick and frosted, light and dark (sweep paint-9051, 0 fails)."""
    css = _css()
    lens = css[css.index("--glide-fill:") : css.index("--glide-ring:")]
    assert "var(--accent-surface) 94%" in lens
    assert "#settings-nav" not in css, "its words are dark: it keeps its soft ground"
    assert "&:not([data-flat]) #tab-bar" in css


def test_a_search_box_is_one_piece_of_glass_not_a_box_in_a_box() -> None:
    """`.search-field` draws the box; glass on its input drew a second, smaller one inside it."""
    css = (Path(__file__).resolve().parent.parent / "frontend/css/glass-controls-lazy.css").read_text(encoding="utf-8")
    assert ".search-field-input" not in css and ".search-field)" in css
