"""L-chat-346: ten or more natural phrasings per act, each read as that act.

A ratchet on the reader: an act whose phrasing table loses a row, or a new act
without ten, fails here. "This chat" is read as the open chat, never spelled
into a note name ("rename this chat to Mossy" once became a note rename).
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands

NOW = datetime(2026, 12, 6, 9, 0)

TABLE = {
    #: Bare "dark mode" stays a sentence about notes (test_chat_acts_2_1112_d), so it is not a row.
    "set_theme": [
        "dark mode on", "light theme on", "go dark", "go light", "lights off", "night mode", "switch to dark mode",
        "change the theme to light", "set the theme to system", "follow the system theme", "make it dark",
        "turn on dark mode", "turn off dark mode", "use light mode",
    ],
    "make_goal": [
        "add a goal to run a marathon", "make a goal called Read more", "new goal: learn Spanish", "set a goal to save money",
        "create a goal Fitness", "start a goal to learn guitar", "I want a goal to sleep earlier", "please create a goal called Garden",
        "can you add a goal to read more", "new goal learn chess",
    ],
    "restore": [
        "restore the budget note", "bring back the budget note", "undelete the budget note", "restore the note from the bin",
        "undo deleting the budget note", "restore budget note from the bin", "please restore the budget note",
        "bring back my budget note from the bin", "undelete note 12", "restore the last deleted note",
    ],
    "complete": [
        "mark the dentist reminder done", "complete the dentist reminder", "tick off the dentist reminder",
        "check off the dentist reminder", "I finished the dentist reminder", "done with the dentist reminder",
        "finish the dentist reminder", "please complete the dentist reminder", "can you tick off the dentist reminder",
        "mark the dentist reminder as done",
    ],
    "chat_rename": [
        "rename this chat to Mossy", "call this chat Mossy", "title this chat Mossy", "rename the current chat to Mossy",
        "retitle this chat as Mossy", "name this chat Mossy", "please rename this chat to Mossy", "rename this conversation to Mossy",
        "could you call this chat Mossy", "rename the chat about Paris to Mossy",
    ],
}


@pytest.mark.parametrize("act", sorted(TABLE))
def test_each_act_has_ten_phrasings(act):
    assert len(TABLE[act]) >= 10


@pytest.mark.parametrize(("act", "text"), [(a, t) for a, rows in sorted(TABLE.items()) for t in rows])
def test_a_phrasing_is_read_as_its_act(act, text):
    parsed = commands.read(text, NOW)
    assert parsed and parsed["intent"] == act, (text, parsed)


def test_this_chat_is_not_spelled_into_a_note_name():
    parsed = commands.read("rename this chat to Mossy", NOW)
    assert parsed["chat"] == "this chat" and parsed["title"] == "Mossy"
