"""Pick the model by task (L-chat-280): opt-in, default off.

Every provider here is the fake transport; whether a real small model answers
a simple turn well is not verified by these tests.

Reads source text because the Settings switch is wiring between a static surface
and a preference call, with no behaviour short of driving the app: the test pins
the control, its help and the call that saves it.
"""

from __future__ import annotations

from pathlib import Path

from tessellate.ai import task_routing
from tessellate.core import deps
from tests._app_js import all_js_text

INSTALLED = [{"name": "qwen3.5:9b", "size": 1}, {"name": "llama3.2:latest", "size": 1}]
SIMPLE = "what jokes have I saved?"
COMPLEX = "Compare and summarize every joke I have saved, then draft a plan to share them?"


def test_complexity_scores_length_questions_code_and_tool_words():
    assert task_routing.task_complexity(SIMPLE) < task_routing.COMPLEX_AT
    assert task_routing.task_complexity(COMPLEX) >= task_routing.COMPLEX_AT
    assert task_routing.task_complexity("a" * 700) >= task_routing.COMPLEX_AT
    assert task_routing.task_complexity("one? two? three?") >= task_routing.COMPLEX_AT
    assert task_routing.task_complexity("") == 0


def test_pick_needs_two_chat_models_and_a_distinct_installed_utility():
    pick = task_routing.pick_model
    assert pick(SIMPLE, "qwen3.5:9b", "llama3.2", INSTALLED) == "llama3.2"
    assert pick(COMPLEX, "qwen3.5:9b", "llama3.2", INSTALLED) == ""
    assert pick(SIMPLE, "qwen3.5:9b", "llama3.2", INSTALLED[:1]) == ""
    assert pick(SIMPLE, "qwen3.5:9b", "", INSTALLED) == ""
    assert pick(SIMPLE, "qwen3.5:9b", "qwen3.5:9b", INSTALLED) == ""
    assert pick(SIMPLE, "qwen3.5:9b", "gone", INSTALLED) == ""
    # An embedding model is not a second chat model.
    embed = [INSTALLED[0], {"name": "nomic-embed-text", "size": 1}]
    assert pick(SIMPLE, "qwen3.5:9b", "nomic-embed-text", embed) == ""


def _ask(client, fake_ollama, question: str, **extra) -> str:
    client.post("/entries", json={"content": "a scarecrow joke I want to remember"})
    fake_ollama.chat_models.clear()
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, **extra}) as response:
        list(response.iter_lines())
    assert fake_ollama.chat_models, "the turn never reached the provider"
    return fake_ollama.chat_models[-1]


def _setup(fake_ollama, on: bool):
    fake_ollama.installed = list(INSTALLED)
    manager = deps.get_model_manager()
    manager.set_chat_model("qwen3.5:9b")
    manager.set_utility_model("llama3.2")
    deps.get_config().set_preference("pick_model_by_task", on)
    return manager


def test_default_is_off_and_todays_routing_is_unchanged(ai_client, fake_ollama):
    assert deps.get_config().get_preference("pick_model_by_task", False) is False
    assert ai_client.get("/preferences").json()["pick_model_by_task"] is False
    _setup(fake_ollama, False)
    assert _ask(ai_client, fake_ollama, SIMPLE) == "qwen3.5:9b"


def test_on_a_simple_turn_uses_the_utility_model_and_a_complex_one_the_chat_model(ai_client, fake_ollama):
    _setup(fake_ollama, True)
    assert _ask(ai_client, fake_ollama, SIMPLE) == "llama3.2"
    assert _ask(ai_client, fake_ollama, COMPLEX) == "qwen3.5:9b"


def test_a_regenerate_with_model_wins(ai_client, fake_ollama):
    _setup(fake_ollama, True)
    assert _ask(ai_client, fake_ollama, SIMPLE, model="qwen3.5:9b") == "qwen3.5:9b"


def test_a_pinned_feature_model_wins(ai_client, fake_ollama):
    manager = _setup(fake_ollama, True)
    manager.set_feature_model("chat", "qwen3.5:9b")
    assert _ask(ai_client, fake_ollama, SIMPLE) == "qwen3.5:9b"


def test_one_installed_chat_model_changes_nothing(ai_client, fake_ollama):
    _setup(fake_ollama, True)
    fake_ollama.installed = INSTALLED[:1]
    assert _ask(ai_client, fake_ollama, SIMPLE) == "qwen3.5:9b"


def test_the_switch_is_a_settings_control_with_help():
    js = all_js_text()
    assert 'setPreference("pick_model_by_task"' in js
    assert '$("pref-pick-model-by-task").checked' in js
    html = (Path(__file__).resolve().parents[1] / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert 'id="pref-pick-model-by-task"' in html
    assert 'data-help-for="pick-model-by-task-help"' in html
    assert "Pick the model by task" in html
