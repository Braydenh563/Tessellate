"""Source text: reads the Sources panel's kind table in answer-kit.js, because the page code needs a browser; the assert is that every kind the server can list is in it.

Found on a phone, 2026-12-22: a question only a saved chat matched drew "Sources:" with nothing after it, and the chat
wore a note's glyph, because its kind was in neither table.
"""

from __future__ import annotations

import re

from tessellate.api import chat_items
from tests._app_js import frontend_text
from tests._things import table_kinds


def test_every_kind_an_answer_can_list_is_counted_by_name():
    """The table is a literal in the page's script; running the panel needs a DOM."""
    boot = frontend_text("chat-agent.js").split("const CHAT_SOURCE_GROUPS = [")[1].split("\n];")[0]
    more = frontend_text("answer-kit.js").split("const groups = [...CHAT_SOURCE_GROUPS")[1].split("];")[0]
    known = table_kinds(boot) | set(re.findall(r'\["(\w+)", "[\w-]+", "', more))
    assert set(chat_items.LABELS) <= known, set(chat_items.LABELS) - known
