"""w-nicknames-1222: other names by plain words ("call Genevieve Gen"), with no model, and the ones the notes give,
offered on the person's page and taken with one press."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands, contact_acts
from tessellate.ai.tools import tool_contacts, verify
from tessellate.ai.tools._common import ToolError
from tessellate.core import jobs, vault
from tessellate.entry import said_names
from tessellate.repo import contacts

NOW = datetime(2026, 12, 22, 9, 0)


@pytest.fixture(autouse=True)
def _match_now(monkeypatch):
    real = jobs.enqueue
    monkeypatch.setattr(jobs, "enqueue", lambda kind, func, *a, **k: real(kind, func, *a, **k) if kind != "names" else (func(*a), 0)[1])


def _contact(client, name, **extra):
    made = client.post("/contacts", json={"name": name, **extra})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _note(client, text):
    made = client.post("/entries", json={"content": text})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _names(client, contact_id):
    page = client.get(f"/contacts/{contact_id}")
    return page.json()["also_called"]


def _card(session, text):
    session.expire_all()
    return commands.plan(session, commands.read(text, NOW))


# ---- the sentences -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "call Genevieve Gen", "call genevieve gen", "please call Genevieve Gen", "call Genevieve Gen from now on", "also call Genevieve Gen",
    "Gen is Genevieve's nickname", "Genevieve's nickname is Gen", "Genevieve is also called Gen", "Genevieve goes by Gen",
    "Gen is short for Genevieve", "nickname Genevieve Gen", "add the nickname Gen to Genevieve", "set Genevieve's nickname to Gen",
])
def test_a_nickname_is_read_from_plain_words(text):
    parsed = commands.read(text, NOW)
    assert parsed["intent"] == "contact_nickname"
    assert (parsed["contact"], parsed["name"]) == ("Genevieve", "Gen")


@pytest.mark.parametrize("text", ["stop calling Genevieve Gen", "don't call Genevieve Gen", "remove the nickname Gen from Genevieve", "Genevieve is no longer called Gen"])
def test_a_nickname_is_taken_off_in_plain_words(text):
    parsed = commands.read(text, NOW)
    assert parsed["intent"] == "contact_unnickname"
    assert (parsed["contact"], parsed["name"]) == ("Genevieve", "Gen")


@pytest.mark.parametrize("text", [
    "call Tom Smith", "call Tom Monday", "call the dentist", "call Mum tonight", "call me Sam", "call Tom back", "my cat is also called Bob",
    "Paris is also called the city of light", "call Sam Samuels", "what is Genevieve's nickname", "is Gen Genevieve's nickname?",
])
def test_other_sentences_are_not_nicknames(text):
    assert (commands.read(text, NOW) or {}).get("intent") not in contact_acts.INTENTS


def test_calling_somebody_by_their_surname_is_still_a_phone_call():
    assert commands.read("call Tom Smith", NOW)["intent"] == "reminder"


# ---- the card, its write and its Undo ------------------------------------------------------------------------------


def test_the_card_waits_then_sets_the_name_and_undo_takes_it_back(client, session):
    gen = _contact(client, "Genevieve")
    planned = _card(session, "call Genevieve Gen")
    step = planned["card"]["steps"][0]
    assert step["name"] == "edit_contacts" and "Genevieve" in planned["card"]["label"] and "Gen" in planned["line"]
    assert _names(client, gen) == []
    done = tool_contacts._edit_contacts(session, step["arguments"])
    assert _names(client, gen) == ["Gen"]
    assert verify._contacts_edited(session, step["arguments"], done) is None
    tool_contacts._edit_contacts(session, done["undo"]["arguments"])
    assert _names(client, gen) == []


def test_a_name_is_taken_off_by_words_and_comes_back(client, session):
    gen = _contact(client, "Genevieve", also_called=["Gen"])
    done = tool_contacts._edit_contacts(session, _card(session, "stop calling Genevieve Gen")["card"]["steps"][0]["arguments"])
    assert _names(client, gen) == []
    tool_contacts._edit_contacts(session, done["undo"]["arguments"])
    assert _names(client, gen) == ["Gen"]


def test_a_person_the_notes_name_needs_no_contact(client, session):
    from tessellate.ai.entities import _find_or_create_entity

    person = _find_or_create_entity(session, "Genevieve", {})
    session.commit()
    tool_contacts._edit_contacts(session, _card(session, "Gen is Genevieve's nickname")["card"]["steps"][0]["arguments"])
    session.expire_all()
    assert session.get(type(person), person.id).aliases == ["Gen"]


def test_somebody_unknown_is_said_and_nothing_is_made(client, session):
    planned = _card(session, "Gen is Genevieve's nickname")
    assert "card" not in planned and "Genevieve" in planned["line"]
    assert contacts.listing(session) == []


def test_a_name_somebody_has_is_asked_about_on_the_card(client, session):
    _contact(client, "Genevieve")
    _contact(client, "Gen")
    planned = _card(session, "call Genevieve Gen")
    assert "already somebody else" in planned["line"]
    with pytest.raises(ToolError, match="already"):
        tool_contacts._edit_contacts(session, {"action": "nickname", "contact": "Genevieve", "name": "Gen"})


def test_a_private_contact_is_left_alone(client, session, unlocked_vault):
    made = _contact(client, "Quiet Quinn", is_private=True)
    planned = _card(session, "Quinny is Quinn's nickname")
    assert "card" not in planned
    assert _names(client, made) == []


# ---- the question ----------------------------------------------------------------------------------------------------


def _ask(client, question):
    said = client.post("/chat", json={"question": question})
    assert said.status_code == 200, said.text
    return said.json()["ai_response"]


@pytest.mark.parametrize("question", ["what is Genevieve's nickname", "What's Genevieve's nickname?", "what else is Genevieve called?", "does Genevieve have a nickname?"])
def test_the_nickname_is_answered(client, question):
    _contact(client, "Genevieve", also_called=["Gen", "Vivi"])
    assert "Genevieve is also called Gen and Vivi" in _ask(client, question)


def test_who_a_nickname_is_for_is_answered(client):
    _contact(client, "Genevieve", also_called=["Gen"])
    assert "Genevieve" in _ask(client, "who is Gen short for?")


def test_a_private_contacts_nickname_is_not_answered_while_locked(client, unlocked_vault, monkeypatch):
    _contact(client, "Quiet Quinn", is_private=True, also_called=["Zuzu"])
    monkeypatch.setattr(vault, "key", lambda: None)
    assert "Zuzu" not in _ask(client, "what is Quiet Quinn's nickname")


# ---- offered from the notes ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(("text", "offered"), [
    ("Genevieve, or Gen, came for tea", ["Gen"]),
    ("Genevieve (Gen) came for tea", ["Gen"]),
    ("Met Genevieve at the market. Everyone calls her Gen", ["Gen"]),
    ("Genevieve is known as Gen at work", ["Gen"]),
    ("Genevieve goes by Vivi", ["Vivi"]),
    ("Genevieve, Gen for short, is my cousin", ["Gen"]),
    ("Ask Genevieve, or Tom, about the tent", []),
    ("Genevieve (Leeds) came for tea", []),
    ("Met Genevieve and Priya. Everyone calls her Pri", []),
    ("Genevieve is called Away on business", []),
])
def test_what_a_note_calls_somebody_is_read(text, offered):
    assert [hit.name for hit in said_names.read(text, ["Genevieve"], others=["Priya", "Tom"])] == offered


def test_the_offer_is_on_the_person_and_the_contact_and_goes_once_taken(client, session):
    gen = _contact(client, "Genevieve")
    note = _note(client, "Met Genevieve at the market. Everyone calls her Gen")
    from tessellate.ai.entities import _find_or_create_entity
    from tessellate.entry.name_matching import mention

    person = _find_or_create_entity(session, "Genevieve", {})
    mention(session, person.id, [note])
    session.commit()
    want = [{"name": "Gen", "note_id": note, "said": "Everyone calls her Gen"}]
    page = client.get(f"/entities/{person.id}")
    assert page.json()["offered_names"] == want
    contact = client.get(f"/contacts/{gen}")
    assert contact.json()["offered_names"] == want
    client.post(f"/contacts/{gen}/names", json={"name": "Gen"})
    page = client.get(f"/entities/{person.id}")
    assert page.json()["offered_names"] == []


def test_a_name_somebody_else_has_is_not_offered(client, session):
    gen = _contact(client, "Genevieve")
    _contact(client, "Gen")
    note = _note(client, "Genevieve, or Gen, came for tea")
    from tessellate.ai.entities import _find_or_create_entity
    from tessellate.entry.name_matching import mention

    mention(session, _find_or_create_entity(session, "Genevieve", {}).id, [note])
    session.commit()
    contact = client.get(f"/contacts/{gen}")
    assert contact.json()["offered_names"] == []


def test_a_nickname_the_notes_give_answers_the_question(client):
    """With no model nothing has listed who the note names: its words are read all the same."""
    _contact(client, "Genevieve")
    _note(client, "Met Genevieve at the market. Everyone calls her Gen")
    assert "Gen" in _ask(client, "what is Genevieve's nickname")


def test_a_two_word_name_is_called_by_a_short_form_too():
    from tessellate.ai import nickname_words

    assert nickname_words.read("call Priya Rao Pri") == {"intent": "contact_nickname", "contact": "Priya Rao", "name": "Pri", "about": "Priya Rao"}
    for phoned in ("call Sarah Lee", "call Sarah Lee tomorrow", "call Sarah Lee Jones"):
        assert nickname_words.read(phoned) is None, phoned
