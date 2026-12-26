"""Other names (w-nicknames-1222): what counts as a text saying a name. A nickname that is an ordinary word counts
only with its capital or in a person's place; a short one needs its capital; "Mum" is the writer's own."""

from __future__ import annotations

import pytest

from tessellate.entry.people_names import first_said, says

SAID = [
    ("Gen", "Gen came over for tea"), ("Gen", "Lunch with Gen, then home"), ("Gen", "Gen's birthday is in May"),
    ("Genny", "saw genny at the shops"), ("Old Man", "the Old Man of the family"),
    ("Will", "Will said he would call"), ("Will", "I asked Will about it"), ("Will", "asked will to ring back"),
    ("Rose", "Lunch at noon with Rose"), ("Rose", "Rose's flight lands at six"), ("Rose", "# Rose"),
    ("Buddy", "Buddy came round with the van"), ("Buddy", "- Buddy, Tom and I are going"),
    ("Mum", "called mum about the roof"), ("Mum", "Mum said yes"), ("Mum", "my mum is here"),
    ("May", "May said she would drive"), ("May", "I rang May"), ("Rose", "I told rose "),
]
NOT_SAID = [
    ("Gen", "a gen z trend"), ("Gen", "Gen Z spending"), ("Gen", "the Generator"), ("Gen", "Gen-set repairs"),
    ("Will", "Will call the bank tomorrow"), ("Will", "I will call the bank"), ("Will", "Done. Will post it on Friday"),
    ("Rose", "The price rose again"), ("Rose", "Rose bushes need pruning"), ("Rose", "a rose from the garden"),
    ("Buddy", "find a study buddy"), ("Buddy", "Buddy system for the hike"),
    ("Mum", "her mum called"), ("Mum", "Tom's mum is ill"), ("Mum", "the mum at the gate"),
    ("May", "the show is in May"), ("May", "May need more paint"), ("May", "we may go"),
]


@pytest.mark.parametrize(("name", "text"), SAID)
def test_it_says_the_name(name, text):
    assert says(text, name)


@pytest.mark.parametrize(("name", "text"), NOT_SAID)
def test_it_does_not(name, text):
    assert not says(text, name)


def test_the_first_place_and_the_longest_name():
    assert first_said("tea with Sam Lee", ["Sam", "Sam Lee"]) == (9, 16)
