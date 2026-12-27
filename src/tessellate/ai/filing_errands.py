"""Gifts, shopping and people: what a note is for, read before the vote (owner, 2026-12-22).

"I still need to buy Nell and Rowan a christmas present" shares no word with most notebooks, and the
topic list read "christmas" and proposed "Festivals Holidays & Celebrations". A present to get, or a
thing to buy, is filed in the category the notebook keeps for it; where it keeps none, "Gifts" or
"Shopping" is proposed, never made (`lexical_filing.decide`).

A shopping list and a note about a person are read the same way (L-general-8514, 6701): their items and
what the person likes are not their subject, so a topic word in them proposed "Relationships" for a list
of groceries and "Art & Cooking" for a friend's birthday. They take "Shopping" or "People".
"""

from __future__ import annotations

import re

from tessellate.ai.filing_decision import Decision, Proposal
from tessellate.ai.recognise_units import kitchen_measures
from tessellate.entry import people_names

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
#: A note headed as a list to shop from: its first line says so, then a colon or nothing.
_LIST = re.compile(
    r"^\W*(?:#{1,6}[ \t]*)?(?:(?:(?:weekly|big|food)[ \t]+)?(?:shopping|grocery|groceries)(?:[ \t]+(?:list|run))?|to buy|buy)[ \t]*(?::|\n|$)",
    re.I,
)
#: What people write down to buy, by the last word of the item ("oat milk", "bin bags"). Everyday things only: a list
#: with none of them may be anything.
_STAPLES = frozenset(
    "milk bread egg eggs butter cheese yoghurt yogurt cream bananas banana apples oranges lemons grapes berries strawberries"
    " potatoes tomatoes onions onion garlic carrots peppers mushrooms salad lettuce spinach broccoli cucumber avocado avocados"
    " chicken bacon ham mince sausages fish salmon tuna pasta rice cereal oats flour sugar salt coffee tea teabags juice"
    " water wine beer crisps biscuits chocolate wraps bagels rolls beans soup oil vinegar ketchup mayo houmous hummus"
    " roll towels tissues nappies wipes soap shampoo toothpaste detergent powder liquid tablets bags batteries foil bulbs".split()
)
_ITEMS = re.compile(r"[,;\n]|\s(?:and|&)\s")
#: A name, then something that is true of a person: theirs, or what they like.
_ABOUT = re.compile(
    r"^\W*(?:#{1,6}[ \t]*[A-Z][a-z]+\s+)?(?P<name>[A-Z][a-z]+)(?: [A-Z][a-z]+)?"
    #: "Boiler's number" is a thing's; only a birthday or a new address says a person, or family ("Mum's phone").
    r"(?:['’]s (?P<theirs>birthday|new address|phone|number|email|address)\b"
    r"| (?P<does>likes|loves|hates|prefers|is allergic|is vegetarian|is vegan)\b)",
)
#: Which category names keep each, best first (`filing_first.HOMES`).
HOMES = {
    "gift": ("gifts", "presents", "gift ideas", "present ideas"),
    "errand": ("shopping", "shopping list", "errands"),
    "person": ("people", "contacts", "friends", "family", "relationships"),
}
_NEW = {"gift": "Gifts", "errand": "Shopping", "person": "People"}


def is_list(text: str) -> bool:
    return _LIST.match(text) is not None or bool(_bare_list(text))


def _bare_list(text: str) -> str:
    """The first thing to buy of a note that is nothing but such things ("Milk, eggs, bread"), or "". The topic list read
    them as Cooking; amounts to cook with ("200g flour, 2 eggs") are a recipe's, and stay so."""
    items = [item.strip(" \t-*.[]").lower() for item in _ITEMS.split(text) if item.strip(" \t-*.[]")]
    if len(items) < 3 or kitchen_measures(text) or any(len(item.split()) > 3 for item in items):
        return ""
    known = [item for item in items if item.split()[-1] in _STAPLES]
    return known[0] if len(known) >= 2 and 2 * len(known) >= len(items) else ""


def _about(text: str) -> re.Match | None:
    """The words that make `text` a note about one person, or None. An ordinary word ("Boiler") is no name."""
    found = _ABOUT.match(text)
    if found is None or people_names.kind_of(found["name"]) == "word" or found["name"].lower() in _NOBODY:
        return None
    if found["theirs"] in ("phone", "number", "email", "address") and people_names.kind_of(found["name"]) != "family":
        return None
    return found


_NOBODY = frozenset("everyone everybody someone somebody nobody anyone anybody she he they it this that".split())


def kind_of(text: str) -> str | None:
    """"errand", "gift", "person" or None. A list is a list whatever is on it."""
    if is_list(text):
        return "errand"
    if _GIFT.search(text):
        return "gift"
    if _BUY.search(text):
        return "errand"
    return "person" if _about(text) else None


def _said(kind: str, text: str) -> str:
    """The words that made it that kind, for the offer's line."""
    if kind == "gift":
        return _GIFT.search(text).group(0).split()[-1].lower()
    if kind == "person":
        found = _about(text)
        return f"{found['name']} {found['theirs'] or found['does']}" if found["does"] else f"{found['name']}'s {found['theirs']}"
    if bare := _bare_list(text):
        return bare
    return "shopping" if is_list(text) else "buy"


def propose(decision: Decision, content: str, names) -> Decision:  # noqa: ANN001
    """"Gifts", "Shopping" or "People" as the new category where nothing filed it and the notebook keeps none,
    ahead of the topic list's own guess; where it keeps one, the topic list proposes nothing."""
    text = content.strip()
    kind = kind_of(text) or ("errand" if decision.proposal is None and not decision.ranked and _FETCH.search(text) else None)
    if kind is None or decision.filed is not None or decision.held:
        return decision
    #: A shopping category holds a thing to buy; a present still has no home of its own there.
    if {name.casefold() for name in names} & set(HOMES[kind]):
        if kind != "gift":
            decision.proposal = None
        return decision
    decision.proposal = Proposal(name=_NEW[kind], phrases=[_said(kind, text)], sensitive=False)
    return decision
