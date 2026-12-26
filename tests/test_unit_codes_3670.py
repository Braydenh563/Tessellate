"""A subject word read as the unit codes the notes use (L-chat-3670): "study for accounting" when notes say ACC2100."""

from tests import _owner_asks
from tests._clock import pin_clock

from tessellate.ai import glossary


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


def test_study_for_a_subject_says_what_its_assessments_cover(client, session, monkeypatch):
    from tests import _ask_set
    from tessellate.entry import manager

    pin_clock(monkeypatch, _owner_asks.NOW)
    for note in _owner_asks.NOTES:
        manager.create_entry(session, note)
    session.commit()
    said = _ask_set._ask(client, "what do I need to study for accounting", [])["text"]
    assert said.startswith("For ACC2100 (accounting), ")
    assert "mid sem covers weeks 1 to 6" in said
    assert "No checklist" not in said
