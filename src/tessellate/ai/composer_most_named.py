""""Who do I mention most": the people the notes name, counted by note (L-chat-470).

A leaf: it reads names from `composer_names` and counts with `realise`, so the
digest can ask it first without closing an import cycle.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_aliases, composer_names, realise

_ASKED = re.compile(r"^\s*who (?:do|did) (?:i|we) (?:mention|write about|talk about|name) (?:the )?most(?: often)?\s*\??\s*$", re.I)
_NOT_PEOPLE = frozenset(
    "january february march april may june july august september october november december "
    "monday tuesday wednesday thursday friday saturday sunday".split()
)


_DOES = "said|says|asked|asks|wants|wanted|mentioned|likes|liked|is|was|thinks|thought|needs|needed|climbs|works|prefers|loves|sent|told|called|agreed|moved|moving|birthday|number"


#: Three-letter words that open a sentence and are followed by a verb, never a person.
_NOT_SHORT = frozenset("she you the and but who why how his her its our was has had did can may now then".split())


def _short_names(notes: list[dict]) -> set[str]:
    """Three-letter names ("Raj", "Tom") that `names_of` leaves out: written with a capital and never without."""
    text = "\n".join(str(n.get("content") or "") for n in notes)
    lower = set(re.findall(r"\b[a-z]{3}\b", text))
    return {w.lower() for w in re.findall(r"\b[A-Z][a-z]{2}\b", text)} - lower - _NOT_SHORT


def _count(found: dict[str, list[dict]], name: str, held: list[dict]) -> None:
    """Gen and Genevieve are one person, counted under their own name; a note that says both counts once."""
    own = found.setdefault(composer_aliases.known_as(name)[0].lower(), [])
    own += [n for n in held if n not in own]


def _people(notes: list[dict]) -> dict[str, list[dict]]:
    """Each single-word name the notes write with a capital, by the notes that hold it; a title is not a person."""
    titles = {str(n.get("title") or "").strip().lower() for n in notes}
    found: dict[str, list[dict]] = {}
    for name in composer_names.names_of(notes) | _short_names(notes):
        if not name.isalpha() or name in _NOT_PEOPLE or name in titles or len(name) < 3:
            continue
        said = re.compile(rf"\b{re.escape(name)}\b", re.I)
        held = [n for n in notes if said.search(str(n.get("content") or ""))]
        #: A person does or is told things: "Dana asked", "with Dana", "Raj is blocked", never "Kyoto:" or "Hall B".
        acts = re.compile(rf"(?:\b(?:with|call|called|met|ask|asked|tell|told)\s+{re.escape(name)}\b)|(?:\b{re.escape(name)}(?:'s|:)?\s+(?:{_DOES})\b)", re.I)
        if held and any(acts.search(str(n.get("content") or "")) for n in held):
            _count(found, name, held)
    return found


def asks(question: str) -> bool:
    return bool(_ASKED.match(question or ""))


def answer(question: str, notes: list[dict]) -> tuple[str, int | None] | None:
    """(the sentence, the lead note's id) for "who do I mention most", or None."""
    if not asks(question):
        return None
    people = sorted(_people(notes).items(), key=lambda kv: (-len(kv[1]), kv[0]))
    if not people:
        return "Your notes name no one I could count.", None
    top = len(people[0][1])
    first = [name.title() for name, held in people if len(held) == top]
    lead = f"{realise.join_items(first)} {'comes' if len(first) == 1 else 'come'} up most, in {realise.count_word(top)} {'note' if top == 1 else 'notes'}{'' if len(first) == 1 else ' each'}."
    rest = [name.title() for name, held in people if len(held) < top][:3]
    tail = f" Then {realise.join_items(rest)}." if rest else ""
    return lead + tail, people[0][1][0].get("id")
