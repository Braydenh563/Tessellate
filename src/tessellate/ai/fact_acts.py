"""Change a fact a note states, from Chat, with or without a model (L-chat-945): "change my handicap to 22",
"update the wifi password to fig-kettle-9".

The reader takes "change or update X to Y" when no earlier act owns the sentence. The planner finds the note line
that states X (the slot words, then a value), and draws the card that waits for Confirm: the old line, the new
line, the note's own `edit_note` step (its Undo puts the whole text back). When no line states X, the card saves
"X: Y" as a new note instead, so the words are never lost to a search.
"""

from __future__ import annotations

import re

from sqlalchemy import select

from tessellate.core.lazyre import lazy_compile

INTENTS = frozenset({"fact_edit"})

_LEAD = r"^(?:(?:please|pls|can you|could you|would you)\s+)*"
_Q = "[“\"']?"
_READ = lazy_compile(
    rf"{_LEAD}(?:change|update|set|correct|fix|make)\s+(?:my |the |our )?(?P<slot>[\w' -]{{2,50}}?)\s+(?:to|as|=)\s+{_Q}(?P<value>[^\n]{{1,160}}?){_Q}\W*$", re.I)
#: A slot that names an object, not a fact: those have their own acts, or none that a line edit could serve.
_NOT_FACTS = frozenset({"note", "notes", "document", "doc", "goal", "reminder", "tag", "category", "theme", "persona", "setting", "settings", "title", "name", "board", "map", "tab", "it", "this", "that", "them", "everything"})
_STOP = frozenset({"my", "the", "our", "a", "an"})
_SEPARATOR = lazy_compile(r"(?P<sep>\s*(?::|=|-|–|\bis now\b|\bis\b|\bare\b|\bwas\b|\bwill be\b)?\s*)(?P<value>\S.*)$", re.I)


def read(text: str) -> dict | None:
    """The fact edit `text` is, or None."""
    found = _READ.match(" ".join((text or "").split()))
    if not found:
        return None
    slot = " ".join(w for w in found.group("slot").lower().split() if w not in _STOP)
    value = found.group("value").strip()
    if not slot or not value or set(slot.split()) & _NOT_FACTS or len(slot.split()) > 5:
        return None
    return {"intent": "fact_edit", "slot": slot, "value": value}


def _stated(line: str, words: list[str]) -> tuple[int, str, str] | None:
    """(where the value starts, the separator before it, the old value) when `line` states the slot, else None."""
    pattern = r"\b" + r"\W+(?:\w+\W+){0,2}?".join(re.escape(w) for w in words)
    hit = re.search(pattern, line, re.I)
    if not hit:
        return None
    rest = _SEPARATOR.match(line[hit.end():])
    if not rest or not re.search(r"\w", rest.group("value")):
        return None
    return hit.end() + rest.start("value"), rest.group("sep"), rest.group("value")


def _lines(session, words: list[str]) -> list[tuple]:  # noqa: ANN001
    from tessellate.core.database import Entry

    found = []
    for entry in session.scalars(select(Entry).where(Entry.is_deleted.is_(False), Entry.is_private.is_(False)).order_by(Entry.updated_at.desc())):
        heading = {w.casefold() for w in re.findall(r"\w+", next((ln for ln in (entry.content or "").split("\n") if ln.strip()), ""))}
        #: "the boiler pressure" in a note titled "Boiler" is its line "Pressure 1.5 bar": the title says the leading words.
        asked = [words, *(words[k:] for k in range(1, len(words)) if {w.casefold() for w in words[:k]} <= heading)]
        for number, line in enumerate((entry.content or "").split("\n")):
            if any((hit := _stated(line, ask)) for ask in asked):
                found.append((entry, number, line, hit))
                break
    return found


def plan(session, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    """The line and card for `fact_edit`. `c` is `commands`' lending."""
    from tessellate.api.edit_conflicts import content_hash

    slot, value, clip = parsed["slot"], parsed["value"], c["clip"]
    found = _lines(session, slot.split())
    if not found:
        text = f"{slot[:1].upper()}{slot[1:]}: {value}"
        label = f"No note states your {slot}. Save “{clip(text, 60)}” as a new note"
        return {"line": c["confirm"](label), "card": c["card"](label, [{"name": "create_note", "arguments": {"content": text}}], [], [])}
    if len(found) > 1:
        titles = ", ".join(f"“{clip(c['item'](e), 40)}”" for e, *_ in found[:3])
        return {"line": f"Your {slot} is stated in {len(found)} notes ({titles}). Say which one, for example: change {slot} to {clip(value, 30)} in the {clip(c['item'](found[0][0]), 30)} note."}
    entry, number, line, (start, _sep, old) = found[0]
    if old.strip().rstrip(".").casefold() == value.rstrip(".").casefold():
        return {"line": f"“{clip(c['item'](entry), 40)}” already says your {slot} is {clip(value, 40)}."}
    tail = "." if old.rstrip().endswith(".") and not value.endswith(".") else ""
    new_line = f"{line[:start]}{value}{tail}"
    lines = (entry.content or "").split("\n")
    lines[number] = new_line
    title = c["item"](entry)
    label = f"Change your {slot} to {clip(value, 40)} in “{clip(title, 40)}”"
    steps = [{"name": "edit_note", "arguments": {"note_id": entry.id, "content": "\n".join(lines), "base_hash": content_hash(entry.content)}}]
    return {"line": c["confirm"](label), "card": c["card"](label, steps, [], [title, f"Was: {clip(' '.join(line.split()), 120)}", f"Now: {clip(' '.join(new_line.split()), 120)}"])}
