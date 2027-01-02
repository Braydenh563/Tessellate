"""An attached note is what the answer is read from, and the trail names what was read (audit 1222 A1). Fake transport."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import attached_ask, composer_ask

SOURDOUGH = "Sourdough method\nUse 75% hydration and proof overnight."
BAKE = "Sourdough bake 14\nUsed 80% hydration, a bit slack."
LISBON = "Lisbon trip\nThe apartment is 940 euro for the week in May."
HARBOR = "Harbor project\nLaunch target is 14 March 2027."


@pytest.fixture(params=["model", "none"])
def either(request, app_state):
    return request.getfixturevalue("ai_client" if request.param == "model" else "client")


def _notes(client) -> dict:
    return {t: client.post("/entries", json={"content": t}).json()["id"] for t in (SOURDOUGH, BAKE, LISBON, HARBOR)}


def _ask(client, question, **fields):
    events = [json.loads(line) for line in client.post("/chat/stream", json={"question": question, **fields}).text.splitlines() if line.strip()]
    meta = next(e for e in events if e["type"] == "meta")
    trail = " ".join(step["text"] for e in events if e["type"] == "why" for step in e["lines"])
    return "".join(e.get("delta") or "" for e in events if e["type"] == "answer"), [r["id"] for r in meta["raw_results"]], trail


def test_a_question_the_attached_note_answers_reads_only_it(either):
    ids = _notes(either)
    said, read, trail = _ask(either, "what is the hydration", note_ids=[ids[SOURDOUGH]])
    assert read == [ids[SOURDOUGH]]
    assert "80%" not in said
    assert "Read only what you attached" in trail


def test_with_no_model_the_answer_is_the_attached_notes_own(client):
    ids = _notes(client)
    assert "75%" in _ask(client, "what is the hydration", note_ids=[ids[SOURDOUGH]])[0]


def test_a_question_it_does_not_answer_searches_and_the_trail_says_so(either):
    ids = _notes(either)
    _said, read, trail = _ask(either, "when is the launch", note_ids=[ids[LISBON]])
    assert read[0] == ids[LISBON] and ids[HARBOR] in read
    assert "Read only" not in trail
    assert "Read what you attached, then searched your notes" in trail


def test_an_attached_document_or_file_is_read_the_same_way(either):
    ids = _notes(either)
    document = either.post("/documents", json={"title": "Method", "content": SOURDOUGH}).json()["id"]
    _said, read, trail = _ask(either, "what is the hydration", document_ids=[document])
    assert read == [] and "Read only what you attached" in trail
    _said, read, trail = _ask(either, "when is the launch", document_ids=[document])
    assert ids[HARBOR] in read and "Read what you attached, then searched your notes" in trail


@pytest.mark.parametrize("question, only", [
    ("what is the hydration", True), ("who is going", True), ("how long is this", True), ("what does it cost", True), ("why is that", True),
    ("when is the launch", False), ("how does this compare with my other notes", False), ("what else do my notes say about hydration", False),
    ("search all my notes for hydration", False), ("what is related to this", False), ("is the hydration the same anywhere else", False),
])
def test_which_questions_are_about_the_attached_note(question, only):
    assert attached_ask.only(question, composer_ask.subject_terms(question), [SOURDOUGH]) is only


@pytest.mark.parametrize("question", ["when is she coming", "when is she coming?", "where is she coming from"])
def test_a_pronoun_is_the_attached_notes_person(client, question):
    june = client.post("/entries", json={"content": "June is visiting on the 14th of March from Leeds."}).json()["id"]
    client.post("/entries", json={"content": "Lunch with Rosa on Friday. She is coming from Leeds."})
    said, read, _trail = _ask(client, question, note_ids=[june])
    assert read == [june] and "Rosa" not in said, said


JUNE = "June is visiting on the 14th of March. Bringing Ray."
DANA = "Mum is coming on 14 March to see the garden with her friend Dana."


@pytest.mark.parametrize("note, question, wanted", [
    (JUNE, "when is she coming", "14th of March"),
    (JUNE, "who with", "Ray"),
    (DANA, "when is she coming", "14 March"),
    (DANA, "who with", "Dana"),
])
def test_an_elliptical_question_reads_the_attached_note(client, note, question, wanted):
    ident = client.post("/entries", json={"content": note}).json()["id"]
    said, _read, _trail = _ask(client, question, note_ids=[ident])
    assert wanted in said, said
    assert "nothing in these notes" not in said.lower() and "seem to be in the notes" not in said.lower(), said
    assert "about “she”" not in said and "(today)" not in said, said
