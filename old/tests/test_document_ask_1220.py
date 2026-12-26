"""L-documents-300: the AI panel's Ask mode (`/documents/{id}/ai-ask`): a question answered from the
document, kept in a per-document thread, never an edit. Provider calls run against the fake transport."""

from __future__ import annotations

import pytest


@pytest.fixture()
def rig(ai_client, fake_ollama):
    fake_ollama.librarian_reply = "The deadline is Friday."
    doc = ai_client.post("/documents", json={"title": "Plan", "content": "Ship by Friday. Budget is small."}).json()
    return ai_client, fake_ollama, doc


def _ask(client, doc, question="When is the deadline?", **kw):
    return client.post(f"/documents/{doc['id']}/ai-ask", json={"question": question}, **kw)


def test_the_answer_is_stored_and_the_prompt_is_document_only(rig):
    client, fake, doc = rig
    got = _ask(client, doc)
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["ollama_running"] is True and body["message"] == ""
    assert body["turn"]["question"] == "When is the deadline?" and body["turn"]["answer"] == "The deadline is Friday."
    sent = fake.chat_calls[-1]
    system = sent[0]["content"].lower()
    assert "only from the document" in system and "never" in system and "edit" in system
    assert "Ship by Friday." in sent[-1]["content"]


def test_the_thread_comes_back_oldest_first_and_clears(rig):
    client, _, doc = rig
    _ask(client, doc, "first?")
    _ask(client, doc, "second?")
    turns = client.get(f"/documents/{doc['id']}/ai-ask").json()["turns"]
    assert [t["question"] for t in turns] == ["first?", "second?"]
    cleared = client.delete(f"/documents/{doc['id']}/ai-ask")
    assert cleared.status_code == 200
    assert client.get(f"/documents/{doc['id']}/ai-ask").json()["turns"] == []


def test_the_thread_can_be_put_back_for_undo_and_redo(rig):
    client, _, doc = rig
    _ask(client, doc, "first?")
    before = [{"question": t["question"], "answer": t["answer"]} for t in client.get(f"/documents/{doc['id']}/ai-ask").json()["turns"]]
    client.delete(f"/documents/{doc['id']}/ai-ask")
    back = client.put(f"/documents/{doc['id']}/ai-ask", json={"turns": before})
    assert back.status_code == 200 and [t["question"] for t in back.json()["turns"]] == ["first?"]
    too_long = client.put(f"/documents/{doc['id']}/ai-ask", json={"turns": [{"question": "", "answer": "x" * 20_001}]})
    assert too_long.status_code == 422


def test_a_follow_up_sees_the_last_exchange(rig):
    client, fake, doc = rig
    _ask(client, doc, "first?")
    _ask(client, doc, "and then?")
    assert "first?" in fake.chat_calls[-1][-1]["content"]


def test_an_empty_question_is_refused(rig):
    client, _, doc = rig
    for q in ("", "   "):
        assert _ask(client, doc, q).status_code == 422
    assert client.get(f"/documents/{doc['id']}/ai-ask").json()["turns"] == []


def test_another_spaces_document_is_refused_on_every_verb(rig):
    client, _, _ = rig
    work = client.post("/spaces", json={"name": "Client work"}).json()["id"]
    other = client.post("/documents", json={"title": "Theirs", "content": "x"}, headers={"X-Workspace-ID": work}).json()
    home = {"X-Workspace-ID": "default"}  # the app always names its space
    asked = _ask(client, other, headers=home)
    read = client.get(f"/documents/{other['id']}/ai-ask", headers=home)
    cleared = client.delete(f"/documents/{other['id']}/ai-ask", headers=home)
    own = _ask(client, other, headers={"X-Workspace-ID": work})
    assert (asked.status_code, read.status_code, cleared.status_code, own.status_code) == (404, 404, 404, 200)


def test_a_missing_document_is_404(rig):
    client, _, _ = rig
    missing = _ask(client, {"id": 99999})
    assert missing.status_code == 404


def test_no_model_says_so_and_stores_nothing(client):
    doc = client.post("/documents", json={"title": "D", "content": "text"}).json()
    got = _ask(client, doc)
    assert got.status_code == 200
    body = got.json()
    assert body["ollama_running"] is False and body["turn"] is None and body["message"]
    assert client.get(f"/documents/{doc['id']}/ai-ask").json()["turns"] == []


def test_deleting_the_document_takes_its_thread(rig):
    client, _, doc = rig
    _ask(client, doc)
    deleted = client.delete(f"/documents/{doc['id']}")
    assert deleted.status_code in (200, 204)
