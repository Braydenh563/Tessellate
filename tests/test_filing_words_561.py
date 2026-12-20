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


# --- 598: the note's shape before its topic words ---------------------------------------

GARDEN = "Tomatoes need staking, water the basil every second evening, compost bin needs turning"
RECEIPT = "GREENS GOLF SHOP 2 x sleeve balls 12.50 total 37.49 VISA"
BILL = "Paid 84.20 for the electricity bill, direct debit"
SHAPE_SEED = (
    ("Pasta with garlic and lemon, serves two for dinner", "Recipes"),
    ("Banana bread, bake 50 minutes, tomato sauce and basil on top", "Recipes"),
    ("Lemon chicken traybake with rice and tomatoes", "Recipes"),
    ("Golf lesson on Sunday, new putter and irons", "Hobbies"),
    ("Golf club membership renewal, tee times booked", "Hobbies"),
    ("Football boots and training on Tuesday", "Hobbies"),
    ("Fix the gutter and repaint the hallway", "Home"),
    ("Boiler service booked, replace the smoke alarm batteries", "Home"),
    ("Hang the shelves in the spare room", "Home"),
)


def test_note_shapes_are_read_from_amounts_dates_and_verbs() -> None:
    from tessellate.ai import note_shape

    assert note_shape.shape_of(RECEIPT)[0] == "Finance"
    assert note_shape.shape_of(BILL)[0] == "Finance"
    assert note_shape.shape_of(DINNER)[0] == "Events"
    assert note_shape.shape_of(GARDEN)[0] == "Gardening"
    assert note_shape.shape_of("Golf is a good walk spoiled") is None
    assert note_shape.shape_of("Pasta with garlic, serves two") is None


def test_a_garden_note_is_not_filed_as_a_recipe_and_a_garden_is_proposed(session) -> None:
    _seed(session, SHAPE_SEED)
    decision = lexical_filing.decide(session, GARDEN)
    assert decision.filed is None or decision.filed.name != "Recipes"
    assert decision.proposal is not None and decision.proposal.name == "Gardening"


def test_a_receipt_and_a_bill_offer_finance_when_no_category_holds_it(session) -> None:
    """Offered, not enforced: a garage invoice is a Car note as often as a Finance one (notes.json
    labels it Car), so the receipt shape adds the chip and leaves the ranking alone."""
    _seed(session, SHAPE_SEED)
    for text in (RECEIPT, BILL):
        decision = lexical_filing.decide(session, text)
        assert decision.proposal is not None and decision.proposal.name == "Finance", text


def test_an_event_is_not_filed_by_its_dinner(session) -> None:
    _seed(session, SHAPE_SEED)
    decision = lexical_filing.decide(session, DINNER)
    assert decision.filed is None or decision.filed.name != "Recipes"


def test_a_note_with_no_such_shape_files_as_before(session) -> None:
    _seed(session, SHAPE_SEED)
    decision = lexical_filing.decide(session, "Pasta with garlic and lemon, a lemon traybake for two")
    assert decision.filed is not None and decision.filed.name == "Recipes"
    assert decision.proposal is None


def test_a_shape_proposal_says_what_the_note_reads_as(session) -> None:
    _seed(session, SHAPE_SEED)
    why = lexical_filing.decide(session, GARDEN).proposal.why
    assert why.startswith("It reads like a garden job (") and "none of your categories" in why
    assert "Nothing you have fits" not in why
