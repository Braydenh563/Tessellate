"""Asking the chat to do a thing, with no model: what the act tests share."""

from __future__ import annotations

import json


def events(client, question, history=None):
    body = {"question": question, "use_tools": True, "history": history or []}
    with client.stream("POST", "/chat/stream", json=body) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def said(turn) -> str:
    return " ".join(e["delta"] for e in turn if e["type"] == "answer")


def card(turn):
    return next((e for e in turn if e["type"] == "act"), None)


def ask(client, question, history=None):
    """(what the answer says, its card or None)."""
    turn = events(client, question, history)
    return said(turn), card(turn)


def run(client, steps):
    response = client.post("/chat/command/run", json={"steps": steps})
    assert response.status_code == 200, response.text
    return response.json()


def note(client, content, *tags) -> int:
    response = client.post("/entries", json={"content": content, "tags": list(tags)})
    assert response.status_code < 300, response.text
    return response.json()["id"]


def remind(client, sentence) -> None:
    line, act = ask(client, sentence)
    assert act, line
    run(client, act["steps"])
