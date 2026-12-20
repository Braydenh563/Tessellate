"""Board AI acts (L-whiteboard-154): summarise a frame, stickies to a mind map, explain a link.

Each is a command in the one table, offered from the board's menu, drafted in the chat or built by
`/whiteboard/maps/from-text`, and named in the Guide. Driven in the app: a frame with three items
drafts "Summarise what is in the frame ..." with the three lines; three stickies make a 6-topic map."""

import re

from tests._app_js import frontend_text, index_html_text
from tests._help_text import help_chat_text

COMMANDS = frontend_text("whiteboard-commands.js")
STAMPS = frontend_text("whiteboard-map-stamps.js")
IDS = ("ai-summarise-frame", "ai-stickies-to-map", "ai-explain-link")


def test_each_act_is_a_command_a_menu_row_and_a_function() -> None:
    index = index_html_text()
    for cid in IDS:
        assert f'{{ id: "{cid}"' in COMMANDS
        assert f'data-wb-cmd="{cid}"' in index
    for fn in ("aiSummariseFrame", "aiExplainLink", "aiStickiesToMap"):
        assert re.search(rf"\b{fn}: wbAi", STAMPS)


def test_the_acts_send_nothing_for_the_person() -> None:
    body = STAMPS[STAMPS.index("async function wbAiDraft") : STAMPS.index("function wbAiSummariseFrame")]
    assert "sendChatMessage" not in body, "a draft is read and sent by the person"


def test_the_guide_names_them() -> None:
    text = help_chat_text()
    for words in ("Summarise this frame", "Explain this link", "Stickies to a mind map"):
        assert words in text
