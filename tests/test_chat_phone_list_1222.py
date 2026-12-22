"""Source text: the phone's Chats sheet is filled by its list.

The list kept the height cap (three rows, then 40vh) from when it stood above the conversation. The panel is a sheet of
the whole height below 600 px now, so two chats showed over an empty sheet, and the link to the rest was hidden (chat
hunt, 2026-12-22; measured at 390x844: a list of 96 px in a sheet of 712).
"""

from __future__ import annotations

import re

from tests._css_buckets import split_top
from tests._css_paths import CSS_FILES


def _rules_for(target: str):
    for path in CSS_FILES:
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for selector, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css):
            if any(re.search(rf"{target}$", part.strip()) for part in split_top(selector)):
                yield path.name, body


def test_the_chat_list_has_no_height_cap_of_its_own():
    """Read from the stylesheet: nothing in this suite lays a page out."""
    rules = list(_rules_for("#conversation-list"))
    assert rules
    assert [name for name, body in rules if "max-height" in body] == []


def test_the_way_to_the_other_chats_is_not_hidden():
    """Read from the stylesheet: nothing in this suite lays a page out."""
    assert [name for name, body in _rules_for(r"\.conv-browse-all") if "display: none" in body] == []
