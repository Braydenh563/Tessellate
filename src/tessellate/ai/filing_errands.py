"""Gifts, shopping and people: what a note is for, read before the vote (owner, 2026-12-22).

"I still need to buy Nell and Rowan a christmas present" shares no word with most notebooks, and the
topic list read "christmas" and proposed "Festivals Holidays & Celebrations". A present to get, or a
thing to buy, is filed in the category the notebook keeps for it; where it keeps none, "Gifts" or
"Shopping" is proposed, never made (`lexical_filing.decide`). A note that opens with a person and a
fact about them, or heads itself a shopping list, is for that too: its topic words are the things the
person likes or the things to buy (L-general-6701, L-general-8514).
"""

from __future__ import annotations

import re

from tessellate.ai import taxonomy
from tessellate.ai.filing_decision import Decision, Proposal

#: A present to get. "Present the findings" and "at present" are neither.
_GIFT = re.compile(
    r"\b(?:presents\b|gifts?\b|stocking fillers?\b|wrapping paper\b|secret santa\b|present (?:for|from)\b"
    r"|(?:a|an|the|my|our|her|his|their) (?:\w+ ){0,2}present\b"
    r"|wants\b[^.!?\n]{0,60}\bfor (?:her|his|their|my|[A-Z]\w+['’]s) (?:birthday|christmas)\b)",
    re.I,
)
#: A thing to buy, said first. "Pick up" and "get" are left out: a prescription, the car, the kids.
_BUY = re.compile(
    r"^\W*(?:(?:i )?(?:still )?(?:need|have|must|want|got) to |remember to )?(?:buy\b|order (?:the|a|an|some|more)\b)"
    r"|^\W*need (?:new|more|some)\b",
    re.I,
)
#: Fetching something: may be a shop, so it only proposes, where nothing else did.
_FETCH = re.compile(
    r"^\W*(?:(?:i )?(?:still )?(?:need|have|must|want|got) to |remember to )?"
    r"(?:(?:get|grab|pick up) (?!(?:back|up|in|on|to|out|off|over|ready|rid|better)\b)|return .{0,40}to the shop\b)",
    re.I,
)
#: A note that says what it is at its head.
_LIST = re.compile(r"^\W*(?:shopping(?: list)?|grocery list|groceries)\b[^\S\n]*(?:[:\-–—]|\n|$)", re.I)
#: A person first, then a fact about them. The name keeps its capital; "Python likes" is told apart by the topic list.
_PERSON = re.compile(
    r"^\W*([A-Z][a-z]+)(?:['’]s (?:birthday|favou?rite)\b"
    r"| (?:(?:really )?(?:likes|loves|hates|prefers)|is allergic|can['’]t eat|doesn['’]t eat)\b)"
)
_NOT_NAMES = frozenset("It This That He She They Everyone Everybody Nobody Someone Who What Which Work".split())
#: Which category names keep each, best first (`filing_first.HOMES`).
HOMES = {
    "gift": ("gifts", "presents", "gift ideas", "present ideas"), "errand": ("shopping", "shopping list", "errands"),
    "person": ("family & friends", "people", "family", "friends", "relationships", "contacts"),
}
NEW = {"gift": "Gifts", "errand": "Shopping", "person": "Family & friends"}
#: What the offer says the note reads like (`Proposal.why`).
_READS_AS = {"gift": "a present to get", "errand": "a shopping note", "person": "a note about a person"}


def person_of(text: str) -> str | None:
    """The person a note opens with and says a fact about, else None."""
    found = _PERSON.match(text)
    name = found.group(1) if found else None
    return None if name is None or name in _NOT_NAMES or taxonomy.topic_hits(name) else name


def reading(text: str) -> tuple[str, str] | None:
    """("gift", "errand" or "person", the word that said so), else None."""
    gift = _GIFT.search(text)
    if gift:
        return "gift", gift.group(0).split()[-1].lower()
    if _LIST.search(text):
        return "errand", "shopping"
    if _BUY.search(text):
        return "errand", "buy"
    name = person_of(text)
    return ("person", name) if name else None


def propose(decision: Decision, content: str, names) -> Decision:  # noqa: ANN001
    """"Gifts", "Shopping" or "Family & friends" as the new category where nothing filed it and the
    notebook keeps none, ahead of the topic list's own guess."""
    text = content.strip()
    found = reading(text)
    if found is None and decision.proposal is None and not decision.ranked and _FETCH.search(text):
        found = ("errand", "buy")
    if found is None or decision.filed is not None or decision.held:
        return decision
    kind, phrase = found
    #: A shopping category holds a thing to buy; a present still has no home of its own there.
    if {name.casefold() for name in names} & set(HOMES[kind]):
        return decision
    decision.proposal = Proposal(name=NEW[kind], phrases=[phrase], sensitive=False, shape=_READS_AS[kind])
    return decision
