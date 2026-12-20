"""A model's category name goes through the bar (L-general-600, 601, 619).

A name the notebook lacks is a proposal chip, never a write; a name is cleaned
by one rule for every writer; "Uncategorised" from a model is no answer.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from tessellate.ai import janitor
from tessellate.entry import cleantext
from tessellate.api.app import create_app
from tessellate.core import deps
from tessellate.core.database import Category
from tessellate.entry import manager
from tests.fakes import FakeEmbeddingService, FakeOllama

WORK = "Quarterly planning meeting with the team about the budget"


class _Says(FakeOllama):
    answer = ""

    def _reply_text(self, messages):
        if "filing assistant" in messages[0]["content"].lower():
            self.chat_calls.append(messages)
            return self.answer
        return super()._reply_text(messages)


def _client(answer: dict):
    ollama = _Says(running=True)
    ollama.answer = json.dumps(answer)
    deps.override_ai(ollama=ollama, embeddings=FakeEmbeddingService(available=False))
    return TestClient(create_app())


def _names(session):
    session.expire_all()
    return {c.name for c in session.query(Category).all()}


# --- 601: one cleaning rule -------------------------------------------------------


@pytest.mark.parametrize("raw,clean", [
    ("<b>x</b>", "x"),
    ("<img src=x onerror=alert(1)> Trips", "Trips"),
    ("  Big \t plans\x00 ", "Big plans"),
    ("Q<3", "Q3"),
])
def test_clean_category_name_strips_markup_and_controls(raw, clean):
    assert manager.clean_category_name(raw) == clean


def test_clean_category_name_caps_the_length():
    assert len(manager.clean_category_name("A" * 300)) == cleantext.CATEGORY_NAME_MAX == 40


@pytest.mark.parametrize("raw", ["", "   ", "<>", "Uncategorised", "uncategorized", " UNCATEGORISED ", None])
def test_clean_category_name_refuses_junk_and_uncategorised(raw):
    assert manager.clean_category_name(raw) is None


def test_the_category_route_cleans_the_name(session, app_state):
    client = _client({"category": "x"})
    entry = client.post("/entries", json={"content": "plain note", "category": "Keep"}).json()
    client.put(f"/entries/{entry['id']}/category", json={"category": "<b>x</b>" + "y" * 150})
    names = _names(session)
    assert not any("<" in n or len(n) > 40 for n in names)


# --- 600: a missing category is a proposal, never a write ---------------------------


def test_a_models_new_category_is_proposed_not_created(session, app_state):
    client = _client({"category": "Miscellaneous Stuff", "confidence": 95})
    created = client.post("/entries", json={"content": WORK}).json()
    status = client.get(f"/entries/{created['id']}/filing").json()
    assert "Miscellaneous Stuff" not in _names(session)
    assert status["category"] == manager.UNCATEGORISED
    assert status["proposal"] and status["proposal"]["name"] == "Miscellaneous Stuff"


def test_a_models_known_category_is_still_filed(session, app_state):
    session.add(Category(name="Work"))
    session.commit()
    client = _client({"category": "work", "confidence": 90})
    created = client.post("/entries", json={"content": WORK}).json()
    assert created["category"] == "Work"


def test_a_models_dirty_name_is_cleaned_before_it_is_proposed(session, app_state):
    client = _client({"category": "<img src=x onerror=alert(1)> " + "A" * 300})
    created = client.post("/entries", json={"content": WORK}).json()
    status = client.get(f"/entries/{created['id']}/filing").json()
    name = status["proposal"]["name"]
    assert "<" not in name and len(name) <= 40
    assert not any("<" in n or len(n) > 40 for n in _names(session))


# --- 619: Uncategorised from a model is no answer -------------------------------------


def test_a_model_uncategorised_is_not_a_model_filing(session, app_state):
    client = _client({"category": "Uncategorised", "confidence": 31})
    created = client.post("/entries", json={"content": "zork blip wham"}).json()
    status = client.get(f"/entries/{created['id']}/filing").json()
    assert status["filed_by"] != "ai"
    assert status["filing_state"] != manager.AUTO_FILED
    assert status["ai_confidence"] == 0 or status["filed_by"] == "words"
    assert status["proposal"] is None


def test_ask_llm_reports_no_answer_for_uncategorised(session, app_state):
    ollama = _Says(running=True)
    ollama.answer = '{"category": "uncategorized", "confidence": 80}'
    got = janitor._ask_llm(session, WORK, deps.get_model_manager(), ollama)
    assert got == (manager.UNCATEGORISED, 0, "none")


# --- 600 follow-up: the proposal is kept with the note --------------------------------


def _proposal(client, entry_id):
    return client.get(f"/entries/{entry_id}/filing").json()["proposal"]


def test_a_proposal_survives_an_app_state_reset(session, app_state):
    client = _client({"category": "Miscellaneous Stuff", "confidence": 95})
    created = client.post("/entries", json={"content": WORK}).json()
    assert _proposal(client, created["id"])["name"] == "Miscellaneous Stuff"
    deps.reset_app_state()  # a restart: every in-memory singleton gone, the data folder kept
    again = _client({"category": "x"})
    assert _proposal(again, created["id"])["name"] == "Miscellaneous Stuff"


def test_taking_the_chip_makes_and_applies_the_category(session, app_state):
    client = _client({"category": "Miscellaneous Stuff", "confidence": 95})
    created = client.post("/entries", json={"content": WORK}).json()
    name = _proposal(client, created["id"])["name"]
    client.post("/categories/move", json={"entry_ids": [created["id"]], "category": name})
    assert name in _names(session)
    status = client.get(f"/entries/{created['id']}/filing").json()
    assert status["category"] == name and status["proposal"] is None


def test_filing_it_elsewhere_clears_the_proposal(session, app_state):
    client = _client({"category": "Miscellaneous Stuff", "confidence": 95})
    created = client.post("/entries", json={"content": WORK}).json()
    client.post("/categories/move", json={"entry_ids": [created["id"]], "category": "Elsewhere"})
    client.post("/categories/move", json={"entry_ids": [created["id"]], "category": manager.UNCATEGORISED})
    assert _proposal(client, created["id"]) is None
