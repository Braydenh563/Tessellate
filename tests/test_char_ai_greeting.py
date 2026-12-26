"""Characterisation of routes_insights._ai_greeting (complexity seed L-world-class-916):
the prompt it builds (named or not, persona, true fact) and how the reply's name is settled."""

from __future__ import annotations

import pytest

from tessellate.api import routes_insights as ri

FALLBACK = {"greeting": "Handwritten", "punctuation": ".", "append_name": False, "source": "composed"}


class _Config:
    def __init__(self, **prefs):
        self.prefs = prefs

    def get_preference(self, key, default=None):
        return self.prefs.get(key, default)


class _Models:
    def utility_model(self):
        return "util"


class _Ollama:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def chat(self, model, messages, mode=None):
        self.calls.append((model, messages))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture()
def rig(monkeypatch):
    monkeypatch.setattr(ri.deps, "get_model_manager", _Models)
    monkeypatch.setattr(ri.librarian, "resolve_persona_prompt", lambda name, config: f"PERSONA[{name}]" if config.prefs.get("p") else None)
    monkeypatch.setattr(ri.random, "random", lambda: 0.0)
    monkeypatch.setattr(ri.random, "choice", lambda seq: seq[0])


def _greet(reply, name="Brayden", fallback=FALLBACK, **prefs):
    ollama = _Ollama(reply)
    out = ri._ai_greeting(_Config(display_name=name, **prefs), ollama, "morning", fallback)
    return out, ollama


def _ai(phrase, append_name, mark="."):
    return {"greeting": phrase, "punctuation": mark, "append_name": append_name, "source": "ai", "fact": None}


def test_a_named_request_names_the_person_in_the_ask_and_the_prompt(rig):
    out, ollama = _greet({"content": "Good morning, Brayden."})
    model, messages = ollama.calls[0]
    assert model == "util" and [m["role"] for m in messages] == ["system", "user"]
    assert messages[1]["content"] == "It is morning. Greet Brayden."
    assert messages[0]["content"].startswith(
        ri.GREETING_PROMPT_NAMED.format(block="morning", name="Brayden", flavour=ri.GREETING_FLAVOURS[0])
    )
    assert out == _ai("Good morning, Brayden", False)


def test_an_unnamed_request_when_the_chance_fails_or_no_name_is_saved(rig, monkeypatch):
    monkeypatch.setattr(ri.random, "random", lambda: 0.99)
    out, ollama = _greet({"content": "Time to write."})
    assert ollama.calls[0][1][1]["content"] == "It is morning. Greet me."
    assert ollama.calls[0][1][0]["content"].startswith(ri.GREETING_PROMPT.format(block="morning", flavour=ri.GREETING_FLAVOURS[0]))
    assert out == _ai("Time to write", False)
    monkeypatch.setattr(ri.random, "random", lambda: 0.0)
    _, ollama = _greet({"content": "Time to write."}, name="")
    assert ollama.calls[0][1][1]["content"] == "It is morning. Greet me."


FACT = {"kind": "overdue", "text": "Standup was due yesterday."}


def test_the_true_fact_and_the_persona_are_added_in_order(rig):
    """L-chat-955: the model is handed the notebook's one fact, not the composed hello."""
    composed = {**FALLBACK, "source": "composed", "fact": FACT}
    _, ollama = _greet({"content": "Hello, and standup was due yesterday."}, fallback=composed, p=True, dashboard_persona=" Pirate ")
    system = ollama.calls[0][1][0]["content"]
    assert system.startswith("PERSONA[Pirate] ") and system.endswith(ri._true_fact(composed)) and "Standup was due yesterday." in system


def test_a_reply_is_kept_only_if_it_names_the_fact_and_is_no_question_and_is_short(rig):
    composed = {**FALLBACK, "source": "composed", "fact": FACT}
    kept = _greet({"content": "Good morning, and standup was due yesterday."}, fallback=composed)[0]
    assert kept["source"] == "ai" and kept["fact"] is None
    for bad in ("Good morning.", "Was standup due yesterday?", "Good morning, and standup was due yesterday so please do look at it now."):
        assert _greet({"content": bad}, fallback=composed)[0] is composed, bad


def test_without_a_fact_the_model_is_asked_for_a_plain_hello(rig):
    _, ollama = _greet({"content": "Hello there."})
    assert "plain hello" in ollama.calls[0][1][0]["content"]


def test_a_blank_dashboard_persona_is_none(rig):
    _, ollama = _greet({"content": "Hello there."}, p=True, dashboard_persona="  ")
    assert ollama.calls[0][1][0]["content"].startswith("PERSONA[None] ")


def test_a_failing_model_or_unusable_reply_is_the_fallback(rig):
    assert _greet(RuntimeError("down"))[0] is FALLBACK
    assert _greet({"content": ""})[0] is FALLBACK
    assert _greet("not a dict")[0] is FALLBACK


def test_a_greeting_without_the_name_asks_the_frontend_to_append_it(rig):
    assert _greet({"content": "Good morning."})[0] == _ai("Good morning", True)


def test_a_lowercased_name_is_normalised_and_not_appended(rig):
    assert _greet({"content": "Good morning, brayden."})[0] == _ai("Good morning, Brayden", False)


def test_a_misspelt_name_is_repaired_and_not_appended(rig):
    assert _greet({"content": "Good morning, Braden."})[0] == _ai("Good morning, Brayden", False)


def test_a_question_reply_is_the_fallback(rig):
    """L-chat-955: a greeting asks nothing (it was allowed to before)."""
    assert _greet({"content": "Good morning, Braden?"})[0] is FALLBACK


def test_the_name_twice_is_the_fallback(rig):
    assert _greet({"content": "Brayden, nice to meet you, Brayden."})[0] is FALLBACK


def test_a_stranger_is_the_fallback_and_so_is_any_name_when_none_is_saved(rig):
    assert _greet({"content": "Good evening, Dave."})[0] is FALLBACK
    assert _greet({"content": "Good evening, Dave."}, name="")[0] is FALLBACK


def test_with_no_saved_name_a_nameless_greeting_is_kept_and_not_appended(rig):
    assert _greet({"content": "Time to write."}, name="")[0] == _ai("Time to write", False)
