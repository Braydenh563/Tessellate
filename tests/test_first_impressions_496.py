"""L-ui-modernisation-496: Settings opens on General, and the palette's empty list ranks places first and leaves
out the tab you are on."""

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_settings_opens_on_general_without_a_section():
    assert 'async function openSettingsModal(section = "general", scrollToId = null)' in (JS / "settings.js").read_text(encoding="utf-8")


def test_the_empty_palette_ranks_places_first_and_drops_the_current_tab():
    src = (JS / "app-palette.js").read_text(encoding="utf-8")
    assert 'prefs.get("activeTab", "")' in src and "c.tab === here" in src
    assert "place(b) - place(a) || used(b) - used(a)" in src
