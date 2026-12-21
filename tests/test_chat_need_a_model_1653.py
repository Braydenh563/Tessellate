"""L-chat-1653: 'do I need a model?' went to the notes that hold the word
'model' ('I found no mention of model'); it is the Models Guide topic's."""

import pytest

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize("question", ["do I need a model?", "do I need an AI model", "do I have to use a model"])
def test_the_models_topic_answers(client, session, monkeypatch, question):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, question)["text"]
    assert "IaaS" not in said and "no mention" not in said, said
    assert "model" in said.lower() and ("Settings" in said or "without" in said.lower() or "no model" in said.lower()), said
