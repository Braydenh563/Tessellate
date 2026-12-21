"""L248: the chat meta event's `raw_results` is bounded on a big notebook.

The money scan keeps at most `composer_money_scan.SCAN_HITS` notes, so a 450-note
notebook where every note holds an amount sends 400 rows, 425 KB measured,
and the answer stays a short list. Measured here on a fixed clock."""

from __future__ import annotations

import json
from datetime import datetime

from tessellate.ai import composer_lists, composer_money_scan
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 10, 30, 12, 0)


def test_a_450_note_money_question_sends_at_most_the_scan_cap(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for i in range(450):
        entry = manager.create_entry(session, f"# Coffee {i}\n\nSpent £{i + 1} on coffee.")
        entry.created_at = entry.updated_at = datetime(2026, 10, 1 + i % 28, 9, 0)
    session.commit()
    meta, text, grounding = {}, "", 0
    with client.stream("POST", "/chat/stream", json={"question": "how much did I spend on coffee", "answer_from": "notes", "notes_only": True, "use_tools": False}) as response:
        for line in response.iter_lines():
            if not line.strip():
                continue
            event = json.loads(line)
            if event["type"] == "meta" and len(event.get("raw_results") or []) >= len(meta.get("raw_results") or []):
                meta = event
            elif event["type"] == "answer":
                text += event["delta"]
            elif event["type"] == "grounding":
                grounding = max(grounding, len(line))
                rows = event["sentences"]
    sent = len(meta.get("raw_results") or [])
    assert 0 < sent <= composer_money_scan.SCAN_HITS, sent
    #: Measured 2026-11-14: 400 rows, 425 KB of meta for 450 notes of one line each.
    assert len(json.dumps(meta)) < 600_000, len(json.dumps(meta))
    assert text and text.count("\n") < 60, text
    #: L-chat-709: the sum line named all 400 notes (8.7 KB) and every row carried it, a 3.56 MB grounding
    #: event. The line names its largest notes and counts the rest; every counted note is still cited.
    assert "Coffee 447 £448, Coffee 446 £447" in text and f"and {sent - composer_lists.LIST_MOST} more notes." in text, text
    assert len(text) < 600, len(text)
    assert 0 < grounding < 300_000, grounding
    #: L-chat-1103: a capped scan adds its own paragraph saying older notes were left out; the sum is the sentence every row cites.
    assert text.endswith(f"I read the newest {sent} notes that record an amount."), text[-120:]
    assert len(rows) == sent and {row["sentence"] for row in rows} == {text.split("\n\n")[0]}, len(rows)


def test_a_sum_of_a_few_notes_still_names_each(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for i in range(composer_lists.LIST_MOST):
        manager.create_entry(session, f"# Coffee {i}\n\nSpent £{i + 1} on coffee.")
    session.commit()
    text = ""
    with client.stream("POST", "/chat/stream", json={"question": "how much did I spend on coffee", "answer_from": "notes", "notes_only": True, "use_tools": False}) as response:
        for line in response.iter_lines():
            if line.strip() and (event := json.loads(line))["type"] == "answer":
                text += event["delta"]
    assert "more notes" not in text and all(f"Coffee {i} £{i + 1}" in text for i in range(composer_lists.LIST_MOST)), text
