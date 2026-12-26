"""A unit code however it is written ("ACC-2100", "acc 2100"), and the find asked by the subject's name alone."""

import pytest

from tests import _ask_set

from tessellate.ai import glossary
from tessellate.entry import manager


@pytest.mark.parametrize(("text", "written"), [
    ("ACC2100 mid sem", "ACC2100"), ("ACC-2100 mid sem", "ACC-2100"), ("the acc 2100 mid sem", "ACC 2100"),
    ("LAWS-1001 readings", "LAWS-1001"),
])
def test_a_code_is_read_however_it_is_written(text, written):
    units = glossary.learn_units([text])
    assert [c for codes in units.values() for c in codes][0] == written


@pytest.mark.parametrize("text", [
    "the law 2023 changes", "LAW 1984 was quoted", "math 2023 was hard", "our data 2024 report", "room 2100", "born in 1999",
])
def test_a_word_beside_a_number_is_not_a_code(text):
    assert glossary.learn_units([text]) == {}


def test_two_spellings_of_one_code_still_stand_in():
    texts = ["ACC-2100 mid sem", "ACC-2100 tutorial", "ACC2100 outline"]
    units = glossary.learn_units(texts)
    assert glossary.unit_stand_ins(texts, units) == {"accounting": "ACC-2100", "accountancy": "ACC-2100"}


FINDS = ["show me everything about accounting", "list everything about my accounting", "find accounting", "everything about accounting"]


@pytest.mark.parametrize("code", ["ACC2100", "ACC-2100", "acc 2100"])
@pytest.mark.parametrize("ask", FINDS)
def test_a_find_by_subject_name_reads_the_code_notes(client, session, ask, code):
    manager.create_entry(session, f"{code} mid sem covers weeks 1 to 6.")
    manager.create_entry(session, f"{code} tutorial on accruals is on Monday.")
    manager.create_entry(session, "Buy milk.")
    session.commit()
    said = _ask_set._ask(client, ask, [])["text"]
    assert "Nothing matched" not in said and "accruals" in said and "milk" not in said, said


@pytest.mark.parametrize("code", ["ACC-2100", "acc 2100"])
def test_a_question_by_subject_name_reads_a_spaced_code(client, session, code):
    manager.create_entry(session, f"{code} final exam is on 18 June.")
    manager.create_entry(session, "Buy milk.")
    session.commit()
    assert "18 June" in _ask_set._ask(client, "when is my accounting exam", [])["text"]


def test_a_find_that_has_nothing_still_says_so(client, session):
    manager.create_entry(session, "Buy milk.")
    session.commit()
    assert "Nothing matched" in _ask_set._ask(client, "show me everything about accounting", [])["text"]
