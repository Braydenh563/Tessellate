"""Source text: a face is a file, a rule and a list row; drawn and measured in the running app by fonts4817.js.

L-general-4817 (the owner, 2026-12-23: "should there be more app font options?"): Lexend, Literata and OpenDyslexic,
under an open font licence, in the app and offline, and nothing at boot for whoever keeps the font they have.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from tests._app_js import index_html_text, with_pieces

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
LAZY = (FRONTEND / "css" / "fonts-lazy.css").read_text(encoding="utf-8")
FACES = {"lexend": "Lexend", "literata": "Literata", "opendyslexic": "OpenDyslexic"}


def test_each_face_is_shipped_with_its_licence_and_recorded():
    record = {row["path"]: row for row in json.loads((FRONTEND / "vendor/PROVENANCE.json").read_text(encoding="utf-8"))}
    named = re.findall(r'url\("\.\./vendor/([^"]+)"\)', LAZY)
    shipped = [str(p.relative_to(FRONTEND / "vendor")) for key in FACES for p in (FRONTEND / "vendor" / key).glob("*.woff2")]
    assert sorted(named) == sorted(shipped), "no file without a rule, no rule without a file"
    for name in named:
        assert (FRONTEND / "vendor" / name).read_bytes()[:4] == b"wOF2", name
        assert record[f"frontend/vendor/{name}"]["licence"] == "SIL OFL 1.1"
    for key in FACES:
        assert "SIL OPEN FONT LICENSE" in (FRONTEND / "vendor" / key / "LICENSE").read_text(encoding="utf-8").upper()
    assert sum((FRONTEND / "vendor" / name).stat().st_size for name in named) < 520_000, "the installer carries every byte"


def test_nothing_is_fetched_until_a_face_is_chosen_or_the_lists_are_shown():
    raw = (FRONTEND / "index.html").read_text(encoding="utf-8")
    #: Only named for the new design, whose files theme-boot.js asks for when it is the one chosen.
    assert "fonts-lazy" not in re.sub(r' data-blend="[^"]*"', "", raw), "the page links it for nobody"
    assert not re.search("Lexend|Literata|OpenDyslexic", (FRONTEND / "css/00-tokens-shell.css").read_text(encoding="utf-8"))
    widgets = (FRONTEND / "js/dashboard-widgets.js").read_text(encoding="utf-8")
    faces = widgets[widgets.index("refreshArtForTheme.faces = {") :]
    tested = re.search(r'if \(/([a-z|]+)/\.test\(font \+ noteFont\)\) lazyScript\("/css/fonts-lazy\.css"\);', faces)
    assert tested and tested.group(1).split("|") == list(FACES)
    assert "refreshArtForTheme.faces.chosen(root.dataset);" in with_pieces("settings.js")


def test_every_row_is_in_its_own_face_and_says_what_it_is_for():
    html = index_html_text()
    for ident in ("font-seg", "note-font"):
        block = html[html.index(f'id="{ident}" ') :]
        block = block[: block.index("</select>")]
        for key, family in FACES.items():
            row = re.search(rf'<option value="{key}"[^>]*>', block).group(0)
            assert f'data-menu-class="select-face-{key}"' in row and "aria-description=" in row
            for rule in (f".select-face-{key} {{", f':root[data-font="{key}"] {{', f':root[data-note-font="{key}"]'):
                assert re.search(rf'{re.escape(rule)}[^}}]*"{family}"', LAZY), (rule, family)


def test_opendyslexic_is_drawn_to_the_size_of_the_others():
    """At its own size it is 1.4 times as wide as Lexend and 1.82em tall: labels were cut (fontmatrix.js)."""
    rules = [rule for rule in re.findall(r"@font-face \{[^}]*\}", LAZY) if "OpenDyslexic" in rule]
    assert len(rules) == 2
    for rule in rules:
        assert all(f"{name}:" in rule for name in ("size-adjust", "ascent-override", "descent-override"))
