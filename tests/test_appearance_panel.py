"""The Appearance quick panel (INBOX 1435, the owner, 2026-10-29).

Settings, Appearance was "very large, and hard to navigate", and each change
meant closing Settings to see it. The panel is the page's own controls, moved
(not copied) into a non-modal panel on `panelMovable`, with a section strip,
Peek and a per-control reset. The browser half is driven by
a Playwright sweep (numbers in the commit; the scratchpad is at its file cap, so it is not
committed); here are the contracts a source check can hold.
"""

from __future__ import annotations

from tests._help_text import help_chat_text, help_more_text
from tests._js_scope import unwrapped

import importlib.util
import re
import shutil
from pathlib import Path

import pytest
from tests._app_js import index_html_text, with_pieces
from tests._layers import Z_VALUE, resolve_z, z_in

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"
PANEL = unwrapped((JS / "appearance-panel.js").read_text(encoding="utf-8"))
INDEX = index_html_text()
LAZY = (JS / "lazy-entries.js").read_text(encoding="utf-8")

node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")


def _own_css() -> str:
    text = (CSS / "appearance-panel-own-lazy.css").read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def _section_html() -> str:
    start = INDEX.index('<section class="settings-section hidden" id="settings-appearance">')
    return INDEX[start : INDEX.index("</section>", start)]


def test_the_copied_settings_rules_are_current():
    """One source: the panel's row styles are the Settings rules, renamed."""
    spec = importlib.util.spec_from_file_location("appearance_panel_css", ROOT / "scripts" / "appearance_panel_css.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (CSS / "appearance-panel-lazy.css").read_text(encoding="utf-8") == module.build(), (
        "run: PYTHONPATH=src .venv/bin/python scripts/appearance_panel_css.py"
    )


def test_the_panel_is_a_lazy_module_with_a_stand_in():
    assert 'appearancePanel: ["/css/appearance-panel-lazy.css", "/css/appearance-panel-own-lazy.css", "/js/appearance-panel.js"]' in LAZY
    assert 'appearancePanel: ["openAppearancePanel"]' in LAZY
    for name in ("appearance-panel-lazy.css", "appearance-panel-own-lazy.css"):
        assert (CSS / name).is_file()
    assert "appearance-panel.js" not in INDEX


def test_every_look_row_lives_in_the_page_the_panel_moves():
    """Moved, not copied: each LOOK_ROWS control is inside the one section the
    panel takes its children from, so none is left behind in Settings."""
    rows = (JS / "settings-rows.js").read_text(encoding="utf-8")
    block = rows[rows.index("const LOOK_ROWS") : rows.index("];", rows.index("const LOOK_ROWS"))]
    section = _section_html()
    ids = re.findall(r'id:\s*"([^"]+)"', block)
    assert len(ids) >= 29
    assert [i for i in ids if f'id="{i}"' not in section] == []


def test_the_controls_are_moved_and_put_back_never_cloned():
    assert "cloneNode" not in PANEL and "innerHTML" not in PANEL
    host = PANEL[PANEL.index("function appearanceHost") : PANEL.index("function appearanceUnhost")]
    assert "APPEARANCE_PANEL.body.appendChild(node)" in host
    unhost = PANEL[PANEL.index("function appearanceUnhost") : PANEL.index("async function openAppearancePanel")]
    assert "pane.append(APPEARANCE_PANEL.strip, ...APPEARANCE_PANEL.body.children)" in unhost and "appearanceNoteGone()" in unhost
    #: The owner, 2026-12-23: Settings said "open in its own panel" over its own controls. The page goes home before
    #: anything that can fail, every note goes with it, and a link into the page asks whether the panel is open.
    close = PANEL[PANEL.index("function closeAppearancePanel") :]
    assert close.index("appearanceUnhost()") < close.index("releaseThemeHold()") < close.index("appearanceSetPeek(false)")
    gone = PANEL[PANEL.index("function appearanceNoteGone") :]
    assert 'querySelectorAll(".appearance-popped")) note.remove()' in gone and 'classList.remove("appearance-popped-out")' in gone
    assert 'popped = document.body.classList.contains("appearance-open")' in (JS / "settings.js").read_text(encoding="utf-8")
    assert "document.querySelector(\".appearance-popped\")?.remove()" in (JS / "settings.js").read_text(encoding="utf-8")
    # The title bar stays in Settings: its Pop out button and reset live there.
    assert '".settings-pane-title, .dock"' in host


