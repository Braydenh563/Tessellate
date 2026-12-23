"""Source text: the sentence the page sends is read from wiring.js so the two cannot drift.

Plan mode's own sentence is for the model, never read as part of the request (L-chat-876).

It rode along into the app's reader: "change my note so it says X" offered to
write X and the planning sentence into the note.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from tessellate.api.chat_request import ChatRequest

_WIRING = Path(__file__).resolve().parents[1] / "frontend" / "js" / "wiring.js"


def _plan_sentence() -> str:
    """`PLAN_PREFIX` as the page sends it."""
    said = re.search(r"const PLAN_PREFIX =(.*?);\n", _WIRING.read_text(encoding="utf-8"), re.S)
    return "".join(re.findall(r'"([^"]*)"', said.group(1)))


def test_the_readers_get_the_words_without_the_plan_sentence():
    words = "Change my Shed repair note so it says call the roofer on Friday"
    typed = f"{words}\n\n{_plan_sentence()}"
    body = ChatRequest(question=typed)
    assert body.question == words
    assert body.raw_question == typed  # the model and the saved turn still get it


def test_a_block_after_the_sentence_is_kept():
    body = ChatRequest(question=f"Tidy this\n\n{_plan_sentence()}\n\nSelected: the roof leaks")
    assert "Plan this" not in body.question and "Selected: the roof leaks" in body.question


def test_an_edit_in_plan_mode_writes_only_what_was_asked(client):
    note = client.post("/entries", json={"content": "# Shed repair\n\nThe shed roof leaks."}).json()
    ask = f"Change my Shed repair note so it says call the roofer\n\n{_plan_sentence()}"
    reply = client.post("/chat/stream", json={"question": ask, "history": [], "use_tools": True})
    events = [json.loads(line) for line in reply.text.splitlines() if line.startswith("{")]
    assert "call the roofer" in json.dumps(events), note
    assert "make_plan" not in json.dumps([e for e in events if e.get("type") != "meta"])
