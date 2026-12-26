"""L-chat-993: the composer evals the W34 list left unconfirmed, run on the R9
and bt seeds over the real route, no model. Each test is one answer that was
wrong when measured on 2026-12-21."""

import pytest

import tests._seed_bt_1109 as bt
import tests._seed_r9_1109 as sd
from tessellate.ai import composer_phrases, personal
from tessellate.ai.tool_say_links import _gist


@pytest.fixture
def ask(client, session, monkeypatch):
    sd.seed(session)
    sd.fix_clock(monkeypatch)
    return lambda q: sd.ask(client, q, history=[], notes_only=False)["text"]


@pytest.fixture
def ask_bt(client, session, monkeypatch):
    bt.seed(session)
    sd.fix_clock(monkeypatch)
    return lambda q: sd.ask(client, q, history=[], notes_only=False)["text"]


@pytest.mark.parametrize("question, lead", [
    ("is the Orchard launch by 5 December?", "Yes"),
    ("is the Orchard launch by 10 November?", "No"),
])
def test_a_by_date_is_a_deadline_judged_against_the_noted_day(ask_bt, question, lead):
    assert ask_bt(question).startswith(lead)


def test_by_a_bare_number_is_not_judged_yes(ask):
    assert not ask("is the plumber coming by 5?").startswith("Yes")


def test_ticked_off_a_named_list_says_what_is_done_on_it(ask):
    said = ask("what have I ticked off my todo list")
    assert "done on Todo" in said and "council tax" in said.lower()
    assert "book car service" not in said.lower()


def test_how_am_i_feeling_reads_the_feelings_newest_first(ask):
    said = ask("how am I feeling")
    assert said.startswith("What your notes say about how you felt")
    assert said.index("Felt tired") < said.index("Good week") < said.index("Rough day")


def test_where_does_a_named_one_live_is_never_general_knowledge(ask):
    said = ask("where does Sara live")
    #: The name is said as typed after the lead, with no quote marks since L-chat-1906 (a no-answer quotes nothing).
    assert "general knowledge" not in said
    assert any(said.startswith(f"{lead}Sara. ") for lead in composer_phrases.phrase_options("none_found")), said
    assert personal.general("where is Paris")


def test_a_note_that_opens_on_a_table_is_listed_by_its_rows(ask):
    said = ask("find the kitchen quotes")
    assert "Marek £7,200" in said and "| Builder |" not in said
    assert _gist("Quotes\n| A | B |\n|---|---|\n| x | 1 |\n| y | 2 |") == "x 1; y 2"


def test_how_has_it_gone_over_time_is_the_course_oldest_first(ask):
    said = ask("how has my sourdough gone over time")
    assert "about sourdough." in said and "gone" not in said.split(".")[0]
    assert said.index("Doug") < said.index("Too dense")


def test_no_people_picked_out_says_why_not_that_the_notes_name_none():
    from tessellate.ai.tool_say_lists import _entities
    lead, _, _ = _entities({"kind": "person", "entities": []}, {})
    assert lead == "No people have been picked out of your notes yet. The AI finds them as it reads each note."
