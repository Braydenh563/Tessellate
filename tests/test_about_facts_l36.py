"""Source text: the About lead and tile grid are markup and CSS (settings.html, a stylesheet); no layout engine runs in pytest.

About reads as one lead paragraph and a grid of fact tiles (L-ui-modernisation-36).

Reads source text because the layout is markup and CSS (a lead, a tile grid) that a unit test cannot render; the owner found About a wall of muted lines (version, build, address, motion and licence run
together, "Formerly MemoryMap AI." on a line of its own). Now one lead, a tile per fact, one Copy details action.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import with_pieces

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")
FACTS = ("Version", "Address", "Build", "Running since", "Data folder", "Companion motion", "Licence")


def _hero() -> str:
    start = HTML.index('class="settings-group about-hero"')
    return HTML[start : HTML.index('id="about-restart-row"', start)]


def test_one_lead_paragraph_holds_the_old_name():
    hero = _hero()
    assert hero.count('class="muted about-lead"') == 1
    #: The intent is the old name inside the one lead paragraph, not on a line of its own. The copy
    #: moved to its own sentence ("Formerly MemoryMap AI.", INBOX 904, L-ui-modernisation-294,
    #: tests/test_about_name_904.py), so the sentence is looked for inside that paragraph.
    lead = hero.split('class="muted about-lead"', 1)[1].split("</p>", 1)[0]
    assert "Formerly MemoryMap AI." in lead and "<p" not in lead
    assert hero.count("MemoryMap AI") == 1  # brand: keep


def test_every_fact_is_a_tile_and_the_licence_links_to_github():
    hero = _hero()
    #: Build's label carries its "?" (86314d5e), so a label is the words at the head of its `dt`.
    names = re.findall(r"<dt[^>]*>([^<]+)", hero)
    assert tuple(names) == FACTS
    assert 'id="about-github"' in hero.split("<dt>Licence</dt>")[1]


def test_grid_is_two_columns_wide_and_one_on_a_phone():
    assert re.search(r"\.about-facts \{[^}]*grid-template-columns: 1fr;", CSS)
    wide = re.search(r"@media \(min-width: 600px\) \{\s*\.about-facts \{\s*grid-template-columns: repeat\(2,", CSS)
    assert wide, "two columns from 600px"


def test_copy_details_lists_every_fact_with_its_name():
    js = with_pieces("settings-controls-about.js")
    copy = js[js.index('wire("about-copy-details")') :][:500]
    assert "aboutFactsNow.map" in copy and "`${name}: ${value}`" in copy and "voiceLine(\"done\"" in copy
    facts = js[js.index("function aboutFacts(health)") :][:1100]
    for name in FACTS[:-1]:
        assert f'["{name}"' in facts, name


def test_the_folders_path_has_its_room_before_it_is_read():
    """The path is a second read (`/storage`): the tile grew 22 to 45 px as it landed and pushed what was under it.
    Measured in the app at 1366 and 1920: 61 px before and after."""
    assert re.search(r"#about-data \{[^}]*min-height: 2lh;[^}]*white-space: pre-line;", CSS)
    js = with_pieces("settings-controls-about.js")
    assert '$("about-data").textContent = `${folder}\\n${' in js