def test_the_strip_is_the_pages_own_and_each_target_exists():
    """One row of tabs for both places (the owner, 2026-12-23: the panel's own had no Effects tab, no arrows)."""
    section = _section_html()
    nav = section[section.index('id="appearance-tabs"') : section.index("</nav>")]
    keys = re.findall(r"""data-target='\[data-fold-key="([^"]+)"\]'""", nav)
    assert len(keys) == nav.count("<button") >= 9 and "appearance-effects" in keys and "appearance-glass" in keys
    assert [k for k in keys if f'data-fold-key="{k}"' not in section.replace(nav, "")] == []
    folds = re.findall(r'<details[^>]*data-fold-key="(appearance-[a-z]+)"', section)
    assert [k for k in folds if k not in keys] == [], "a section with no tab"
    host = PANEL[PANEL.index("function appearanceHost") : PANEL.index("function appearanceNoteGone")]
    assert "ensureSettingsFoldAll.tabs(pane)" in host and "APPEARANCE_PANEL.body.before(APPEARANCE_PANEL.strip)" in host
    assert "prefs.set(APPEARANCE_KEY" in PANEL and "prefs.get(APPEARANCE_KEY" in PANEL


def test_it_opens_from_the_palette_the_top_bar_and_the_settings_page():
    panes = (JS / "settings-panes.js").read_text(encoding="utf-8") + (JS / "app-features.js").read_text(encoding="utf-8")
    assert re.search(r'label: "ph:palette Appearance panel".*act: \(\) => openAppearancePanel\(\)', panes)
    settings = (JS / "settings.js").read_text(encoding="utf-8")
    assert '$("theme-btn").addEventListener("contextmenu"' in settings and "openAppearancePanel()" in settings
    controls = with_pieces("settings-controls.js")
    assert "function ensureAppearancePopOut" in controls and "Pop out" in controls
    assert re.search(r'if \(box\.id === "settings-appearance"\) \{\s+ensureAppearancePopOut\(box\);', controls)


def test_it_is_non_modal_and_on_panel_movable():
    assert 'setAttribute("role", "dialog")' in PANEL and '"row space-between dialog-head"' in PANEL
    assert "aria-modal" not in PANEL
    assert 'ensureModule("panelMovable")' in PANEL
    css = _own_css()
    assert "position: fixed" in css
    #: Level with the top bar and over every bar the page pins below it (the
    #: notes dock at 19 drew over it at 2, INBOX 1453), under the menus (50
    #: and up), dialogs (1010) and toasts; later in the page, it wins a tie.
    boot = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    layer = resolve_z(None, re.search(r"\.chat-model-panel,\n\.appearance-panel \{\n  z-index: " + Z_VALUE + ";", boot).group(1))
    sticky = [resolve_z(None, z) for sheet in (ROOT / "frontend" / "css").glob("*.css")
              for z in re.findall(r"position: sticky;[^}]*?z-index: " + Z_VALUE + ";", sheet.read_text(encoding="utf-8"))]
    # "The menus (50 and up)" is the lock overlay's old 50, the lowest of them.
    forms = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    menus = z_in(forms[forms.index("\n.lock-overlay {") :])
    assert max(sticky) <= layer < menus, (max(sticky), layer, menus)
    assert "scrim" not in css and "inset: 0" not in css
    # The foot of the file is the phone's sheet.
    assert "@media (max-width: 599.98px)" in css


def test_peek_fades_the_ground_with_a_token_mix_never_element_opacity():
    css = _own_css()
    peek = css[css.index(".appearance-panel.peeking {") : css.index("}", css.index(".appearance-panel.peeking {"))]
    assert "color-mix(in srgb, var(--card)" in peek and "opacity" not in css
    assert 'setAttribute("aria-pressed"' in PANEL and 'peek.title = ' in PANEL
    # It ends with the panel, as Settings' does.
    close = PANEL[PANEL.index("function closeAppearancePanel") :]
    assert "appearanceSetPeek(false)" in close and "releaseThemeHold()" in close


def test_a_changed_control_gets_the_pages_own_reset():
    paint = PANEL[PANEL.index("function appearancePaintRows") : PANEL.index("function appearanceSchedulePaint")]
    assert "settingRowsIn(body)" in paint and "paintSettingRow(row, body)" in paint
    assert 'lazyScript("/js/settings-rows.js")' in PANEL


def test_help_moves_with_the_panel():
    chat = help_chat_text()
    assert "Appearance panel" in chat
    more = help_more_text()
    assert "Pop out" in chat + more
    assert 'data-help-for' in PANEL or "dataset.helpFor" in PANEL
    assert 'helpCard("appearance-panel-help"' in PANEL
