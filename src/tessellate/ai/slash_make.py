"""The slash commands that make things (L-chat-856; the owner, 2026-10-12:
"/ commands that make new objects, each also reachable by natural language").

Every one is a sentence command (`slash_extra`): `/board Trip` is "create a
board called Trip" to the whole turn, so the typed command and the plain
words are one act, shown as the card it would run and made only on Confirm
(every act waits for consent). Nothing here writes. A command typed bare, or
with words it cannot read, says how to type it (`GUIDE`).
"""

from __future__ import annotations

import re
from collections.abc import Callable

_PAIR = re.compile(r"^(.+?)\s+(?:to|and|with)\s+(.+)$", re.I)
_LEAD = re.compile(r"^(?:me\s+)?(?:to\s+)?", re.I)


def _called(sentence: str) -> Callable[[str], str | None]:
    return lambda arg: f"{sentence} {arg}" if arg else None


def _tag(arg: str) -> str | None:
    """`/tag dentist health`: the last word is the tag, the rest names the note."""
    note, _, tag = arg.rpartition(" ")
    return f"tag the {note.strip()} note with {tag.lstrip('#')}" if note.strip() and tag.lstrip("#") else None


def _link(arg: str) -> str | None:
    pair = _PAIR.match(arg)
    return f"link the {pair.group(1)} note to the {pair.group(2)} note" if pair else None


def _remind(arg: str) -> str | None:
    what = _LEAD.sub("", arg, count=1)
    return f"remind me to {what}" if what else None


def _skill(arg: str) -> str | None:
    """`/skill Tidy: tidies my notes`, or `/skill Tidy that tidies my notes`."""
    name, colon, what = arg.partition(":")
    if colon:
        return f"save a skill called {name.strip()} that {what.strip()}" if name.strip() and what.strip() else None
    return f"save a skill called {arg}" if re.search(r"\s(?:that|which|to)\s", arg) else None


def _clip(arg: str) -> str | None:
    link = arg.strip("<> ")
    return f"clip {link}" if re.match(r"https?://\S+$", link, re.I) else None


SAID: dict[str, Callable[[str], str | None]] = {
    "note": _called("create a note called"),
    "quick": lambda arg: f"create a note: {arg}" if arg else None,
    "checklist": lambda arg: f"make a checklist called {arg}" if ":" in arg else None,
    "meeting": _called("start a meeting note called"),
    "remind": _remind,
    "board": _called("create a board called"),
    "map": _called("create a mind map called"),
    "doc": _called("start a document called"),
    "goal": _called("create a goal called"),
    "category": _called("create a category called"),
    "tag": _tag,
    "link": _link,
    "idea": lambda arg: f"create a note: {arg} tagged idea" if arg else None,
    "template": _called("make a template called"),
    "event": lambda arg: f"add an event {arg}" if arg else None,
    "skill": _skill,
    "folder": _called("create a folder called"),
    "clip": _clip,
}
#: The ones that open a place, whole with no words (L-chat-1112): `place_acts` reads each sentence.
PLACED: dict[str, Callable[[str], str | None]] = {
    "sheet": lambda arg: f"make a sheet called {arg}" if arg else "make a sheet",  # a sentence bare too (L-chat-1898)
    "journal": lambda arg: "open today's note",
    "daily": lambda arg: "open today's note",
    "dictate": lambda arg: "start dictation",
    "undo": lambda arg: "undo that",
}
_WAITS = "Nothing is made until you confirm."
GUIDE = {
    "note": f"Say the title, then the words: /note Pack list: socks, shirts. {_WAITS}",
    "quick": f"Say the words to keep: /quick buy stamps. {_WAITS}",
    "checklist": f"Say the title, a colon, then the items: /checklist Packing: socks, shirts. {_WAITS}",
    "meeting": f"Say what the meeting is: /meeting Standup. {_WAITS}",
    "remind": f"Say what and when: /remind call mum tomorrow at 9am. {_WAITS}",
    "board": f"Say the board's name: /board Trip. {_WAITS}",
    "map": f"Say the mind map's name: /map Trip. {_WAITS}",
    "doc": "Say the document's title: /doc Budget. It starts blank, once you press Create.",
    "goal": f"Say the goal: /goal Run 5k. {_WAITS}",
    "category": f"Say the category's name: /category Errands. {_WAITS}",
    "tag": f"Say the note, then the tag: /tag dentist health. {_WAITS}",
    "link": f"Say the two notes: /link dentist to haircut. {_WAITS}",
    "idea": f"Say the idea: /idea a garden by the shed. It is kept as a note tagged idea. {_WAITS}",
    "template": f"Say the template's name, and its sections if you like: /template Weekly with sections Wins, Misses. {_WAITS}",
    "event": f"Say what and when: /event gym Friday at 3pm. {_WAITS}",
    "skill": f"Say the skill's name, a colon, then what it does: /skill Tidy: sort my notes into categories. {_WAITS}",
    "folder": f"Say the folder's name: /folder Errands. Folders are categories here. {_WAITS}",
    "clip": "Say the page's address: /clip https://example.com. The page is read only once you say so, with the web on in Settings.",
}
