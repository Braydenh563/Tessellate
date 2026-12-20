"""A fact edit is an act on the note line that states the fact (L-chat-945).

"change my handicap to 22", "update the wifi password to fig-kettle-9": the reader takes the fact's name and the
new value; the planner finds the line that says "<fact> is <value>" and hands `parity_acts` the one sentence to swap
(the card shows the old line and the new, Confirm, Undo). When no line states the fact the card offers to save it as a
new note. The reader sits after every named-object act in `commands._read_folded`, so a reminder, goal, tag or theme
keeps its own reader; `parity_acts.plan` finishes the card.
"""

from __future__ import annotations

import re

from sqlalchemy import select

_LEAD = r"^(?:(?:please|pls|can you|could you|would you)\s+)*"
_FACT = re.compile(rf"{_LEAD}(?:change|update|set|correct|fix)\s+(?:my|our|the)\s+(?P<what>[^:]+?)\s+(?:to|as)\s+(?P<new>.+)$", re.I | re.S)
#: Words that name something other than a fact: another act's object (reminder, tag, theme) or the person's own name.
_NOT_FACT = frozenset({
    "reminder", "reminders", "goal", "goals", "note", "notes", "entry", "entries", "document", "doc", "tag", "tags", "category", "categories", "folder", "theme", "settings", "setting",
    "name", "title", "heading", "persona", "voice", "model", "language", "font", "view", "tab", "page", "task", "tasks", "list", "text", "time", "date", "step", "steps", "map", "board", "chat",
    "skill", "template", "diagram", "table", "colour", "color", "zoom", "layout", "sidebar", "lock", "pin", "avatar", "photo", "picture", "icon", "reminder's",
})
_STOP = frozenset({"a", "an", "the", "my", "our", "of", "current"})
_IS = r"(?:is|are|was|were|=|:)"


def read(text: str) -> dict | None:
    """"change my handicap to 22" as the edit of the line that says the handicap; None when the object is another act's."""
    found = _FACT.match(" ".join(text.split()).rstrip(" .!"))
    if not found:
        return None
    what = [w for w in re.findall(r"[\w'-]+", found.group("what").lower()) if w not in _STOP]
    new = found.group("new").strip().strip("\"'“”‘’").strip()
    if not what or len(what) > 4 or not new or len(new) > 120 or _NOT_FACT & set(what) or what == ["password"]:
        return None
    return {"intent": "edit_text", "single": True, "fact": " ".join(what), "new_value": new}


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _statement(line: str, words: list[str]) -> re.Match | None:
    """The "<fact words> is <value>" run in `line`, the words in order, anything between them and the verb."""
    gap = r"[^.\n]{0,40}?"
    body = (r"\b" + gap + r"\b").join(re.escape(_stem(w)) + r"\w*" for w in words)
    return re.search(rf"(?P<stmt>{body}\W+(?:\w+\W+){{0,3}}?{_IS}\s+)(?P<val>[^\n]+)", line, re.I)


def locate(session, parsed: dict) -> tuple | None:  # noqa: ANN001
    """(note, the sentence as written, the sentence with the new value) for the first visible note line that states the fact."""
    from tessellate.core.database import Entry

    words = parsed["fact"].split()
    new = parsed["new_value"]
    rows = session.scalars(select(Entry).where(Entry.is_deleted.is_not(True), Entry.is_private.is_not(True), Entry.is_board.is_not(True)).order_by(Entry.id.desc()))
    for entry in rows:
        for line in (entry.content or "").splitlines():
            if not (hit := _statement(line, words)):
                continue
            tokens = re.split(r"(?<=\S)\s+", hit.group("val").strip())
            take = max(1, len(new.split()))
            kept = " ".join(tokens[:take]).rstrip(".,;!?") if len(tokens) > take else hit.group("val").strip().rstrip(".,;!?")
            old = (hit.group("stmt") + kept).strip().lstrip("-*+ ").strip()
            if old and kept and kept != new:
                return entry, old, f"{hit.group('stmt').strip().lstrip('-*+ ').strip()} {new}"
    return None


def plan(session, parsed: dict, find_replace, helpers: dict) -> dict:  # noqa: ANN001
    """The card for a fact edit: swap the stating sentence, or offer to save the fact as a new note."""
    if (spot := locate(session, parsed)) is not None:
        entry, old, now = spot
        ok, skipped = helpers["split_allowed"]([entry])
        if not ok:
            return {"line": helpers["summarise_done"]([], skipped)}
        return find_replace(entry, {"find": old, "replace_with": now}, helpers, skipped, helpers["item"](entry))
    content = f"{parsed['fact'].capitalize()}: {parsed['new_value']}"
    label = f"Save “{helpers['clip'](content, 60)}” as a new note"
    steps = [{"name": "create_note", "arguments": {"content": content}}]
    return {"line": f"No note says what your {parsed['fact']} is now. " + helpers["confirm"](label), "card": helpers["card"](label, steps)}
