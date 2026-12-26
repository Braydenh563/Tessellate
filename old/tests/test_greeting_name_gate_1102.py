"""L-chat-1102: a `{name}` prompt asks for the name, and the sentence still decides whether it reads with one."""
from __future__ import annotations

import pytest

from tessellate.api import routes_insights


@pytest.fixture
def greet(ai_client, monkeypatch):
    monkeypatch.setattr(routes_insights.backend_hint, "running", lambda _ollama: False)
    ai_client.put("/preferences", json={"personas": [{"name": "Named", "prompt": "Greet {name} warmly."}], "dashboard_persona": "Named", "display_name": "Sam"})

    def ask(phrase: str, mark: str = ".") -> dict:
        monkeypatch.setattr(routes_insights, "_composed_greeting", lambda *_a, **_k: (phrase, mark, "composed", True, True, None))
        return ai_client.get("/insights/greeting?block=morning").json()

    return ask


@pytest.mark.parametrize("phrase", ["I am so glad you came", "Your notes are waiting and the streak is four days", "Let's see what today holds", "Four notes this week, and you are on a roll"])
def test_a_clause_sentence_never_takes_the_name_a_prompt_asked_for(greet, phrase):
    assert greet(phrase)["append_name"] is False, phrase


@pytest.mark.parametrize("phrase", ["Good morning", "Welcome back", "Good to see you this morning", "Hello again"])
def test_a_greeting_that_reads_with_the_name_takes_it(greet, phrase):
    body = greet(phrase)
    assert body["append_name"] is True and body["greeting"] == phrase, body


def test_a_question_never_takes_the_name_even_when_asked_for(greet):
    assert greet("Good morning", "?")["append_name"] is False
