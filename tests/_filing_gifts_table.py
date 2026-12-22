"""Short everyday notes, and the notebooks they land in, for measuring the no-model filer (tests/test_filing_gifts.py).

`TABLE` is `(note, where the person would put it)`; `NEW` what a sensible new category could be called when
nothing they have fits (an empty notebook)."""

from __future__ import annotations

from tessellate.ai import lexical_filing
from tessellate.entry import manager

_FEW = {
    "Home": ("Fix the leaking tap in the bathroom", "Water the plants on the balcony", "Bins go out on Tuesday night", "Boiler service booked for the flat"),
    "Work": ("Sprint planning moved to Thursday", "Send the quarterly report to the client", "Standup notes: the API review is blocked", "Book a meeting room for the workshop"),
    "Family": ("Mum's birthday lunch at the pub", "Jayden has swimming on Saturdays", "Call grandma about the weekend visit", "Gene's school play is on Wednesday"),
    "Shopping": ("Buy oat milk, eggs and bread", "Order printer ink online", "New trainers are in the sale, size ten", "Shopping list: bin bags, washing powder"),
    "Ideas": ("App idea: a habit tracker with streaks", "Podcast idea about old maps", "Story concept: a lighthouse keeper", "Newsletter idea: one experiment a month"),
}
#: The same, with Christmas and the children already written about under Family.
_FESTIVE = {**_FEW, "Family": (*_FEW["Family"], "Christmas dinner at ours this year, Gene and Jayden are coming", "Jayden wants a lego set, Gene wants art things for christmas")}

NOTEBOOKS = {"empty": {}, "few": _FEW, "festive": _FESTIVE}

_GIFT = ("Shopping", "Family", "Gifts")
_SHOP = ("Shopping", "Home")

TABLE = (
    ("I still need to buy Gene and Jayden a christmas present.", _GIFT),
    ("Get a birthday present for Jayden", _GIFT),
    ("Wrapping paper and cards for christmas", _GIFT),
    ("Gene wants a telescope for her birthday", _GIFT),
    ("Buy stocking fillers", _GIFT),
    ("Order the turkey for christmas", ("Shopping", "Food", "Family")),
    ("Pick up milk and bananas", _SHOP),
    ("Need new batteries and light bulbs", _SHOP),
    ("Buy a new kettle", _SHOP),
    ("Return the jumper to the shop", ("Shopping",)),
    ("Get dog food", _SHOP),
    ("Fix the fence panel in the garden", ("Home",)),
    ("Hoover the stairs and clean the oven", ("Home",)),
    ("Paint the spare room", ("Home",)),
    ("The radiator in the hall is cold", ("Home",)),
    ("Pay the council tax", ("Home", "Money", "Bills", "Finance")),
    ("Electricity bill is due Friday", ("Home", "Money", "Bills", "Finance")),
    ("Transfer 50 to savings", ("Money", "Finance")),
    ("Dentist appointment on Monday", ("Health",)),
    ("Book a doctor's appointment about my knee", ("Health",)),
    ("Take the vitamins with breakfast", ("Health",)),
    ("Ran 5k in 30 minutes", ("Health", "Fitness")),
    ("Pick up the prescription from the chemist", ("Health",)),
    ("Email the client the revised quote", ("Work",)),
    ("Finish the slides for Monday's meeting", ("Work",)),
    ("Ask Sam to review the pull request", ("Work",)),
    ("Annual leave request for August", ("Work",)),
    ("Ring Mum on Sunday", ("Family", "People")),
    ("Jayden's parents evening is at six", ("Family", "School")),
    ("Gene lost her first tooth today", ("Family",)),
    ("Take the kids to the zoo at half term", ("Family",)),
    ("Lunch with Priya next week", ("Family", "People", "Work")),
    ("An app that reminds you to water plants", ("Ideas",)),
    ("What if the newsletter had a puzzle section", ("Ideas",)),
    ("Story about a clock that runs backwards", ("Ideas",)),
    ("Holiday to Lisbon in May, look at flights", ("Travel",)),
    ("Renew the passport", ("Travel", "Home")),
    ("Read the new Ishiguro book", ("Reading", "Books", "Hobbies")),
    ("Practise guitar scales", ("Hobbies", "Music")),
    ("Try the lentil soup recipe", ("Recipes", "Cooking", "Food")),
    ("Blue paint sample looked better than the green", ("Home",)),
    ("Remember the thing from earlier", ()),
    ("Call them back", ()),
    ("Secret santa at the office, budget is ten pounds", ("Work", "Shopping", "Gifts")),
)


def seed(session, book: str) -> None:
    for category, notes in NOTEBOOKS[book].items():
        for text in notes:
            manager.create_entry(session, text, category_name=category)
    session.commit()


def outcome(session, text: str, wanted: tuple[str, ...]) -> tuple[str, str]:
    """`(how it went, what was said)`: filed rightly or wrongly, offered (the right one is among the chips) or
    offered_wrong, or left with nothing to press."""
    call = lexical_filing.filing_call(session, text)
    if call.category:
        return ("right" if call.category in wanted else "wrong"), call.category
    offered = [name for name, _why in call.choices[:2]]
    if call.proposal is not None:
        offered.append(call.proposal.name)
    if not offered:
        return "left", ""
    return ("offered" if set(offered) & set(wanted) else "offered_wrong"), ", ".join(offered)
