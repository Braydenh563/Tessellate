"""Characterisation of routes_documents.ai_edit (complexity seed L-world-class-916):
what each verb sends to the drafter, what it refuses and the shape of every answer."""

from __future__ import annotations

import pytest

from tessellate.ai import drafter

pytestmark = pytest.mark.usefixtures("app_state")

OFFLINE = "(offline)"


@pytest.fixture()
def rig(client, monkeypatch):
    calls = []
    state = {"thinking": "thought", "offline": False}

    def compose(prev, target, models, ollama, *, instruction):
        calls.append(("compose", prev, target, instruction))
        return "rewritten", state["thinking"]

    def compose_edit(text, models, ollama, *, instruction, verb, context=""):
        calls.append((verb, text, instruction, context))
        return {"write": "written", "remove": "removed"}[verb], state["thinking"]

    monkeypatch.setattr(drafter, "compose", compose)
    monkeypatch.setattr(drafter, "compose_document_edit", compose_edit)
    monkeypatch.setattr(drafter, "was_offline", lambda note: state["offline"])
    monkeypatch.setattr(drafter, "offline_message", lambda: "The AI is off.")
    doc = client.post("/documents", json={"title": "D", "content": "Body text."}).json()
    empty = client.post("/documents", json={"title": "E"}).json()

    def post(body, which=doc):
        return client.post(f"/documents/{which['id']}/ai-edit", json=body)

    return post, calls, state, empty


def test_edit_rewrites_the_whole_document_without_a_selection(rig):
    post, calls, _, _ = rig
    got = post({"instruction": "tighten"}).json()
    assert got == {
        "verb": "edit", "revised": "rewritten", "replaced_selection": False,
        "thinking": "thought", "message": "", "ollama_running": True,
    }
    assert calls == [("compose", "", "Body text.", "tighten")]


def test_edit_of_a_selection_sends_only_it_and_says_it_replaces_it(rig):
    post, calls, _, _ = rig
    got = post({"instruction": "tighten", "selection": "  Body  "}).json()
    assert got["replaced_selection"] is True and calls[0][2] == "Body"


def test_edit_needs_an_instruction(rig):
    post, calls, _, _ = rig
    res = post({"instruction": "  "})
    assert (res.status_code, res.json()["detail"]) == (400, "Say what you'd like changed.")
    assert calls == []


def test_write_inserts_after_the_selection_and_never_replaces_it(rig):
    post, calls, _, _ = rig
    got = post({"verb": "write", "instruction": "add a closing", "selection": "Body"}).json()
    assert got == {
        "revised": "written", "replaced_selection": False, "verb": "write",
        "thinking": "thought", "message": "", "ollama_running": True,
    }
    assert calls == [("write", "Body text.", "add a closing", "Body")]


def test_write_needs_an_instruction_even_on_an_empty_document(rig):
    post, _, _, empty = rig
    res = post({"verb": "write"}, empty)
    assert (res.status_code, res.json()["detail"]) == (400, "Say what to write.")
    written = post({"verb": "write", "instruction": "x"}, empty)
    assert written.status_code == 200


def test_remove_with_only_a_selection_gets_the_default_instruction(rig):
    post, calls, _, _ = rig
    got = post({"verb": "remove", "selection": "Body"}).json()
    assert got["verb"] == "remove" and got["revised"] == "removed" and got["replaced_selection"] is True
    assert calls == [("remove", "Body", "Remove this passage entirely.", "")]


def test_remove_with_neither_instruction_nor_selection_is_refused(rig):
    post, calls, _, _ = rig
    res = post({"verb": "remove"})
    assert (res.status_code, res.json()["detail"]) == (400, "Say what to remove, or select it first.")
    assert calls == []


def test_remove_by_instruction_alone_acts_on_the_whole_document(rig):
    post, calls, _, _ = rig
    got = post({"verb": "remove", "instruction": "the intro"}).json()
    assert got["replaced_selection"] is False and calls == [("remove", "Body text.", "the intro", "")]


def test_edit_and_remove_of_nothing_are_refused_before_their_own_checks(rig):
    post, _, _, empty = rig
    for verb in ("edit", "remove"):
        res = post({"verb": verb, "instruction": "x"}, empty)
        assert (res.status_code, res.json()["detail"]) == (400, "There's nothing to edit yet.")


def test_a_selection_stands_in_for_an_empty_document_for_edit(rig):
    post, calls, _, empty = rig
    res = post({"instruction": "x", "selection": "text"}, empty)
    assert res.status_code == 200
    assert calls[0][2] == "text"


@pytest.mark.parametrize("body", [{"instruction": "x"}, {"verb": "write", "instruction": "x"}, {"verb": "remove", "instruction": "x"}])
def test_an_offline_model_hides_the_thinking_and_says_so(rig, body):
    post, _, state, _ = rig
    state["offline"] = True
    got = post(body).json()
    assert got["thinking"] is None and got["message"] == "The AI is off." and got["ollama_running"] is False


def test_a_missing_document_is_a_404(rig, client):
    res = client.post("/documents/99999/ai-edit", json={"instruction": "x"})
    assert res.status_code == 404
