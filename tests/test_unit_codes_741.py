"""A subject word read as the unit codes the notes use (L-chat-741): "study for accounting" when notes say ACC2100."""

import pytest

from tests import _ask_set, _owner_asks
from tests._clock import pin_clock

from tessellate.ai import glossary
from tessellate.entry import manager


def test_codes_are_learned_only_from_the_notes():
    units = glossary.learn_units(["ACC2100 mid sem is on 14 April.", "STAT1070 tutorial", "XYZ1234 is unknown"])
    assert units["accounting"] == ["ACC2100"]
    assert units["stats"] == ["STAT1070"]
    assert not any("XYZ1234" in codes for codes in units.values())


def test_expand_adds_the_code_once():
    units = {"accounting": ["ACC2100"]}
    assert glossary.expand_units("what do I need to study for accounting", units).endswith("accounting ACC2100")
    assert glossary.expand_units("study for accounting ACC2100", units) == "study for accounting ACC2100"
    assert glossary.expand_units("what is due", units) == "what is due"


def test_the_word_stands_for_one_code_the_notes_never_spell_out():
    units = {"accounting": ["ACC2100"], "stats": ["STAT1070", "STAT2000"], "law": ["LAWS1001"]}
    only = glossary.unit_stand_ins(["ACC2100 mid sem", "a law book"], units)
    assert only == {"accounting": "ACC2100"}
    assert glossary.as_unit_code("when is my Accounting exam", only) == "when is my ACC2100 exam"
    assert glossary.as_unit_code("ask my accountant", only) == "ask my accountant"


@pytest.mark.parametrize(("ask", "said"), [
    ("what do I need to study for accounting", "mid sem covers weeks 1 to 6"),
    ("when is my accounting exam", "18 June"),
    ("how many accounting notes do I have", "5 notes mention ACC2100"),
])
def test_a_question_by_subject_name_reads_the_notes_that_use_its_code(client, session, monkeypatch, ask, said):
    pin_clock(monkeypatch, _owner_asks.NOW)
    for note in _owner_asks.NOTES:
        manager.create_entry(session, note)
    session.commit()
    text = _ask_set._ask(client, ask, [])["text"]
    assert said in text and "mention accounting" not in text, text


def test_a_note_the_person_dictates_keeps_their_word(client, session):
    manager.create_entry(session, "ACC2100 mid sem is on 14 April.")
    session.commit()
    said = _ask_set._ask(client, "make a note: revise accounting tonight", [])
    #: An act waits for a yes; what it shows is what would be written.
    assert "Revise accounting tonight" in said["text"], said["text"]
