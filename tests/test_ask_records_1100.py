"""Ask: an answer that names a note also lists it under Matching records (L-chat-1100).

The owner (INBOX 1906 c): the Ask tab's Matching records column always shows; find each Ask answer that
comes back with the composer alone and no records when records exist, and pin each case. The column draws
`raw_results` of the LAST `meta` event of the turn (`ask-compose.js` `renderChatMeta`, run for every meta);
`connected_ids` only labels rows. Each group below is a code path that wrote an answer naming notes
(`#/notes/N` links) while that meta carried no row for them."""

from __future__ import annotations

import json
import re

import pytest

from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock

BATTERY = ['what upp','erm, recent notes ig','when is my dentist appointment','what did I write about golf','how many notes do I have','list my notes','what are my tags','which notes mention milk','who is Sam',"what's due",'show my recent notes','what did I write today','oldest note','my longest note','notes tagged golf','what did I spend on groceries','how much was the dentist','summarise my golf note','what categories do I have','which notes have no tags','a random note','what did I do on tuesday','where is the dentist','what should I buy','open dentist','any untagged notes?','what did I write this week','notes in Sport','which notes are pinned','what questions are in my notes','find dentist','/find dentist','/recent','/with milk','/questions','/edited today','tell me about Sam','what is the night guard','did I book the dentist','when did I play golf',
'what is on my calendar next week','what do I owe Sam','total spending this month','who did I meet','who is Priya','what did Sam say','biggest expense','how much did I spend','list my tasks','what are my todos','what is my wifi password','summarise my notes','summarise the dentist note','what did I write yesterday','what did I write last week','notes from July','notes about health','which note mentions eggs','/today','/week','/tags','/untagged','/search golf','what are my longest notes','newest note','latest note','what did I write about Sam','compare golf and dentist','and what about the dentist?','how many holes did I play','what is the cost of the check-up','what day is the dentist','remind me about the dentist']
FOLLOW_UPS = [
    ("which notes mention milk", "and the dentist?"),
    ("list my notes", "open the first one"),
    ("/recent", "which of those mention Sam"),
]
#: The groups found: answered_by of the path that wrote the answer, with asks that named notes and listed none.
GROUPS = {
    "slash command": ["/find dentist", "/recent", "/with milk", "/questions", "/today", "/untagged"],
    "command shortcuts": ["which notes have no tags", "any untagged notes?", "a random note", "what questions are in my notes"],
    "stats": ["oldest note", "newest note", "my longest note", "what are my longest notes"],
    "dated or unsearched": ["which notes mention milk", "what's due", "open dentist", "find dentist", "what is on my calendar next week", "list my tasks"],
    "keyword listing": ["list my notes", "notes tagged golf"],
    "category": ["notes in Sport"],
}


@pytest.fixture
def notebook(client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# Dentist\n\nCheck-up on Tuesday 4 August at 3pm, cost $120. Is the night guard covered?", "Health", ["health"])
    manager.create_entry(session, "# Golf\n\nNine holes with Sam on Saturday 25 July.", "Sport", ["golf"])
    manager.create_entry(session, "Grocery list: milk and eggs, spent $45 on groceries")
    manager.create_entry(session, "# Priya\n\nMet Priya at the conference, she owes me $30 for lunch.", "People", ["people"])
    manager.create_entry(session, "- [ ] buy milk\n- [ ] call Sam\n- [ ] pay rent $900 due 3 August")
    session.commit()
    return client


def ask(client, question: str, history: list | None = None) -> tuple[str, set[int]]:
    """The answer text and the note ids the column would list (rows of the last meta, as the page draws them)."""
    said, rows = [], set()
    body = {"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False, "history": history or []}
    with client.stream("POST", "/chat/stream", json=body) as response:
        for line in response.iter_lines():
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("type") == "answer":
                said.append(event["delta"])
            elif event.get("type") == "meta":
                rows = {r["id"] for r in event.get("raw_results") or [] if r.get("kind") in (None, "note")}
    return "".join(said), rows


def linked(said: str) -> set[int]:
    return {int(n) for n in re.findall(r"#/notes/(\d+)", said)}


@pytest.mark.parametrize("group,question", [(g, q) for g, qs in GROUPS.items() for q in qs])
def test_an_answer_that_links_notes_lists_them_as_records(notebook, group, question):
    said, rows = ask(notebook, question)
    assert linked(said), f"{group}: {question!r} named no note, so it no longer pins this group: {said[:80]!r}"
    assert linked(said) <= rows, f"{group}: {question!r} linked {sorted(linked(said))} but Matching records has {sorted(rows)}"


def test_every_note_an_answer_links_is_in_its_records(notebook):
    missing = []
    for question in BATTERY:
        said, rows = ask(notebook, question)
        if linked(said) - rows:
            missing.append((question, sorted(linked(said) - rows)))
    assert not missing, f"{len(missing)} of {len(BATTERY)} asks link notes the records column lacks: {missing}"


def test_a_follow_up_that_links_notes_lists_them_too(notebook):
    missing = []
    for first, second in FOLLOW_UPS:
        said, _ = ask(notebook, first)
        history = [{"role": "user", "content": first}, {"role": "assistant", "content": said}]
        again, rows = ask(notebook, second, history)
        if linked(again) - rows:
            missing.append((second, sorted(linked(again) - rows)))
    assert not missing, missing
