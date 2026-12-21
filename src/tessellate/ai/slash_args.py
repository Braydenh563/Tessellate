"""What each slash command takes after its name (L-chat-854): the chips the
chat "/" popup offers once a command is chosen, and the line that says how
the command will read what is typed.

A leaf beside `slash.py`, not part of it: `slash.py` says what a command *does*,
this says what to *put after it*. A command with no entry here takes nothing
to choose from, so the popup shows no chips for it. `GET /chat/commands/args`
serves `arguments`; the tags and categories for `/count` are the person's own.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

# name -> what follows it. `empty` is how a bare command reads; `reading` is how
# one with words reads, `{arg}` standing for what was typed.
ARGS: dict[str, dict] = {
    "made": {
        "kind": "day",
        "chips": ["today", "yesterday", "this week", "last week", "last month"],
        "empty": "Say a day or a span, like yesterday or last week.",
        "reading": "Notes made {arg}.",
    },
    "recent": {
        "kind": "number",
        "chips": ["3", "5", "10", "20"],
        "empty": "The newest notes. Add a number to choose how many.",
        "reading": "The {arg} newest notes.",
    },
    "oldest": {
        "kind": "number",
        "chips": ["3", "5", "10"],
        "empty": "The oldest notes. Add a number to choose how many.",
        "reading": "The {arg} oldest notes.",
    },
    "tools": {
        "kind": "number",
        "chips": ["5", "10"],
        "empty": "The tools used most. Add a number to choose how many.",
        "reading": "The {arg} tools used most.",
    },
    "due": {
        "kind": "span",
        "chips": ["week"],
        "empty": "Reminders that are due. Add week to see the next seven days.",
        "reading": "Reminders due {arg}.",
    },
    # L-chat-1110: a stepped guide (which kinds, which period, which word) that
    # fills the command line as it goes; slash_list.py reads what it writes.
    "list": {
        "kind": "steps",
        "chips": [],
        "empty": "Tick the kinds to list, then narrow by when and by a word if you like.",
        "reading": "Lists {arg}.",
        "steps": [
            {"ask": "Which kinds?", "multi": True, "chips": ["notes", "documents", "boards", "mind maps", "reminders", "files", "meetings"]},
            {"ask": "Changed when?", "lead": "edited", "chips": ["today", "yesterday", "this week", "last week", "last month"], "skip": "Any time"},
            {"ask": "Holding which word?", "lead": "with", "free": True, "chips": [], "skip": "Any word"},
        ],
    },
    "count": {
        "kind": "tag",
        "chips": [],
        "empty": "Pick a tag or a category, or type a word, to count its notes.",
        "reading": "How many notes carry {arg}, as a tag, a category or a word.",
    },
}

TAGS_SHOWN = 6
CATEGORIES_SHOWN = 4


def arguments(session: Session) -> dict[str, dict]:
    """`ARGS` with `/count`'s chips filled from this notebook: its most used
    tags, then its categories. Each chip is `{"value", "hint"}`."""
    from tessellate.ai import slash_more

    out = {name: {**spec, "chips": [{"value": v, "hint": ""} for v in spec["chips"]]} for name, spec in ARGS.items()}
    tags = [{"value": tag, "hint": "tag"} for tag, _ in slash_more.tag_counts(session).most_common(TAGS_SHOWN)]
    categories, _ = slash_more.category_counts(session)
    named = [{"value": name, "hint": "category"} for name, _ in categories[:CATEGORIES_SHOWN]]
    out["count"]["chips"] = tags + named
    return out
