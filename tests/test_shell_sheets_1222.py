"""Source text: the sheets are drawn by the browser, which this suite does not run; the shape that was driven there is held here.

The shell's sheets, design pass 2026-12-22: Tools and features by part, the
shortcuts in sets with their keys at the trailing edge."""
from __future__ import annotations

import re
from pathlib import Path

from tests._js_scope import unwrapped

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
JS = FRONTEND / "js"
CSS = FRONTEND / "css"


def test_every_named_shortcut_is_in_exactly_one_set() -> None:
    wiring = (JS / "settings-wiring.js").read_text(encoding="utf-8")
    table = wiring.split("const DEFAULT_SHORTCUTS = {", 1)[1].split("\n};", 1)[0]
    ids = re.findall(r"^  (\w+): \{ keys:", table, flags=re.M)
    sheet = (JS / "shortcut-sheet.js").read_text(encoding="utf-8")
    sets = sheet.split("const SHORTCUT_SETS = [", 1)[1].split("\n  ];", 1)[0]
    placed = [name for row in re.findall(r'", \[([^\]]*)\]', sets) for name in re.findall(r'"(\w+)"', row)]
    assert len(ids) > 25
    assert sorted(placed) == sorted(ids), sorted(set(ids) ^ set(placed))


def test_a_shortcuts_words_come_before_its_keys() -> None:
    body = (JS / "shortcut-sheet.js").read_text(encoding="utf-8").split("function buildShortcutList", 1)[1]
    assert body.index("li.append(label)") < body.index("li.append(change)")
    rule = re.search(r"\.shortcut-list li>span\.shortcut-keys \{([^}]*)\}", (CSS / "05-sidebars-themes.css").read_text(encoding="utf-8"))
    assert rule and "order: 1" in rule[1]


def test_tools_and_features_shows_one_part_at_a_time() -> None:
    js = unwrapped((JS / "features-sheet.js").read_text(encoding="utf-8"))
    nav = js.split("function featuresNav(", 1)[1].split("\n}\n", 1)[0]
    assert '"aria-pressed"' in nav and "features-nav-count" in nav
    body = js.split('function renderFeatures(query, only = "")', 1)[1].split("\n}\n", 1)[0]
    assert "if (only && only !== group.group) continue;" in body
    assert "featuresNav(parts, only)" in body
    #: The boot page holds only the box; both columns are made as the sheet first draws.
    columns = js.split("function featuresColumns(", 1)[1].split("\n}\n", 1)[0]
    assert 'nav.className = "modal-nav ' in columns and '"aria-label"' in columns


def test_a_catalogue_row_is_as_tall_as_its_words() -> None:
    """A set `min-height` is an auto grid row's whole minimum: at 390 two-line
    rows stood 44px apart and drew over each other."""
    css = (CSS / "features-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\n\.features-list \{([^}]*)\}", css)
    assert rule and "grid-auto-rows: max-content" in rule[1]
