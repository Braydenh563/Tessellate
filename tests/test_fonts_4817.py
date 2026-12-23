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
    html = index_html_text()
    link = re.search(r'<link[^>]*fonts-lazy\.css[^>]*>', html).group(0)
    assert re.search(r"\sdisabled\b", link), "a disabled sheet is not fetched"
    assert html.index(link) < html.index("/js/theme-boot.js"), "theme-boot turns it on before the first paint"
    assert not re.search("Lexend|Literata|OpenDyslexic", (FRONTEND / "css/00-tokens-shell.css").read_text(encoding="utf-8"))
    boot = (FRONTEND / "js/theme-boot.js").read_text(encoding="utf-8")
    apply = with_pieces("settings.js")
    for source in (boot, apply):
        tested = re.search(r"if \(/([a-z|]+)/\.test\([^\n]+\) (?:document\.getElementById|\$)\(\"face-sheet\"\)\.disabled = false;", source)
        assert tested and tested.group(1).split("|") == list(FACES)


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
