"""Source text: the cost is script time inside an idle slot after unlock, which only a real browser at 4x CPU measures (no browser in pytest); the numbers are in the CHANGELOG line.

The idle slot that puts a hidden tab page in the page (`SURFACES.warm`, settings-body.js) must not build another page or a menu's rows (L-general-653).
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
PANEL = (JS / "chat-model-panel.js").read_text(encoding="utf-8")


def test_the_persona_pill_does_not_build_the_chat_page_to_find_its_slot():
    pill = PANEL[PANEL.index("personaOptions.pill = function chatVoicePill"):]
    first = pill[: pill.index("const persona")]
    assert 'document.getElementById("chat-voice-slot")' in first and '$("chat-voice-slot")' not in pill
    # Chat's own build paints the pill again, so one left out before Chat exists still appears.
    assert 'onSurface("chat", paint)' in PANEL


def test_the_persona_pill_builds_its_rows_on_the_first_press():
    pill = PANEL[PANEL.index("personaOptions.pill = function chatVoicePill"):]
    assert 'kebabMenu([], "Persona and answer length")' in pill
    assert "kebabMenu.rows(wrap.lastChild, items)" in pill
