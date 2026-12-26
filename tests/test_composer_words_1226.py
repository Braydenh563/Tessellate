"""Answers with no model to a blind set of misses, by class (L-chat-8402, 26 Dec)."""

import pytest

from tests.test_composer_route_688 import _ask

LISTS = [
    "Reading pile\n- [x] Middlemarch\n- [ ] The Dispossessed\n- [ ] Silas Marner",
    "Films to watch\n- [x] Paddington\n- [ ] Stalker",
    "Camping\n- [ ] tent pegs\n- [ ] gas canister\n- [x] head torch",
    "Garden jobs\n- [ ] Order compost\n- [ ] Draft the planting plan\n- [x] Oil the shears",
    "Committee\nRosa wants the planting plan draft by 3 May.",
]


def _notes(client, notes):
    for note in notes:
        client.post("/entries", json={"content": note})


@pytest.mark.parametrize(
    "ask, has, lacks",
    [
        ("which reading pile books haven't I read yet", ["Dispossessed", "Silas Marner"], ["Middlemarch"]),
        ("which films havent i watched", ["Stalker"], ["Paddington"]),
        ("what films have I not seen yet", ["Stalker"], ["Paddington"]),
        ("what's left on my garden jobs list", ["Order compost", "planting plan"], ["shears", "Stalker"]),
        ("what do I still need for camping", ["tent pegs", "gas canister"], ["head torch", "compost"]),
        ("what do i still need to pack for camping", ["tent pegs", "gas canister"], ["head torch"]),
        ("which films are left to watch", ["Stalker"], ["Paddington"]),
        ("what have I still got to do on the garden jobs", ["Order compost", "planting plan"], ["shears"]),
    ],
)
def test_the_unticked_items_of_the_list_named(client, session, ask, has, lacks):
    _notes(client, LISTS)
    said = _ask(client, ask)["text"].lower()
    for word in has:
        assert word.lower() in said, said
    for word in lacks:
        assert word.lower() not in said, said


@pytest.mark.parametrize("ask", ["which plays haven't I seen", "what do i still need for the wedding", "which bills haven't i paid"])
def test_a_list_no_note_holds_is_not_answered_with_another(client, session, ask):
    _notes(client, LISTS)
    said = _ask(client, ask)["text"]
    assert "compost" not in said and "tent pegs" not in said and "Stalker" not in said, said


@pytest.mark.parametrize("wish", ["Rosa wants the planting plan draft by 3 May.", "Rosa needs the draft planting plan next week."])
def test_somebody_wanting_a_thing_is_no_record_that_it_was_done(client, session, wish):
    _notes(client, [LISTS[3], f"Committee\n{wish}"])
    said = _ask(client, "what's left on my garden jobs list")["text"].lower()
    assert "planting plan" in said and "as done" not in said, said


ROTA = [
    "Staff\nDana Whitlock is the branch manager. She signs off leave.",
    "Outgoings\nI pay £152 council tax and £40 water each month.",
    "Allotment\nThe allotment waiting list is run by the parish clerk.",
    "Heating\nThe plumber is coming about the radiator on Friday.",
    "Harbour walk\nThe lantern festival starts at the harbour.",
]


@pytest.mark.parametrize(
    "ask, has",
    [
        ("who's my manger", "Dana Whitlock"),
        ("whos the manger", "Dana Whitlock"),
        ("how much is councel tax", "£152"),
        ("what do i pay for councl tax", "£152"),
        ("when is the plumper coming", "Friday"),
        ("what about the allotmant list", "parish clerk"),
        ("where does the lantarn festival start", "harbour"),
    ],
)
def test_one_slip_from_a_word_of_the_notebook_is_that_word(client, session, ask, has):
    _notes(client, ROTA)
    said = _ask(client, ask)["text"]
    assert has in said, said


@pytest.mark.parametrize(
    "word, vocabulary",
    [
        ("manage", {"manager"}),  # an everyday word is left alone
        ("managers", {"manager"}),  # the same word with an ending
        ("plumber", {"plumber", "number"}),  # held as typed
        ("mango", {"manger", "mango"}),
        ("lantarn", {"lantern", "lantarm"}),  # two it could be: no guess
    ],
)
def test_a_word_that_is_not_a_slip_is_left_as_typed(word, vocabulary):
    from tessellate.ai import typo_context

    assert typo_context.notebook_word(word, frozenset(vocabulary)) is None
