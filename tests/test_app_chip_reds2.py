"""The chip that asks the app instead: kept on a question the app could have meant, gone from a ranked count of the
notebook's own tags. Read through POST /chat/stream."""

from __future__ import annotations

import json

import pytest


def _asks(client, question):
    for i, tag in enumerate(["rent", "rent", "subs"]):
        client.post("/entries", json={"content": f"note {i} about things", "tags": [tag]})
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    offers = [o for e in events if e.get("offer") for o in (e["offer"], *(e["offer"].get("also") or []))]
    asks = [a for o in offers for a in o.get("asks") or []] + [a for e in events for a in e.get("next") or []]
    return list(dict.fromkeys(a for a in asks if a.endswith(", in the app?")))


@pytest.mark.parametrize("question", ["where are my tags", "what are my tags", "what are my most used tags", "what are my categories", "how many categories can I have", "how many tags can a note have", "what are my spaces"])
def test_the_app_chip_is_offered(client, question):
    assert _asks(client, question) == [f"{question[0].upper()}{question[1:]}, in the app?"]


def test_a_ranked_count_offers_no_app_chip(client):
    assert not _asks(client, "what are my most common tags")
