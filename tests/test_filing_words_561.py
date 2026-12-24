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


def test_a_bill_is_not_filed_by_what_it_paid_for_but_a_receipt_still_is(session) -> None:
    """L-general-961: 'paid for the electricity bill' is a Finance note, not a Home one; a till
    receipt or invoice keeps its items (the garage invoice is a Car note in notes.json)."""
    _seed(session, SHAPE_SEED)
    bill = lexical_filing.decide(session, BILL)
    assert bill.filed is None and bill.proposal.name == "Finance"
    receipt = lexical_filing.decide(session, RECEIPT)
    assert receipt.proposal is not None and receipt.proposal.name == "Finance"
    _seed(session, [("Paid 61.00 for the phone bill, direct debit", "Finance"), ("Tax return, paid 120.00 to the accountant", "Finance"), ("Savings account interest paid, bank statement", "Finance")])
    lexical_filing.forget_corpus()
    held = lexical_filing.decide(session, BILL)
    #: Finance is a sensitive subject, so it is offered at the top, not filed outright.
    assert held.ranked[0].name == "Finance"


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


# --- 611: one odd move does not re-teach a topic ---------------------------------------

GOLF = "Tee time Saturday, hit balls at the driving range, golf"
HOBBY_NOTES = (
    "Golf lesson with the pro, swing tempo", "Golf club fitting for new irons", "Watercolour painting of the harbour at dusk",
    "Chess opening practice, the Sicilian", "Knitting a scarf, two skeins left", "Pottery class, glaze the bowls", "Birdwatching at the marsh, a heron",
    "Guitar scales and a new chord chart", "Sourdough starter feeding schedule", "Model railway track plan for the loft",
    "Jigsaw of the lighthouse, a thousand pieces", "Calligraphy practice with the new nib", "Kite flying on the hill with the kids",
    "Photography walk in the old town", "Golf swing video review, hips and shoulders", "Crochet blanket squares, blue and grey",
)


def _golf_notebook(session):
    rows = [(text, "Hobbies") for text in HOBBY_NOTES]
    rows += [("Pay the car insurance and the council tax", "Money"), ("Savings account interest and the mortgage", "Money"),
             ("Budget for the month, rent and bills", "Money")]
    _seed(session, rows)
    for entry in session.query(Entry).all():
        entry.filing_state = manager.AUTO_FILED
    session.commit()


def _move_golf(session, text):
    note = manager.create_entry(session, text, category_name="Hobbies")
    note.filing_state = manager.AUTO_FILED
    session.commit()
    manager.update_entry(session, note, category_name="Money")
    lexical_filing._lexicon_seen.clear()


def _ranking(session) -> list[str]:
    return [c.name for c in lexical_filing.decide(session, GOLF).ranked]


def test_one_odd_move_does_not_outweigh_sixteen_examples(session) -> None:
    _golf_notebook(session)
    _move_golf(session, "Golf club subscription")
    assert _ranking(session)[0] == "Hobbies"


def test_two_agreeing_moves_teach_the_topic_more_than_one(session) -> None:
    _golf_notebook(session)
    _move_golf(session, "Golf club subscription")
    one = {c.name: c.score for c in lexical_filing.decide(session, GOLF).ranked}["Money"]
    _move_golf(session, "Golf membership fee")
    two = {c.name: c.score for c in lexical_filing.decide(session, GOLF).ranked}["Money"]
    assert two > one


def test_a_move_reports_what_it_taught_and_the_undo_takes_it_back(client, session) -> None:
    note = client.post("/entries", json={"content": "Golf club subscription", "category": "Hobbies"}).json()
    session.get(Entry, note["id"]).filing_state = manager.AUTO_FILED
    session.commit()
    moved = client.post("/categories/move", json={"entry_ids": [note["id"]], "category": "Money"}).json()
    assert moved["learned"] and moved["learned"][0]["category"] == "Money"
    undone = client.delete(f"/learned/corrections/{moved['learned'][0]['id']}").json()
    assert undone["removed"] == moved["learned"][0]["id"]
    again = client.post("/categories/move", json={"entry_ids": [note["id"]], "category": "Hobbies"}).json()
    assert again["learned"] == []  # the note is hand-filed now: nothing more to teach


# --- 606: notes in other languages ----------------------------------------------------

TRAVEL_JA = "京都旅行の計画、清水寺と伏見稲荷を訪れる"
TRAVEL_JA_2 = "東京旅行の予約、浅草寺を訪れる計画"


def test_cjk_text_is_read_as_bigrams_and_accents_stay_in_their_words() -> None:
    assert lexical_filing.tokens("京都旅行") == ["京都", "都旅", "旅行"]
    assert lexical_filing.tokens("a 犬") == ["犬"]
    assert lexical_filing.tokens("cebolla pequeña") == ["cebolla", "pequeña"]


def test_a_japanese_note_files_with_the_japanese_notes_beside_it(session) -> None:
    _seed(session, [(TRAVEL_JA, "Travel"), (TRAVEL_JA_2, "Travel"), ("Pasta with garlic and lemon for dinner", "Recipes"),
                    ("Banana bread, bake 50 minutes", "Recipes")], by_hand=True)
    call = lexical_filing.filing_call(session, "大阪旅行の計画、大阪城を訪れる")
    assert [name for name, _ in call.choices][:1] == ["Travel"] or call.category == "Travel"


def test_a_note_with_no_matching_words_says_so_and_recents_are_labelled(session) -> None:
    from tessellate.entry import service

    _seed(session, [("Pasta with garlic and lemon for dinner", "Recipes"), ("Banana bread, bake 50 minutes", "Recipes"),
                    ("Squats and deadlifts at the gym", "Fitness"), ("Run 5km on the treadmill", "Fitness")], by_hand=True)
    call = lexical_filing.filing_call(session, "Receta de tortilla de patatas con cebolla")
    assert call.category is None and call.why.startswith("No words in this note match your notebook yet")
    note = manager.create_entry(session, "Receta de tortilla de patatas con cebolla")
    session.commit()
    names, reasons, *_ = service._offered_categories(session, note, "Uncategorised")[:2]
    assert names and all(reasons[n].startswith("A category you used recently") for n in names)


def test_an_empty_notebook_gives_no_words_reason_so_the_model_line_shows(session) -> None:
    # With nothing filed there is nothing for the words to match, so "no words
    # match your notebook" is not the reason the note waits; the save line
    # says no model is running instead (tests-e2e first-run, CI 24e7af37).
    call = lexical_filing.filing_call(session, "First note: the spare key is under the blue pot")
    assert call.category is None and call.why == ""
