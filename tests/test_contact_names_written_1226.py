"""A name is found in a note however it was typed: an accent written apart from its letter, either apostrophe, bold on
one of its words, a script with no spaces and no capitals. By a save and by housekeeping alike."""

from __future__ import annotations

import pytest

from tests.test_other_names_1222 import _contact, _match_now, _note, _notes_of  # noqa: F401 - the fixture
from tessellate.core import passes
from tessellate.core.database import EntityMention
from tessellate.entry import people_names

JOSE = "José Núñez"

SAID = [
    (JOSE, "Met José Núñez today"),
    (JOSE, "JOSÉ NÚÑEZ rang"),
    (JOSE, "Jose\u0301 Nu\u0301n\u0303ez rang"),
    ("Jose\u0301 Nu\u0301n\u0303ez", "José Núñez rang"),
    ("Émile", "émile came over"),
    ("Dr. Sam O'Neil", "saw Dr. Sam O’Neil"),
    ("Dr. Sam O’Neil", "saw Dr. Sam O'Neil"),
    ("李明", "今天见了李明。"),
    ("李明", "李明 rang"),
    ("สมชาย", "โทรหาสมชายแล้ว"),
    ("Straße Kurt", "STRASSE KURT rang"),
    ("Strasse Kurt", "Straße Kurt rang"),
    ("Tom Bright", "**Tom** Bright rang"),
    ("Tom Bright", "_Tom Bright_ rang"),
    ("Tom Bright", "Tom *Bright* rang"),
    ("Tom Bright", "Tom\nBright"),
    ("_Kit_ Moss", "_Kit_ Moss"),
    ("Will", "Will said yes"),
]
NOT_SAID = [
    (JOSE, "met jose nunez today"),
    ("Jose Nunez", "met Jose\u0301 Nun\u0303ez today"),
    ("Ann", "Anna rang"),
    ("Ann Lee", "Ann Leeson rang"),
    ("Ann Lee", "Mary-Ann Lee rang"),
    ("Will", "Will call the bank"),
    ("Bo", "bo"),
    ("李", "桃李满天下"),
    ("李明", "李小明"),
    ("Tom Bright", "tom_bright rang"),
    ("Tom Bright", "Tom Bright_old rang"),
    ("Tom Bright", "**Tom** Bright-Smith rang"),
    ("Tom Bright", "Tom Bright-Smith rang"),
    ("Tom Bright", "Tom ** and Bright"),
]


@pytest.mark.parametrize("name, text, found", [(*c, True) for c in SAID] + [(*c, False) for c in NOT_SAID])
def test_a_name_is_found_as_it_was_typed(client, session, name, text, found):
    who = _contact(client, name)["entity_id"]
    note = _note(client, text)
    want = {note} if found else set()
    assert _notes_of(session, who) == want, "as it is saved"
    session.query(EntityMention).delete()
    session.commit()
    passes.join_contacts_to_notes()
    assert _notes_of(session, who) == want, "by housekeeping"


def test_the_same_name_typed_two_ways_is_one_person(client, session):
    assert _contact(client, "Sam O'Neil")["entity_id"] == people_names.holder(session, "Sam O’Neil").id
    assert _contact(client, JOSE)["entity_id"] == people_names.holder(session, "Jose\u0301 Nu\u0301n\u0303ez").id


def test_a_highlight_is_never_put_across_a_mark():
    text = "**Tom** Bright rang"
    assert people_names.says(text, "Tom Bright") and people_names.first_said(text, ["Tom Bright"]) is None
