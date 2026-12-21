"""Source text: the deep link, the panel and the Settings pointer are wired in `appearance-panel.js` and `settings-controls*.js`, which need a browser and the Settings surface to run; the text pins the wiring a sweep verified.

L-ui-modernisation-19: a setting the popped-out Appearance panel holds is found, linked and shown there.
"""
from pathlib import Path

JS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "js"


def read(name: str) -> str:
    return (JS_DIR / name).read_text()


def test_deep_link_lands_in_the_panel_and_closes_settings():
    panel = read("appearance-panel.js")
    body = panel.split("function appearanceReveal(el) {", 1)[1].split("\n  }\n", 1)[0]
    assert 'el?.closest("#appearance-panel")' in body and "APPEARANCE_PANEL.open" in body
    assert "closeSettingsModal()" in body and "flashRevealed(target)" in body
    assert "openAppearancePanel.reveal = appearanceReveal" in panel
    assert "window.openAppearancePanel?.reveal?.($(scrollToId))" in read("settings.js")


def test_search_and_palette_use_the_panel_for_its_rows():
    assert "window.openAppearancePanel?.reveal?.(row.el)" in read("settings-find.js")
    assert '!row.el?.closest("#appearance-panel")) await openSettingsModal(row.section)' in read("app-palette.js")


def test_the_index_reads_the_panel_body_as_appearance():
    find = read("settings-find.js")
    assert "#appearance-panel .appearance-panel-body" in find and "pane.dataset.rowsAs" in find
    panel = read("appearance-panel.js")
    assert 'dataset.rowsAs = "appearance"' in panel
    assert panel.count("window.settingRowsDrop?.(APPEARANCE_PANEL.body)") == 2  # on host and on unhost
    assert "settingRowsDrop:" in find


def test_the_theme_button_names_its_door():
    #: The title was shortened to "for more" by the title-length lint (762be5d0); the right-click door itself is unchanged.
    assert "Right-click for more" in read("settings.js")


def test_the_scroll_container_of_a_setting_row_is_declared():
    #: `panel` was read in the row's rAF with no declaration: a ReferenceError after every
    #: palette or Settings-search landing on a setting (found by reach.js's palette probe).
    find = read("settings-find.js")
    assert 'const panel = el.closest(".appearance-panel-body");' in find
    assert find.index('const panel = el.closest(".appearance-panel-body");') < find.index("if (panel) panel.scrollTop")
