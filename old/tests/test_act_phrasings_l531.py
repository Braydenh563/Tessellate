"""L-chat-531 (AI audit 9): each act class reads ordinary phrasings, held to a floor per class.

Measured before the synonym table (`ai/act_synonyms.py`), out of 20: archive 13, theme 15, open 9, tag 12,
complete 16, navigate 15, summarise 13, rename 14. The floor is 17 of 20 (85 in 100, the row's figure).
"show me the X note" reads as `find`, the decided reading of a "show" (CHAT_PLAN decision 81), so it counts.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands

NOW = datetime(2026, 12, 12, 10, 0)
FLOOR = 17

PHRASINGS = {
 "archive": ["archive the boiler note", "put the boiler note in the archive", "file away the boiler note", "shelve the boiler note",
   "move the boiler note to the archive", "send the boiler note to the archive", "archive my boiler note", "please archive the boiler note",
   "can you archive the boiler note", "stash the boiler note in the archive", "put my boiler note away in the archive", "file the boiler note away",
   "archive boiler note", "could you archive my boiler note", "archive the note about the boiler", "move my boiler note into the archive",
   "tuck the boiler note away in the archive", "archive the boiler note please", "add the boiler note to the archive", "pop the boiler note in the archive"],
 "set_theme": ["switch to dark mode", "set the theme to dark mode", "turn on dark", "turn on dark mode", "use the dark theme", "make it dark",
   "change the theme to light", "go dark", "dark mode please", "enable dark mode", "light mode please", "switch to the light theme", "set dark theme",
   "can you turn on dark mode", "use light mode", "change to dark mode", "turn dark mode on", "turn off dark mode", "make the app dark", "put it in dark mode"],
 "open": ["open the boiler note", "show me the boiler note", "display the boiler note", "view the boiler note", "let me see the boiler note",
   "pull up the boiler note", "bring up the boiler note", "open my boiler note", "can you open the boiler note", "show the boiler note",
   "open up the boiler note", "take me to the boiler note", "go to the boiler note", "load the boiler note", "I want to see the boiler note",
   "please open the boiler note", "view my boiler note", "display my boiler note", "let me look at the boiler note", "get the boiler note up"],
 "tag": ["tag the boiler note with urgent", "mark the boiler note as urgent", "label the boiler note urgent", "add the tag urgent to the boiler note",
   "tag the boiler note urgent", "put an urgent tag on the boiler note", "give the boiler note the tag urgent", "add urgent to the boiler note's tags",
   "please tag the boiler note urgent", "tag my boiler note as urgent", "can you tag the boiler note with urgent", "label my boiler note as urgent",
   "add a tag urgent to the boiler note", "mark my boiler note urgent", "tag boiler note with urgent", "flag the boiler note as urgent",
   "stick an urgent tag on the boiler note", "add the urgent tag to the boiler note", "tag the boiler note as urgent", "apply the tag urgent to the boiler note"],
 "complete": ["mark the bins reminder done", "close the bins reminder", "tick off the bins reminder", "complete the bins reminder", "I put the bins out",
   "the bins reminder is done", "finish the bins reminder", "check off the bins reminder", "mark the bins reminder as complete", "done with the bins reminder",
   "mark bins as done", "cross off the bins reminder", "tick the bins reminder", "set the bins reminder to done", "mark the bins reminder completed",
   "please mark the bins reminder done", "can you complete the bins reminder", "the bins are done", "mark put the bins out as done", "dismiss the bins reminder"],
 "navigate": ["go to settings", "jump to settings", "open settings", "take me to settings", "show me the settings", "open the settings page",
   "go to the graph", "open the timeline", "show the timeline", "jump to the timeline", "take me to the library", "switch to the library",
   "open the reminders page", "go to my reminders", "navigate to settings", "bring up settings", "open the dashboard", "go to the dashboard",
   "head to settings", "show me the library"],
 "summarise": ["summarise the boiler note", "summarize the boiler note", "give me a summary of the boiler note", "sum up the boiler note",
   "what's the gist of the boiler note", "tl;dr the boiler note", "boil down the boiler note", "recap the boiler note", "short version of the boiler note",
   "summarise my boiler note", "can you summarise the boiler note", "please summarize the boiler note", "a summary of the boiler note",
   "brief me on the boiler note", "give me the gist of the boiler note", "summarise the note about the boiler", "quick summary of the boiler note",
   "condense the boiler note", "outline the boiler note", "what does the boiler note say in short"],
 "rename": ["rename the boiler note to Heating", "call the boiler note Heating", "retitle the boiler note Heating", "change the title of the boiler note to Heating",
   "rename boiler note to Heating", "give the boiler note the title Heating", "name the boiler note Heating", "change the boiler note's title to Heating",
   "please rename the boiler note to Heating", "can you rename the boiler note to Heating", "rename my boiler note Heating", "set the title of the boiler note to Heating",
   "retitle my boiler note as Heating", "make the boiler note's title Heating", "rename the boiler note as Heating", "change the name of the boiler note to Heating",
   "title the boiler note Heating", "call my boiler note Heating instead", "the boiler note should be called Heating", "relabel the boiler note Heating"],
}
WANT = {"archive": {"archive"}, "set_theme": {"set_theme"}, "open": {"open", "open_object", "find"}, "tag": {"tag", "tag_many"}, "complete": {"complete"},
        "navigate": {"navigate"}, "summarise": {"summarise"}, "rename": {"rename"}}


@pytest.mark.parametrize("act", sorted(PHRASINGS))
def test_each_act_class_reads_its_phrasings_above_the_floor(act):
    missed = [said for said in PHRASINGS[act] if (commands.read(said, NOW) or {}).get("intent") not in WANT[act]]
    assert len(PHRASINGS[act]) - len(missed) >= FLOOR, missed


@pytest.mark.parametrize(
    ("said", "intent", "field", "value"),
    [
        ("mark the boiler note as urgent", "tag", "tags", ["urgent"]),
        ("relabel the boiler note Heating", "rename", "title", "Heating"),
        ("the boiler note should be called Heating", "rename", "title", "Heating"),
        ("jump to settings", "navigate", "surface", "settings"),
        ("set the theme to dark mode", "set_theme", "name", "dark"),
        ("mark the bins reminder as done", "complete", "about", "bins"),
    ],
)
def test_a_restated_phrasing_keeps_its_arguments(said, intent, field, value):
    parsed = commands.read(said, NOW)
    assert parsed["intent"] == intent and parsed[field] == value, parsed


@pytest.mark.parametrize("said", ["see you later", "head to the shops", "let me see what I wrote", "load more", "clear the reminder"])
def test_ordinary_words_are_not_made_acts(said):
    assert commands.read(said, NOW) is None
