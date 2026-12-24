"""A tool, said in words (audit 2026-12-22, b1 harness).

A failed call was shown under its code name ("Get_note", "couldn't rename tag") beside a note written for the
model. The words are read off the name, verb then thing, so a new tool has them the day it is added; `_WORDS`
holds the names that do not read that way.
"""

from __future__ import annotations

import re

from tessellate.ai import tools

_WORDS = {
    "ask_user": "ask you something",
    "save_user_preference": "remember a rule for you",
    "related_notes": "find a note's connections",
    "path_between": "find how two notes connect",
    "notebook_structure": "look at the notebook's shape",
    "notebook_overview": "look over your notebook",
    "get_note": "open a note",
    "get_document": "open a document",
    "check_learned": "check what was learned about you",
    "audit_link_reasons": "rewrite the reasons on links",
    "restore_link_reasons": "put the reasons on links back",
    "generate_diagram": "draw notes on a board",
    "map_from_note": "make a map from a note",
    "place_library_item": "place a library item",
    "make_plan": "plan the steps",
    "compress_chat": "shorten this chat",
    "get_current_time": "read the time",
    "calculate": "work out a sum",
    "read_text": "read the dates and amounts in a text",
    "propose_act": "prepare a change",
    "pin_note": "pin a note",
    "render_mermaid": "check a diagram",
    "find_stale_notes": "find notes you have not opened in a while",
    "count_month_figures": "count the month's figures",
    "get_person_page": "open a person's page",
    "list_everything": "list your things by day",
    "object_history": "read when a thing was made and changed",
    "read_records": "read your records",
    "find_on_screen": "show a place in the app",
    "list_library": "look in the board library",
    "search_help": "look in the app's help",
    "web_search": "search the web",
    "read_url": "open a web page",
    "browser_open": "open a web page",
    "browser_read": "read the open web page",
    "browser_follow": "follow a link on the web page",
    "browser_find": "find text on the web page",
    "browser_back": "go back to the last web page",
    "list_entities": "list your people and places",
    "start_flashcards": "start flashcards",
    "summarize_notes": "sum up your notes",
    "search_chat_history": "search your earlier chats",
    "search_whiteboard": "search your boards",
    "find_contradictions": "find where your notes disagree",
    "find_similar_notes": "find notes like this one",
    "set_setting": "change a setting",
    "check_answer": "check the answer against its sources",
}
_YOURS = {"list", "search", "count", "summarize", "find", "edit", "move", "link", "unlink", "export", "merge"}
_PRIVATE = re.compile(r"\b(note|document|file|entry)\b[^.]{0,40}\bis private\b", re.I)


def said(name: str) -> str:
    """What the tool does, as "Could not …" would go on: "rename a tag"."""
    if name in _WORDS:
        return _WORDS[name]
    verb, _, thing = name.partition("_")
    thing = thing.replace("_", " ")
    if thing.endswith("s"):
        article = "your " if verb in _YOURS else "the "
    else:
        article = "an " if thing[:1] in "aeiou" else "a "
    return f"{verb} {article}{thing}" if thing else verb


def done(name: str) -> str:
    """A finished call that brought no words of its own."""
    return f"ph:check Finished: {said(name)}" if name in tools.TOOLS else "ph:check Used a tool"


def again(name: str) -> str:
    """A read whose result the turn already holds."""
    return f"↩︎ Already did this: {said(name)}"


def failed(name: str, error: str = "", why: str = "", icon: str = "warning") -> str:
    """The row for a call that did not run or came back with an error."""
    if name not in tools.TOOLS:
        return f"ph:{icon} Tried something the app cannot do"
    private = _PRIVATE.search(error)
    if private:
        thing = private.group(1).lower()
        return f"ph:{icon} Could not open a private {'note' if thing == 'entry' else thing}"
    return f"ph:{icon} Could not {said(name)}{f': {why}' if why else ''}"
