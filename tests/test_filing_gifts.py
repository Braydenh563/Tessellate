"""The owner, 2026-12-22: "I still need to buy Nell and Rowan a christmas present" waited as "Needs a
category" with nothing to press. A sure match files; else the card offers one or two guesses, and a new
category ("Gifts", "Shopping") where nothing fits, never made by itself."""

from __future__ import annotations

from tessellate.ai import lexical_filing
from tessellate.entry import manager
from tessellate.repo.content import NOTES
from tests._filing_gifts_table import NOTEBOOKS, TABLE, outcome, seed

OWNER = "I still need to buy Nell and Rowan a christmas present."


def _counts(session) -> dict:
    found: dict[str, int] = {}
    for text, wanted in TABLE:
        kind, _ = outcome(session, text, wanted)
        found[kind] = found.get(kind, 0) + 1
    return found


def _proposed(session, text: str) -> str | None:
    proposal = lexical_filing.filing_call(session, text).proposal
    return proposal.name if proposal else None


def test_an_empty_notebook_offers_gifts_and_shopping(session):
    """The first note of a notebook has something to press."""
    for text in (OWNER, "Get a birthday present for Rowan", "Nell wants a telescope for her birthday", "Buy stocking fillers"):
        assert _proposed(session, text) == "Gifts", text
    for text in ("Pick up milk and bananas", "Buy a new kettle", "Need new batteries and light bulbs"):
        assert _proposed(session, text) == "Shopping", text
    assert _proposed(session, "Present the findings to the board on Friday") != "Gifts"
    counts = _counts(session)
    #: Before: offered 12, offered_wrong 13, left 19.
    assert counts.get("offered", 0) >= 20, counts
    assert counts.get("offered_wrong", 0) <= 9, counts


def test_a_notebook_with_categories_files_no_more_wrongly(session):
    """More filed rightly over the table, none newly wrong."""
    seed(session, "few")
    counts = _counts(session)
    #: Before: right 22, wrong 1.
    assert counts.get("right", 0) >= 24, counts
    assert counts.get("wrong", 0) <= 1, counts


def test_a_stray_word_does_not_hide_the_new_category(session):
    """L-general-3480: "Ran 5k" shares a word with Shopping at 0.24, too weak to file, and that alone took the
    Fitness offer away. A vote strong enough to file still offers nothing new."""
    seed(session, "few")
    for text, new in (("Ran 5k in 30 minutes", "Fitness"), ("Try the lentil soup recipe", "Cooking")):
        call = lexical_filing.filing_call(session, text)
        assert call.category is None and [name for name, _ in call.choices][0] == "Shopping", text
        assert call.proposal is not None and call.proposal.name == new, text
    counts = _counts(session)
    #: Before: offered 8, offered_wrong 7.
    assert counts.get("offered", 0) >= 10, counts
    assert counts.get("offered_wrong", 0) <= 5, counts


def test_a_gifts_category_takes_a_gift(session):
    """A sure match files itself."""
    manager.create_entry(session, "Scarf for Mum", category_name="Gifts")
    session.commit()
    assert lexical_filing.filing_call(session, OWNER).category == "Gifts"


def test_the_card_is_given_at_most_two_guesses_and_a_new_one(client, session):
    """What a held card asks for: chips, and reading them changes nothing."""
    seed(session, "few")
    held = manager.create_entry(session, "Wrapping paper and cards for christmas")
    filed = manager.create_entry(session, "Fix the tap", category_name="Home")
    session.commit()
    before = {name for name in NOTEBOOKS["few"]}
    got = client.get(f"/entries/filing-offer/choices?ids={held.id},{filed.id},999999").json()
    assert set(got) == {str(held.id)}
    choice = got[str(held.id)]
    assert len(choice["categories"]) <= 2
    assert choice["new"]["name"] == "Gifts" and choice["new"]["why"]
    names = {c["name"] for c in client.get("/categories").json()}
    assert "Gifts" not in names and before <= names  # offered, never made by itself
    assert NOTES.writable(session, held.id).content.startswith("Wrapping")


def test_a_list_of_groceries_with_no_heading_is_shopping(session):
    """"Milk, eggs, bread" is most people's first list and was offered "Cooking" (free roam, 2026-12-26)."""
    for text in ("Milk, eggs, bread", "oat milk\nbananas\nbin bags\nwashing powder", "- eggs\n- butter\n- flour", "Bread, milk and cheese"):
        call = lexical_filing.filing_call(session, text)
        assert call.proposal is not None and call.proposal.name == "Shopping", text
        assert "shopping" not in call.proposal.phrases, "the offer quotes a word the note has"
    #: A recipe's amounts, a sentence, and a list of anything else are not one.
    for text in ("200g flour, 2 eggs, 100ml milk", "Eggs were good today, bread less so, milk was off by noon", "Ana, Ben, Chloe", "red, green, blue"):
        assert _proposed(session, text) != "Shopping", text
