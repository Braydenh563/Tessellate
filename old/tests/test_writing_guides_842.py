"""Source text: the last test reads the composer, the doc AI panel and the
writing room's wiring, since the suite cannot open a browser; the rest drive
the routes and the module.

Writing guides (L-chat-842, BACKLOG BL-96-4): curated instructions the AI
writes to, offered when a request fits one, attached by name, read by the
server."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.ai import context, writing_guides
from tests._app_js import app_js_text, documents_text, index_html_text

pytestmark = pytest.mark.usefixtures("app_state")


def _config(guides=None):
    prefs = {"writing_guides": guides or []}
    return SimpleNamespace(get_preference=lambda key, default=None: prefs.get(key, default))


def test_offer_names_the_guide_a_request_fits_and_none_for_a_question():
    cfg = _config()
    assert writing_guides.offer("write my assignment on the French revolution", cfg, []) == ["Assignment"]
    assert writing_guides.offer("draw a flowchart of the login steps", cfg, []) == ["Diagram"]
    assert writing_guides.offer("what is an assignment", cfg, []) == []
    #: An attached guide is not offered twice.
    assert writing_guides.offer("write my assignment on the French revolution", cfg, ["Assignment"]) == []


def test_a_stored_guide_with_a_builtin_name_replaces_it_and_validation_dedupes():
    own = {"name": "assignment", "when": "essay", "body": "Use my school's house style.", "examples": "", "use_examples": False}
    cleaned = writing_guides.validated([own, {**own, "body": "Second wins."}])
    assert len(cleaned) == 1 and cleaned[0]["body"] == "Second wins."
    names = [g["name"].lower() for g in writing_guides.catalog(_config(cleaned))]
    assert names.count("assignment") == 1
    picked = writing_guides.chosen(_config(cleaned), ["Assignment"])
    assert picked and picked[0]["body"] == "Second wins."


def test_examples_go_in_only_when_asked_and_the_block_is_cut_to_the_window():
    guide = {"name": "Lab", "when": "lab report", "body": "Aim, method, results.", "examples": "EXAMPLE-TEXT", "use_examples": False}
    assert "EXAMPLE-TEXT" not in writing_guides.with_guides("", ["Lab"], _config([guide]))
    on = {**guide, "use_examples": True}
    assert "EXAMPLE-TEXT" in writing_guides.with_guides("", ["Lab"], _config([on]))
    big = {**guide, "body": "x" * 2000, "examples": "y" * 2000, "use_examples": True}
    assert len(writing_guides.block([big], 2048)) <= context.guide_chars(2048)
    assert context.guide_chars(2048) < context.guide_chars(32768)


def test_with_guides_keeps_the_persona_and_adds_nothing_for_no_guide():
    assert writing_guides.with_guides("Be kind.", [], _config()) == "Be kind."
    assert writing_guides.with_guides(None, ["No such guide"], _config()) is None
    text = writing_guides.with_guides("Be kind.", ["LaTeX"], _config())
    assert text.startswith("Be kind.\n\n") and "LaTeX" in text


def test_guides_routes_list_the_catalog_and_offer(client):
    got = client.get("/guides").json()
    assert {"Assignment", "LaTeX", "Diagram", "Meeting notes"} <= {g["name"] for g in got["guides"]}
    assert got["max_attached"] == 3
    offer = client.get("/guides/offer", params={"text": "write my assignment on the moon landing"}).json()
    assert offer == {"offer": ["Assignment"]}


def test_a_saved_guide_round_trips_through_preferences(client):
    guide = {"name": "Lab report", "when": "lab report", "body": "Aim, method, results, discussion.",
             "examples": "", "use_examples": False}
    saved = client.put("/preferences", json={"writing_guides": [guide]})
    assert saved.status_code == 200
    prefs = client.get("/preferences").json()
    assert prefs["writing_guides"][0]["name"] == "Lab report"
    listed = client.get("/guides").json()["guides"]
    assert "Lab report" in {g["name"] for g in listed}
    too_many = [{**guide, "name": f"G{i}"} for i in range(writing_guides.MAX_GUIDES + 1)]
    refused = client.put("/preferences", json={"writing_guides": too_many})
    assert refused.status_code == 422


def test_the_writing_room_sends_the_guide_to_the_model(ai_client, fake_ollama):
    fake_ollama.librarian_reply = "A draft."
    ai_client.post("/drafts/compose", json={"thoughts": "the moon landing", "guides": ["Assignment"]})
    system = fake_ollama.chat_calls[-1][0]["content"]
    assert "Assignment" in system
    ai_client.post("/drafts/compose", json={"thoughts": "the moon landing"})
    assert "Assignment" not in fake_ollama.chat_calls[-1][0]["content"]


def test_a_doc_ai_edit_carries_the_guide_in_its_instruction(client, monkeypatch):
    from tessellate.ai import drafter

    seen = []
    monkeypatch.setattr(drafter, "compose", lambda prev, target, models, ollama, *, instruction: (seen.append(instruction), ("ok", None))[1])
    monkeypatch.setattr(drafter, "was_offline", lambda note: False)
    doc = client.post("/documents", json={"title": "D", "content": "Body."}).json()
    client.post(f"/documents/{doc['id']}/ai-edit", json={"instruction": "tighten", "guides": ["LaTeX"]})
    assert seen[-1].startswith("tighten\n\n") and "LaTeX" in seen[-1]


def test_a_chat_turn_puts_the_guide_after_the_persona():
    manager = SimpleNamespace(chat_model=lambda: "m")
    ollama = SimpleNamespace(usable_context=lambda m: 8192)
    got = writing_guides.for_turn("Persona text.", ["Meeting notes"], ollama, manager)
    assert got.startswith("Persona text.\n\n") and "Meeting notes" in got
    assert writing_guides.for_turn("Persona text.", [], ollama, manager) == "Persona text."


def test_the_composer_doc_panel_and_writing_room_send_guides():
    app = app_js_text() + documents_text()
    html = index_html_text()
    assert "guides: [...chatGuides.attached]" in app
    assert "body.guides" in app
    assert 'id="chat-guide-attachments"' in html
    assert 'id="doc-ai-guide"' in html and 'id="draft-guide"' in html
    assert 'fillGuideSelect($("doc-ai-guide"))' in app and 'fillGuideSelect($("draft-guide"))' in app
    assert "chatGuides.offer(" in app
