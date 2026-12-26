"""Composer or model, chosen once and kept (L-chat-3651).

The owner, 2026-12-26: "cant change between models and composer now". The only
way to the composer was a one-answer regenerate, so a person with a model
running could not have the Chat tab answer in the app's own words.
"""

from __future__ import annotations

import json

import pytest

from tessellate.ai import model_manager as mm
from tessellate.core import deps


def _choose(client, name, feature="chat"):
    return client.post("/models/feature-model", json={"feature": feature, "name": name})


def _stream(client, **body) -> list[dict]:
    with client.stream("POST", "/chat/stream", json=body) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _said(events) -> str:
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


@pytest.fixture
def composing(ai_client):
    ai_client.post("/entries", json={"content": "Pottery class is on Thursdays."})
    assert _choose(ai_client, mm.COMPOSER_ONLY).status_code == 200
    return ai_client


def test_the_choice_is_kept_and_no_model_runs(composing, fake_ollama):
    before = len(fake_ollama.chat_models)
    for _ in range(2):
        assert "Thursday" in _said(_stream(composing, question="when is pottery class?"))
    assert "Thursday" in composing.post("/chat", json={"question": "when is pottery class?"}).json()["ai_response"]
    assert len(fake_ollama.chat_models) == before


@pytest.mark.parametrize("question", ["hello", "what can you do?", "thanks", "translate good morning into French", "what is 12 * 9", "write a poem about rain", "which model are you?", "who are you?", "is ollama running", "how do I connect a model"])
def test_every_kind_of_turn_keeps_to_it_and_none_says_no_model_is_connected(composing, fake_ollama, question):
    """One is connected: the person chose not to use it."""
    before = len(fake_ollama.chat_models)
    said = _said(_stream(composing, question=question))
    assert said.strip()
    assert len(fake_ollama.chat_models) == before
    low = said.lower()
    assert "no model is connected" not in low and "connect a model" not in low and "no model running" not in low, said


def test_asked_which_model_it_says_one_is_there_and_not_asked(composing):
    said = _said(_stream(composing, question="which model are you using?"))
    assert "composer is chosen" in said and deps.get_model_manager().chat_model() in said and "Model menu" in said


def test_a_model_named_for_one_answer_still_wins(composing, fake_ollama):
    composing.post("/chat", json={"question": "when is pottery class?", "model": "other-model:7b"})
    assert fake_ollama.chat_models[-1] == "other-model:7b"


def test_choosing_a_model_ends_it(composing, fake_ollama):
    assert _choose(composing, "").status_code == 200
    before = len(fake_ollama.chat_models)
    _stream(composing, question="when is pottery class?", use_tools=False)
    assert len(fake_ollama.chat_models) > before


def test_the_row_says_composer_and_still_names_the_model_a_skill_would_use(composing):
    row = next(r for r in composing.get("/models/status").json()["feature_models"] if r["key"] == "chat")
    assert row["override_kind"] == "composer" and row["override_value"] is None and row["overridden"] is True
    assert row["composer"] is True
    assert row["model"] == row["inherits"] and not row["model"].startswith("__")


def test_the_ask_box_is_left_to_its_own_switch(composing, fake_ollama):
    before = len(fake_ollama.chat_models)
    _stream(composing, question="when is pottery class?", notes_only=True, use_tools=False)
    assert len(fake_ollama.chat_models) > before


@pytest.mark.parametrize("feature", [f.key for f in mm.FEATURES if not f.composer])
def test_a_feature_that_needs_a_model_refuses_it(ai_client, feature):
    refused = _choose(ai_client, mm.COMPOSER_ONLY, feature)
    assert refused.status_code == 400 and "without a model" in refused.json()["detail"]
    assert deps.get_model_manager().feature_override(feature) == ""


def test_it_can_be_chosen_with_no_server(client):
    assert _choose(client, mm.COMPOSER_ONLY).status_code == 200
    assert deps.get_model_manager().composes("chat")


def test_every_line_the_composer_has_about_connecting_a_model_is_said_as_a_choice():
    """Read from the sources, so a line added tomorrow is held to it too."""
    import re
    from pathlib import Path

    from tessellate.api import composer_choice

    ai = Path(mm.__file__).parent
    found = 0
    for path in [ai / "capability.py", *ai.glob("composer*.py")]:
        for said in re.findall(r'"([^"\\\n]*(?:onnect (?:a model|one)|odel (?:is )?(?:connected|running))[^"\\\n]*)"', re.sub(r'"""[\s\S]*?"""|(?m:#.*$)', "", path.read_text(encoding="utf-8"))):
            if re.search(r"With (?:the|your) model|A model is connected", said):
                continue  # said only while one answers
            found += 1
            assert not re.search(r"onnect (?:a model|one)\b|[Nn]o model (?:is )?(?:connected|running)", composer_choice.say(said)), (path.name, said)
    assert found > 10


def test_a_notes_own_words_are_never_changed():
    from tessellate.api import composer_choice

    meta = json.dumps({"type": "meta", "raw_results": [{"id": 1}]}) + "\n"
    answer = json.dumps({"type": "answer", "delta": "Connect a model in Settings, Models."}) + "\n"
    assert list(composer_choice.lines(True, [meta, answer])) == [meta, answer]


def test_a_model_can_be_chosen_as_the_server_goes_away(client, monkeypatch):
    """The list came back empty while the app still believed the server up: the choice was refused with a 400."""
    from tessellate.ai.ollama_client import OllamaClient, OllamaError

    answers = iter([True, False])
    monkeypatch.setattr(OllamaClient, "is_running", lambda self: next(answers, False))

    def gone(self):
        raise OllamaError("closed")

    monkeypatch.setattr(OllamaClient, "list_models", gone)
    assert _choose(client, "llama3.2:latest").status_code == 200


def test_every_picker_offers_the_composer_from_one_place():
    """Its value comes from the server and its words from `featureModels`, so the pickers cannot disagree."""
    from tests._app_js import JS_DIR

    for name in ("ai-tools.js", "feature-model-sheet.js", "settings-controls-panes.js"):
        source = (JS_DIR / name).read_text()
        assert "featureModels.option()" in source or "featureModels.composerLabel" in source, name
        assert mm.COMPOSER_ONLY not in source, name
