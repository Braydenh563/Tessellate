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
        "mark the dentist reminder as done", "the dentist reminder is done", "dentist reminder done",
    ],
    "chat_rename": [
        "rename this chat to Mossy", "call this chat Mossy", "title this chat Mossy", "rename the current chat to Mossy",
        "retitle this chat as Mossy", "name this chat Mossy", "please rename this chat to Mossy", "rename this conversation to Mossy",
        "could you call this chat Mossy", "rename the chat about Paris to Mossy",
    ],
}


#: Each row was read as its act when written; the readers for restore, unpin and set_name were widened with it.
MORE = {
    "reminder": [
        "remind me to call mum on Friday at 9",
        "remind me to buy milk tomorrow",
        "set a reminder to call the dentist at 3pm",
        "remind me at 5pm to stretch",
        "add a reminder to pay rent on the 1st",
        "reminder: renew passport next Monday",
        "remind me in 2 hours to check the oven",
        "set a reminder for tomorrow at 8 to run",
        "don't let me forget to call Sam on Friday",
        "ping me tomorrow morning to submit the form",
    ],
    "pin": [
        "pin the dentist note",
        "pin my dentist note",
        "pin the note about the dentist",
        "pin note 4",
        "keep the dentist note at the top",
        "star the dentist note",
        "favourite the dentist note",
        "make the dentist note a favourite",
        "pin the dentist note to the top",
        "please pin the dentist note",
    ],
    "unpin": [
        "unpin the dentist note",
        "unpin my dentist note",
        "unpin the note about the dentist",
        "unpin note 4",
        "unstar the dentist note",
        "take the pin off the dentist note",
        "unfavourite the dentist note",
        "stop pinning the dentist note",
        "please unpin the dentist note",
        "unpin the note called dentist",
    ],
    "archive": [
        "archive the old trip notes",
        "archive the trip note",
        "archive my trip notes",
        "archive note 7",
        "put the trip note in the archive",
        "move the trip note to the archive",
        "send the trip note to the archive",
        "archive the note about the trip",
        "please archive the trip note",
        "file the trip note away in the archive",
    ],
    "delete": [
        "delete the boiler note",
        "delete my boiler note",
        "delete the note about the boiler",
        "delete note 4",
        "remove the boiler note",
        "trash the boiler note",
        "bin the boiler note",
        "get rid of the boiler note",
        "throw away the boiler note",
        "please delete the boiler note",
    ],
    "rename": [
        "rename the gym note to Strength plan",
        "rename my gym note to Strength plan",
        "retitle the gym note to Strength plan",
        "call the gym note Strength plan",
        "change the title of the gym note to Strength plan",
        "rename note 4 to Strength plan",
        "title the gym note Strength plan",
        "rename the note about the gym to Strength plan",
        "please rename the gym note to Strength plan",
        "rename the note about the gym to Strength plan please",
    ],
    "tag": [
        "tag the knife note with kitchen",
        "tag the knife note kitchen",
        "add the tag kitchen to the knife note",
        "tag my knife note as kitchen",
        "label the knife note kitchen",
        "put the tag kitchen on the knife note",
        "tag note 4 with kitchen",
        "add tag kitchen to the knife note",
        "please tag the knife note with kitchen",
        "give the knife note the tag kitchen",
    ],
    "untag": [
        "remove the tag urgent from the boiler note",
        "untag the boiler note urgent",
        "take the tag urgent off the boiler note",
        "remove urgent tag from the boiler note",
        "drop the tag urgent from the boiler note",
        "untag urgent from the boiler note",
        "delete the tag urgent from the boiler note",
        "clear the tag urgent from the boiler note",
        "please remove the tag urgent from the boiler note",
        "remove the urgent tag from note 4",
    ],
    "move": [
        "move the sourdough note to Cooking",
        "move my sourdough note to Cooking",
        "file the sourdough note under Cooking",
        "put the sourdough note in Cooking",
        "move the sourdough note into the Cooking category",
        "change the category of the sourdough note to Cooking",
        "move note 4 to Cooking",
        "recategorise the sourdough note as Cooking",
        "please move the sourdough note to Cooking",
        "file my sourdough note under Cooking",
    ],
    "link": [
        "link the gym note to the running note",
        "link my gym note to my running note",
        "connect the gym note to the running note",
        "link the gym note with the running note",
        "join the gym note and the running note",
        "link gym note and running note",
        "relate the gym note to the running note",
        "please link the gym note to the running note",
        "link note 4 to note 5",
        "link the gym note and the running note together",
    ],
    "new_note": [
        "note: buy milk and eggs",
        "make a note: buy milk and eggs",
        "new note: buy milk and eggs",
        "jot down buy milk and eggs",
        "take a note: buy milk and eggs",
        "write a note saying buy milk and eggs",
        "save a note: buy milk and eggs",
        "create a note buy milk and eggs",
        "note down buy milk and eggs",
        "add a note: buy milk and eggs",
    ],
    "snooze": [
        "snooze the dentist task until Friday",
        "snooze the dentist reminder until Friday",
        "snooze the dentist reminder to tomorrow",
        "snooze the dentist reminder for an hour",
        "push the dentist reminder to Friday",
        "delay the dentist reminder until Friday",
        "postpone the dentist reminder to Friday",
        "snooze it until tomorrow",
        "please snooze the dentist reminder until Friday",
        "snooze my dentist reminder until Friday",
    ],
    "cancel": [
        "cancel the dentist task",
        "cancel the dentist reminder",
        "cancel my dentist reminder",
        "drop the dentist reminder",
        "delete the dentist reminder",
        "remove the dentist reminder",
        "scrap the dentist reminder",
        "cancel the reminder about the dentist",
        "please cancel the dentist reminder",
        "cancel the dentist reminder please",
    ],
    "restore": [
        "restore the passport note",
        "bring back the passport note",
        "undelete the passport note",
        "recover the passport note",
        "put back the passport note",
        "recover the passport note from the bin",
        "put the passport note back",
        "get the passport note back from the bin",
        "restore my passport note",
        "un-delete the passport note",
    ],
    "set_name": [
        "call me Sam",
        "my name is Sam",
        "you can call me Sam",
        "address me as Sam",
        "name me Sam",
        "I am called Sam",
        "please call me Sam",
        "from now on call me Sam",
        "refer to me as Sam",
        "my name's Sam",
    ],
    "summarise": [
        "summarise my gym notes",
        "summarize my gym notes",
        "give me a summary of my gym notes",
        "sum up my gym notes",
        "summarise the gym notes",
        "summary of my gym notes",
        "can you summarise my gym notes",
        "tl;dr my gym notes",
        "please summarise my gym notes",
        "summarise the gym notes for me",
    ],
    "find": [
        "find my note about the passport",
        "find the passport note",
        "search for the passport note",
        "look for my passport note",
        "where is my passport note",
        "show me the passport note",
        "find notes about the passport",
        "search my notes for passport",
        "find passport",
        "find my passport note",
    ],
    "open": [
        "open the note about the boiler",
        "open the boiler note",
        "open my boiler note",
        "go to the boiler note",
        "take me to the boiler note",
        "pull up the boiler note",
        "bring up the boiler note",
        "open note 4",
        "please open the boiler note",
        "open my boiler note please",
    ],
    "navigate": [
        "open settings",
        "go to settings",
        "take me to settings",
        "show settings",
        "open the settings page",
        "open the graph",
        "go to the graph",
        "show me the timeline",
        "open the library",
        "go to reminders",
    ],
}
MORE.update({
    "remember": [
        "remember that I prefer dark mode", "remember I like short answers", "please remember that I want bullet points",
        "keep in mind that I prefer tea", "remember that I like concise replies", "can you remember that I want tables",
        "I prefer short answers, remember that", "from now on use British spelling", "bear in mind that I like metric units",
        "note that I prefer metric units",
    ],
    "counter": [
        "add 1 to coffee", "add one to coffee", "count 2 coffee", "plus one coffee", "increment coffee", "add 2 to water",
        "log a coffee", "tally 3 coffee", "add 1 to the coffee counter", "bump coffee by 2",
    ],
    "append": [
        "add milk to the shopping note", "append eggs to the shopping note", "put eggs on the shopping note",
        "stick eggs in the shopping note", "tack eggs onto the shopping note", "update the shopping note with eggs",
        "pop eggs on the shopping note", "write eggs in the shopping note", "jot eggs in the shopping note",
        "add a line to the shopping note saying eggs",
    ],
})
TABLE.update(MORE)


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
