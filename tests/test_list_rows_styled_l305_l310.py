"""Source text: the styling is a lazy sheet the browser loads; these read which bundle carries it, the sweep measured the result.

Two lists the owner found unstyled (2026-12-06, screenshots), measured in the app.

L-ui-modernisation-310: "Around this note" rows were filled accent buttons with
centred text and the title running into its cue ("programsLinks here"):
ask-browser.js fetched connections.js alone, so `connectionRowEl`'s sheet
(connections-lazy.css) never came. With the bundle: transparent, left, cue below.

L-chat-305: the chat folder head was centred (a button centres its content),
a chat in a folder sat 9.6px in, and the pinned divider was a 28px box
(`#conversation-list li`'s target height beat `.conv-divider`). Measured after:
chevron at the row's left (x 28 in a 22 row), chats 20px in, divider 1px.
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
JS = CSS.parent / "js"


def test_connection_rows_always_come_with_their_sheet():
    every = "".join(p.read_text(encoding="utf-8") for p in JS.glob("*.js"))
    assert 'lazyScript("/js/connections.js")' not in every  # the script alone leaves its rows unstyled
    assert 'ensureModule("connections").catch(() => null)' in (JS / "ask-browser.js").read_text(encoding="utf-8")


def test_chat_folder_head_is_left_and_its_chats_step_in():
    css = (CSS / "chat-folders-lazy.css").read_text(encoding="utf-8")
    toggle = re.search(r"#conversation-list \.conv-folder-toggle \{([^}]*)\}", css).group(1)
    assert "justify-content: flex-start" in toggle
    inside = re.search(r"#conversation-list li\.conv-in-folder \{([^}]*)\}", css).group(1)
    assert "margin-left: var(--space-7)" in inside


def test_the_pinned_divider_is_a_rule_not_a_row():
    css = (CSS / "05-sidebars-themes.css").read_text(encoding="utf-8")
    rule = re.search(r"#conversation-list li\.conv-divider \{([^}]*)\}", css).group(1)
    assert "height: 1px" in rule and "min-height: 0" in rule
