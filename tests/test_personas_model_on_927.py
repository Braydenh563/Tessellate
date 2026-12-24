"""The personas phrasings reach the same setting card with a model on (L-chat-927, decision 75)."""
import json

import pytest


def _steps(client, question):
    events = []
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return [s for e in events if e.get("type") == "act" for s in e.get("steps", [])]


@pytest.mark.parametrize("question", ["turn personas off", "personas off"])
def test_personas_off_with_a_model_on_sets_personas_off_true(ai_client, question):
    #: SETTINGS["personas"] is inverted on purpose: the setting is `personas_off`, so "off" stores True.
    steps = _steps(ai_client, question)
    assert any(s["arguments"].get("key") == "personas_off" and s["arguments"].get("value") is True for s in steps)
