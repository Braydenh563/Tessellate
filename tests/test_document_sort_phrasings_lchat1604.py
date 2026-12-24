"""L-chat-1604: two more ways to sort the documents by words, model off: "list my documents by number of words,
highest to lowest" was taken for a find ("No document matches"), "my documents from most words to fewest" had no verb."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core import clock
from tests._clock import pin_clock

NOW = datetime(2026, 12, 6, 10, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


def _ask(client, question):
    text = ""
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": []}) as r:
        for line in r.iter_lines():
            if line.strip() and (e := json.loads(line))["type"] == "answer":
                text += e["delta"]
    return text


@pytest.mark.parametrize("ask", ["list my documents by number of words, highest to lowest", "my documents from most words to fewest"])
def test_most_words_first(client, ask):
    client.post("/documents", json={"title": "Lease", "content": "a b c d e f"})
    client.post("/documents", json={"title": "Brief", "content": "a b"})
    text = _ask(client, ask)
    assert text.index("Lease") < text.index("Brief") and "No document matches" not in text, text


def test_fewest_words_first_when_the_range_starts_low(client):
    client.post("/documents", json={"title": "Lease", "content": "a b c d e f"})
    client.post("/documents", json={"title": "Brief", "content": "a b"})
    text = _ask(client, "my documents from fewest words to most")
    assert text.index("Brief") < text.index("Lease"), text
