"""Source text: the next-question label and the reset button's words are copy in the page and its script, so the check reads them as text (L-chat-547)."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent


def test_ask_names_its_follow_ups_as_chat_does_and_has_no_new_chat_button():
    assert 'label.textContent = "Next:";' in frontend_text("ask-compose.js")
    assert '"Ask next:"' not in frontend_text("ask-compose.js")
    html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    button = re.search(r'<button id="new-chat-btn".*?</button>', html, re.S).group(0)
    assert button.endswith(">Start over</button>"), button

