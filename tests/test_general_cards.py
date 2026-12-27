"""Source text: the cards are data a person wrote, and their shape (keys, length, punctuation) shows in no one answer."""

import json
import re
import tracemalloc
from pathlib import Path

import pytest

from tessellate.ai import composer_known, composer_words_alike as likeness

DATA = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "ai" / "data"
PROSE = ("general_explain.json", "general_advice.json")
FACTS = "general_facts.json"
FILES = PROSE + ("general_compare.json", "general_proscons.json", FACTS)


def cards(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))["cards"]


def words(text):
    return re.findall(r"[\w']+", text.lower())


@pytest.mark.parametrize("name", FILES)
def test_parses_and_has_no_banned_punctuation(name):
    assert cards(name)
    text = (DATA / name).read_text(encoding="utf-8")
    assert "\u2014" not in text
    assert "!" not in text


@pytest.mark.parametrize("name", PROSE + ("general_proscons.json", FACTS))
def test_asks_are_unique_and_lower_case(name):
    asks = [ask for card in cards(name) for ask in card["ask"]]
    repeated = sorted({a for a in asks if asks.count(a) > 1})
    assert not repeated
    assert all(a == a.lower() and a.strip() for a in asks)


@pytest.mark.parametrize("name", PROSE)
def test_answers_are_a_sensible_length(name):
    bad = {
        card["ask"][0]: len(card["answer"].split())
        for card in cards(name)
        if not 25 <= len(card["answer"].split()) <= 230
    }
    assert not bad


@pytest.mark.parametrize("name", PROSE)
def test_numbered_lists_count_up_from_one(name):
    for card in cards(name):
        expected = 1
        for line in card["answer"].split("\n"):
            item = re.match(r"(\d+)\. ", line)
            if item:
                assert int(item.group(1)) == expected, card["ask"][0]
                expected += 1
            else:
                expected = 1


@pytest.mark.parametrize("name", PROSE)
def test_an_ask_holds_every_key(name):
    # A key is a stem, so it has to start a word of the ask.
    for card in cards(name):
        assert card["keys"], card["ask"][0]
        assert any(
            all(any(w.startswith(key) for w in words(ask)) for key in card["keys"])
            for ask in card["ask"]
        ), (card["ask"][0], card["keys"])


@pytest.mark.parametrize("name", PROSE)
def test_no_two_cards_share_keys(name):
    keys = [tuple(sorted(card["keys"])) for card in cards(name)]
    assert not sorted({k for k in keys if keys.count(k) > 1})


def test_compare_tables_are_full_and_even():
    seen = set()
    for card in cards("general_compare.json"):
        assert len(card["sides"]) == 2 and all(card["sides"])
        pair = frozenset(side[0] for side in card["sides"])
        assert pair not in seen, sorted(pair)
        seen.add(pair)
        assert 3 <= len(card["rows"]) <= 6, sorted(pair)
        for row in card["rows"]:
            assert len(row) == 3 and all(cell.strip() for cell in row), row
        assert card["verdict"].strip()


def test_proscons_have_both_sides():
    for card in cards("general_proscons.json"):
        assert card["ask"] and card["pros"] and card["cons"] and card["verdict"]


def test_facts_are_short_and_lead_in_bold():
    for card in cards(FACTS):
        first = card["ask"][0]
        assert 2 <= len(card["ask"]) <= 5, first
        assert card["keys"] == [], first
        assert set(card) <= {"ask", "keys", "answer", "changes"}, first
        assert card.get("changes", True) is True, first
        assert card["answer"].startswith("**"), first
        assert card["answer"].count("**") % 2 == 0, first
        assert len(card["answer"].split()) <= 60, first


def test_lists_are_well_shaped():
    text = (DATA / "general_lists.json").read_text(encoding="utf-8")
    assert "\u2014" not in text
    assert "!" not in text
    rows = json.loads(text)["lists"]
    names = [name for row in rows for name in row["names"]]
    assert all(name == name.lower() and name.strip() for name in names)
    assert not sorted({n for n in names if names.count(n) > 1})
    for row in rows:
        first = row["names"][0]
        assert row["one"] and row["items"] and isinstance(row["whole"], bool), first
        assert len(set(row["items"])) == len(row["items"]), first


def test_the_askings_are_compared_without_a_copy_of_their_words():
    """The card indexes are a fixed cost of the first question: the askings keep their text and one row each, not their words."""
    likeness._table(), composer_known.cards("advice"), composer_known.cards("explain"), composer_known.cards("facts")
    traced = tracemalloc.is_tracing()
    if not traced:
        tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        held = composer_known._askings.__wrapped__()  # noqa: SLF001
        grown = tracemalloc.get_traced_memory()[0] - before
    finally:
        if not traced:
            tracemalloc.stop()
    assert len(held[1].texts) > 10_000 and grown < 6_000_000, grown
