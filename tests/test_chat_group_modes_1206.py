"""Source text: the second Group by control is gone, an absence in the code that no request can show; the list's choices are read from chat-order.js.

The chat list has one Group by list, and its first choice says what it does (L-chat-314).

The owner, 2026-12-06, with "No grouping" ticked and a folder at the top of the
list: "so Im selected on no grouping but I have notes in a folder, is that
accurate?". Folders and pinned chats stay on top whatever the grouping, so the
choice is named for that; and an older second control (chat-groups.js, its own
four modes in browser prefs) is gone, so the server's view is the one list.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.core import chat_view

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _menu_modes() -> list[tuple[str, str, str]]:
    order = (JS / "chat-order.js").read_text(encoding="utf-8")
    block = order[order.index("const CHAT_GROUPS = [") : order.index("];", order.index("const CHAT_GROUPS = ["))]
    return re.findall(r'\["(\w+)", "([^"]+)", "([^"]+)"\]', block)


def test_there_is_one_list_of_group_modes():
    assert not (JS / "chat-groups.js").exists()
    assert "chat-groups" not in (JS / "chat-list.js").read_text(encoding="utf-8")
    keys = [key for key, _label, _title in _menu_modes()]
    assert keys and set(keys) <= set(chat_view.GROUPS), (keys, chat_view.GROUPS)


def test_the_first_choice_names_what_it_does():
    key, label, title = _menu_modes()[0]
    assert key == "none" and label.endswith("One list"), label
    assert "folders" in title.lower() and "on top" in title.lower(), title
    for path in JS.glob("*.js"):
        assert "No grouping" not in path.read_text(encoding="utf-8"), path.name
