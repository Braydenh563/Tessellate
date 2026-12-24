"""Source text: the chat composer inserts emoji and symbols (L-ui-modernisation-1382).

The owner (2026-12-21) asked for the emoji and symbols to reach everywhere one
is typed. Every note box and document had the picker's doors; the Chat box,
where people write most, had none. It now has the smiley beside the mic, the
Ctrl+; and Ctrl+' chords, and Emoji and Symbol in its "/" menu, all opening
the one picker on its Emoji and Symbols tabs (no Icons: a message shows
`:ph-name:` as typed). Measured in the app at 1440 and 390, light and dark.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
WIRING = (ROOT / "frontend" / "js" / "wiring.js").read_text(encoding="utf-8")
EDITOR = (ROOT / "frontend" / "js" / "editor.js").read_text(encoding="utf-8")
CSS = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend" / "css").glob("*.css"))


def test_the_composer_has_a_named_smiley_before_the_mic() -> None:
    composer = HTML[HTML.index('<div class="row chat-composer">') :]
    composer = composer[: composer.index('id="chat-send"')]
    button = re.search(r'<button id="chat-emoji"[^>]*>', composer)
    assert button, "the smiley is in the composer"
    assert 'aria-label="Insert an emoji or symbol"' in button.group(0) and 'type="button"' in button.group(0)
    assert composer.index('id="chat-emoji"') < composer.index('id="mic-chat"')


def test_the_button_the_chords_and_the_slash_rows_open_emoji_and_symbols_only() -> None:
    assert '$("chat-emoji").addEventListener("click"' in WIRING
    assert 'e.code === "Semicolon" || e.code === "Quote"' in WIRING
    assert WIRING.count('["emoji", "symbol"]') >= 2
    for row in ('id: "chat-emoji"', 'id: "chat-symbol"'):
        line = next(ln for ln in EDITOR.splitlines() if row in ln)
        assert 'editorPickGlyph(document.getElementById("chat-input")' in line and '["emoji", "symbol"]' in line
    assert 'modes = ["emoji", "icon", "symbol"]) {' in EDITOR, "every other caller keeps all three tabs"
    assert "editorPickGlyph" in app_js_text()


def test_a_phone_keeps_the_box_wide_and_the_guide_names_the_doors() -> None:
    rule = re.search(r"@media \(max-width: 599\.98px\) \{\s*\.chat-composer > #chat-emoji \{\s*display: none;", CSS)
    assert rule, "below 600 the phone's own keyboard has emoji; the box keeps its width"
    from tessellate.ai import help_chat

    body = next(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "emoji-and-icons")
    assert "Chat's box has a smiley beside the mic" in body and "Ctrl+'" in body
