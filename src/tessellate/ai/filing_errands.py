"""Gifts and shopping: what a note is for, read before the vote (owner, 2026-12-22).

"I still need to buy Gene and Jayden a christmas present" shares no word with most notebooks, and the
topic list read "christmas" and proposed "Festivals Holidays & Celebrations". A present to get, or a
thing to buy, is filed in the category the notebook keeps for it; where it keeps none, "Gifts" or
"Shopping" is proposed, never made (`lexical_filing.decide`).
"""

from __future__ import annotations

import re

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
#: Which category names keep each, best first (`filing_first.HOMES`).
HOMES = {"gift": ("gifts", "presents", "gift ideas", "present ideas"), "errand": ("shopping", "shopping list", "errands")}
_NEW = {"gift": "Gifts", "errand": "Shopping"}


def kind_of(text: str) -> str | None:
    """"gift", "errand" or None."""
    if _GIFT.search(text):
        return "gift"
    return "errand" if _BUY.search(text) else None


def propose(decision: Decision, content: str, names) -> Decision:  # noqa: ANN001
    """"Gifts" or "Shopping" as the new category where nothing filed it and the notebook keeps none,
    ahead of the topic list's own guess."""
    text = content.strip()
    kind = kind_of(text) or ("errand" if decision.proposal is None and not decision.ranked and _FETCH.search(text) else None)
    if kind is None or decision.filed is not None or decision.held:
        return decision
    kept = {name.casefold() for name in names}
    #: A shopping category holds a thing to buy; a present still has no home of its own there.
    if kept & set(HOMES[kind]):
        return decision
    found = (_GIFT.search(text) if kind == "gift" else _BUY.search(text) or _FETCH.search(text))
    phrase = found.group(0).split()[-1].lower() if kind == "gift" else "buy"
    decision.proposal = Proposal(name=_NEW[kind], phrases=[phrase], sensitive=False)
    return decision
