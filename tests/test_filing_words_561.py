"""The words filer, slice 4 of L-general-561 (L-general-597, 598, 611, 606): what a note's
neighbours teach it, in the order the rows were built."""

from __future__ import annotations

from tessellate.ai import lexical_filing
from tessellate.core.database import Entry
from tessellate.entry import manager

DINNER = "Dinner with Alex and Jo on Saturday 9 January at 7pm"
COOK = (
    "Pasta with garlic and lemon, serves two for dinner",
    "Banana bread, bake 50 minutes, dinner dessert",
    "Lemon chicken traybake for dinner with rice",
)
EVENTS = (
    "Birthday party for Sam on Saturday 12 March at 6pm",
    "Drinks with Priya and Tom on Friday 4 June at 8pm",
    "Wedding of Ana and Luis on Sunday 2 August at 3pm",
)


def _seed(session, rows, by_hand=False):
    for text, category in rows:
        entry = manager.create_entry(session, text, category_name=category)
        entry.user_filed = by_hand
    session.commit()


def _score(session, text, exclude=None):
    decision = lexical_filing.decide(session, text, exclude_entry_id=exclude)
    return {c.name: c.score for c in decision.ranked}


# --- 597: a wrong automatic filing is not evidence ------------------------------------


def test_an_auto_filed_copy_of_the_note_does_not_vote_for_its_own_category(session) -> None:
    _seed(session, [(t, "Recipes") for t in COOK] + [(t, "Events") for t in EVENTS])
    before = _score(session, DINNER)
    #: The same text, filed into Recipes by the filer and never confirmed.
    wrong = manager.create_entry(session, DINNER, category_name="Recipes")
    session.commit()
    #: It may only lower scores (one more note holding the words makes them commoner), never raise one.
    assert _score(session, DINNER)["Recipes"] <= before["Recipes"], "an unconfirmed twin voted"
    wrong.user_filed = True  # the person accepted it: now it is evidence
    session.commit()
    lexical_filing.forget_corpus()
    assert _score(session, DINNER)["Recipes"] > before["Recipes"]


def test_an_unconfirmed_note_votes_for_less_than_a_confirmed_one(session) -> None:
    _seed(session, [(t, "Recipes") for t in COOK] + [(t, "Events") for t in EVENTS])
    auto = _score(session, "Roast dinner with garlic and lemon")["Recipes"]
    for entry in session.query(Entry).filter(Entry.content.in_(COOK)):
        entry.user_filed = True
    session.commit()
    lexical_filing.forget_corpus()
    assert _score(session, "Roast dinner with garlic and lemon")["Recipes"] > auto
