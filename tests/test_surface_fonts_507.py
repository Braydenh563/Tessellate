"""Source text: the faces are CSS tokens and settings wiring; the computed fonts are
measured in the running app (fonts507 sweep, L-ui-modernisation-507).

A font per surface.

The design call (recorded on the row): Font stays the app's face (`--ui-font`);
two lists beside it pick the note text's face and the code face. Only faces
that are there offline are offered: Serif, Mono and the vendored ones for a note; for code, the app's monospace stack or
Courier New. "Same as the app" is the note's default, so nothing changes until
a choice is made. Each is a data attribute on the root, applied, validated,
defaulted, mirrored and resettable like Line spacing (test_reading_tokens_1108).
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import index_html_text, with_pieces
from tests._help_text import help_more_text

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"
JS = ROOT / "frontend" / "js"
#: The page's own faces and the ones fetched when chosen (L-general-4817).
TOKENS = "".join((CSS / name).read_text(encoding="utf-8") for name in ("00-tokens-shell.css", "fonts-lazy.css"))
INDEX = index_html_text()
SETTINGS = with_pieces("settings.js")
ROWS = (JS / "settings-rows.js").read_text(encoding="utf-8")
AI_TOOLS = (JS / "ai-tools.js").read_text(encoding="utf-8")
LOOKS = (JS / "settings-looks.js").read_text(encoding="utf-8")
ALL_CSS = "\n".join(p.read_text(encoding="utf-8") for p in sorted(CSS.glob("*.css")))

NOTE = ["app", "serif", "literata", "readable", "lexend", "opendyslexic", "mono"]
CODE = ["mono", "courier"]


def _select(ident: str) -> list[str]:
    block = INDEX[INDEX.index(f'id="{ident}"') :]
    block = block[: block.index("</select>")]
    return re.findall(r'<option value="([a-z]+)"', block)


def test_two_lists_follow_font_in_typography():
    assert _select("note-font") == NOTE
    assert _select("code-font") == CODE
    assert INDEX.index('id="font-seg"') < INDEX.index('id="note-font"') < INDEX.index('id="code-font"') < INDEX.index('id="density-seg"')


def test_each_note_face_has_a_rule_on_the_note_surfaces_and_code_writes_mono():
    #: No new custom property (test_style_scale's budget): a rule per face on the editor, the rich surface and the quick note.
    for value in NOTE[1:]:
        at = TOKENS.index(f':root[data-note-font="{value}"]')
        head = TOKENS[at : TOKENS.index("{", at)]
        for sel in (".note-surface", "#entry-content", "#entry-list .entry-content", "#quick-note-text"):
            assert sel in head, (value, sel)
    #: The editor inside takes the face of the box it is in; naming the app's there undid the choice (L-general-4817).
    chrome = (JS / "documents-cm-theme.js").read_text(encoding="utf-8")
    scroller = chrome[chrome.index('".cm-scroller": {') :]
    assert 'fontFamily: "inherit"' in scroller[: scroller.index("},")]
    #: Code: `--mono` is the hook every code rule already reads with its own fallback.
    assert len(re.findall(r"font-family: var\(--mono,", ALL_CSS)) >= 20
    body = SETTINGS[SETTINGS.index("function applyAppearance") :][:2400]
    assert 'root.style.setProperty("--mono"' in body and 'root.style.removeProperty("--mono")' in body


def test_applied_validated_defaulted_mirrored_and_resettable():
    body = SETTINGS[SETTINGS.index("function applyAppearance") :][:2000]
    assert '"noteFont"' in body and '"codeFont"' in body
    assert '"note-font": "app"' in SETTINGS and '"code-font": "mono"' in SETTINGS
    assert '{ key: "note-font", id: "note-font" }' in ROWS and '{ key: "code-font", id: "code-font" }' in ROWS
    look = AI_TOOLS[AI_TOOLS.index("const OVERRIDABLE_KEYS") :][:600]
    assert '"note-font"' in look and '"code-font"' in look
    assert '"note-font": oneOf(' in LOOKS and '"code-font": oneOf(' in LOOKS


def test_the_guide_names_both():
    more = help_more_text()
    themes = more[more.index('"id": "themes"') :][:5000]
    assert "Note text" in themes and "Code" in themes
