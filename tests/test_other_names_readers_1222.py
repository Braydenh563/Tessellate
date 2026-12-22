"""w-nicknames-1222: everything that knows a person by name knows their other names. One test per reader; the rule for
what counts as a name is `tests/test_other_names_said_1222.py`'s."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest

from tessellate.ai import facts_kinds, inbox, offers, promises, tools
from tessellate.ai.entities import _find_or_create_entity
from tessellate.ai.tools import tool_contacts
from tessellate.api import chat_people, chat_service
from tessellate.core import deps, jobs
from tessellate.core.database import Entity, Reminder
from tessellate.entry import people_names, query
from tessellate.repo import promises as promise_rows
from tessellate.repo import reminders as reminder_rows
from tessellate.search import engine, extras, search_manager


@pytest.fixture(autouse=True)
def _match_now(monkeypatch):
    real = jobs.enqueue
    monkeypatch.setattr(jobs, "enqueue", lambda kind, func, *a, **k: real(kind, func, *a, **k) if kind != "names" else (func(*a), 0)[1])


def _note(client, text):
    made = client.post("/entries", json={"content": text})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _person(client, name, *others, **extra):
    made = client.post("/contacts", json={"name": name, **extra})
    assert made.status_code == 201, made.text
    for other in others:
        added = client.post(f"/contacts/{made.json()['id']}/names", json={"name": other, "anyway": True})
        assert added.status_code == 200, added.text
    return made.json()["id"]


def _entity(session, name):
    session.expire_all()
    return people_names.holder(session, name)


def _ask(client, question):
    said = client.post("/chat", json={"question": question})
    assert said.status_code == 200, said.text
    return said.json()["ai_response"]


# ---- search ----------------------------------------------------------------------------------------------------


def test_a_search_for_one_name_finds_the_notes_that_say_another(client, session):
    gen = _note(client, "Gen came over with a lemon cake")
    full = _note(client, "Genevieve has moved to Leeds")
    _note(client, "The general store shuts at five")
    _person(client, "Genevieve", "Gen")
    for asked in ("genevieve", "gen", "Genevieve"):
        assert {e.id for e in search_manager.keyword_search(session, asked)} == {gen, full}, asked
        assert {h.ref_id for h in engine.search(session, asked, hybrid=False) if h.kind == "note"} == {gen, full}, asked


def test_both_words_of_a_full_name_are_met_by_the_nickname(client, session):
    gen = _note(client, "Gen came over with a lemon cake")
    _person(client, "Genevieve Hart", "Gen")
    assert [e.id for e in search_manager.keyword_search(session, "genevieve hart cake")] == [gen]


def test_an_ordinary_word_joins_a_search_only_where_it_is_the_person(client, session):
    said = _note(client, "Rang Buddy about the shed")
    _note(client, "We use a buddy system on the climb")
    _person(client, "Benedict", "Buddy")
    assert [e.id for e in search_manager.keyword_search(session, "benedict")] == [said]
    assert [h.ref_id for h in engine.search(session, "benedict", hybrid=False) if h.kind == "note"] == [said]


def test_a_contact_is_found_by_an_other_name(client, session):
    made = _person(client, "Genevieve", "Gen")
    found = extras.find(session, deps.get_config(), "gen", ["contact"])
    assert [(hit["title"], hit["id"]) for hit in found] == [("Genevieve", made)]


def test_a_query_for_a_person_takes_any_of_their_names(client, session):
    gen = _note(client, "Gen came over with a lemon cake")
    _person(client, "Genevieve", "Gen")
    assert query._entity_ids(session, SimpleNamespace(value="gen"), {}) == {gen}  # noqa: SLF001


# ---- Ask, with no model ----------------------------------------------------------------------------------------


def test_ask_answers_about_a_person_by_either_name(client):
    _note(client, "Genevieve's birthday is on 4 May")
    _person(client, "Genevieve", "Gen")
    assert "4 May" in _ask(client, "when is Gen's birthday?")


def test_ask_reads_a_note_that_says_the_other_name(client):
    _note(client, "Gen is allergic to walnuts")
    _note(client, "The shed needs a new roof")
    _person(client, "Genevieve", "Gen")
    assert "walnuts" in _ask(client, "what is Genevieve allergic to?")


def test_who_is_gen_reads_the_note_that_says_genevieve(client):
    _note(client, "Genevieve is my cousin from Leeds")
    _note(client, "The shed needs a new roof")
    _person(client, "Genevieve", "Gen")
    assert "cousin" in _ask(client, "who is Gen?")


def test_who_is_mentioned_most_counts_every_name(client):
    for text in ("Gen said the shed leaks", "Asked Gen about the tent", "Genevieve said she will drive", "Called Genevieve at noon",
                 "Raj said yes", "Asked Raj about lunch", "Raj wants the ladder back"):
        _note(client, text)
    _person(client, "Genevieve", "Gen")
    said = _ask(client, "who do I mention most?")
    assert "Genevieve comes up most, in four notes" in said and "Gen," not in said


def test_a_model_is_told_the_names_are_one_person(client, session):
    _person(client, "Genevieve", "Gen")
    assert chat_people.told(session, "what did gen say?") == "Genevieve is also called Gen; they are one person."
    assert chat_people.told(session, "what did Tom say?") == ""
    prepared = chat_service._prepare(session, "when did Gen last visit?", None)  # noqa: SLF001
    assert "Genevieve is also called Gen" in prepared["profile"]


# ---- promises and Tasks ----------------------------------------------------------------------------------------


def test_what_is_owed_to_one_person_is_one_group(client, session):
    _note(client, "I owe Gen 20 for the tickets")
    _note(client, "I promised Genevieve a lift to the station")
    _person(client, "Genevieve", "Gen")
    assert {p.person for p in promises.ledger(session).promises} == {"genevieve"}
    said = _ask(client, "what do I owe Gen?")
    assert "20" in said and "station" in said


def test_two_people_with_one_nickname_stay_two(client, session):
    _note(client, "I owe Genevieve 20 for the tickets")
    _note(client, "I owe Imogen 30 for the train")
    _person(client, "Genevieve", "Gen")
    _person(client, "Imogen", "Gen")
    known = promises._People(promise_rows.people(session))  # noqa: SLF001
    assert known.key("Gen") == "gen" and known.key("Genevieve") == "genevieve"


# ---- events, reminders, links, the graph's facts, duplicates ---------------------------------------------------


def test_an_events_person_opens_their_page_by_either_name(client, session):
    _person(client, "Genevieve", "Gen")
    want = _entity(session, "Genevieve").id
    assert [row["entity_id"] for row in reminder_rows.people_links(session, ["Gen", "Genevieve", "Nobody"])] == [want, want, None]


def test_a_reminders_brief_names_the_person(client, session):
    _note(client, "Genevieve has moved to Leeds")
    _person(client, "Genevieve", "Gen")
    row = Reminder(text="Lunch with Gen", due_at=datetime(2027, 1, 4, 12))
    session.add(row)
    session.commit()
    assert "Genevieve" in client.get(f"/reminders/{row.id}/brief").text


def test_a_link_offer_reads_the_other_name(client, session):
    note = _note(client, "# Genevieve\n\nMoved to Leeds in May")
    _person(client, "Genevieve", "Gen")
    text = "Had tea with Gen by the canal, a long one"
    found = [o for o in offers.offers(session, text, now=datetime(2026, 12, 22, 9)) if o["kind"] == "link"]
    assert [(o["said"], o["value"]) for o in found] == [("Gen", {"replace": "[[Genevieve|Gen]]", "entry_id": note})]


def test_a_note_marks_the_name_it_uses_and_not_a_word_that_holds_it(client, session):
    found = facts_kinds.Lookups()
    found.mentions[1] = [("Genevieve", ["Gen"], "person")]
    text = "The general idea: Gen brings cake"
    assert [hit[1:4] for hit in facts_kinds.entities_in(found, 1, text)] == [("Gen", 18, 21)]


def test_a_persons_page_is_read_by_either_name(client, session):
    _note(client, "Gen came over with a lemon cake")
    _person(client, "Genevieve", "Gen")
    for text in ("Ring Gen", "Pick up the general post"):
        session.add(Reminder(text=text, due_at=datetime(2027, 1, 4, 12)))
    session.commit()
    page = tools.execute_tool(session, "get_person_page", {"name": "Gen"})
    assert page["name"] == "Genevieve" and [r["text"] for r in page["open_reminders"]] == ["Ring Gen"]


def test_an_extracted_name_joins_the_person_who_goes_by_it(client, session):
    _person(client, "Genevieve", "Gen")
    assert _find_or_create_entity(session, "gen", {}).name == "Genevieve"


def test_the_same_person_under_two_names_is_offered_as_a_duplicate():
    facts = [inbox.EntityFacts(1, "Genevieve", frozenset({1}), ("Gen",)), inbox.EntityFacts(2, "Gen", frozenset({2}))]
    found = inbox.merge_candidates(facts)
    assert [{row["keep_id"], row["merge_id"]} for row in found] == [{1, 2}]


def test_the_name_lists_carry_the_other_names(client, session):
    _note(client, "Gen came over with a lemon cake")
    _person(client, "Genevieve", "Gen")
    assert client.get("/contacts").json()["contacts"][0]["also_called"] == ["Gen"]
    assert [e["aliases"] for e in client.get("/entities").json()] == [["Gen"]]
    assert tools.execute_tool(session, "list_entities", {})["entities"][0]["also_called"] == ["Gen"]
    assert tool_contacts.find(session, "gen")["name"] == "Genevieve"


def test_a_private_contacts_other_name_widens_nothing(client, session, unlocked_vault):
    made = _person(client, "Genevieve", "Gen")
    said = client.post(f"/contacts/{made}/privacy", json={"private": True})
    assert said.status_code == 200, said.text
    session.expire_all()
    assert not session.query(Entity).filter(Entity.aliases.is_not(None)).all()
    _note(client, "Gen came over with a lemon cake")
    assert search_manager.keyword_search(session, "genevieve") == []


def test_a_birthday_written_under_another_name_is_the_same_persons(client):
    """ "Gen's birthday" and "Genevieve birthday" were two people with two birthdays on one day."""
    contact = client.post("/contacts", json={"name": "Genevieve"}).json()
    client.post(f"/contacts/{contact['id']}/names", json={"name": "Gen"})
    for text in ("Gen's birthday is 3 March", "Genevieve birthday: 3 March, bring the tent", "Omar's birthday is 9 May"):
        client.post("/entries", json={"content": text})
    said = client.post("/chat", json={"question": "whose birthday is next?"}).json()["ai_response"]
    assert "Genevieve's is" in said and "Omar's" in said, said
    assert "Gen's" not in said and "birthday's" not in said, said
