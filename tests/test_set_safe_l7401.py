"""An act over a set beside private notes, and "undo that" typed after it (L-chat-7401).
A private note is never taken, never counted and never named, with its vault locked or open."""

from __future__ import annotations

import json
import re
from datetime import datetime

import pytest
from sqlalchemy import select

from tessellate.core import spacelock
from tessellate.core.database import Entry, Reminder, Space
from tessellate.entry import manager
from tests._chat_acts import ask
from tests.test_table_sets_l7401 import NOTES, _fixed_now, ids  # noqa: F401  # fixtures

OPEN = {k for k, v in NOTES.items() if not v[4].get("is_private") and not v[4].get("archived_at")}


@pytest.fixture()
def vault(client, session, ids):  # noqa: F811
    """The notebook with a private space of two notes, one of them titled like a plain one."""
    spacelock.close_all()
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    space = client.post("/spaces", json={"name": "Vault", "is_private": True}).json()["id"]
    client.post("/private-spaces/unlock", json={"secret": "first-pass"})
    for text in ("# Zebra payslip\n\nSalary notes.", "# Packing\n\nThe hidden bag."):
        made = client.post("/entries", json={"content": text, "tags": ["travel"]}, headers={"X-Workspace-ID": space})
        assert made.status_code < 300, made.text
    yield ids
    spacelock.close_all()


@pytest.mark.parametrize("opened", [False, True])
@pytest.mark.parametrize(("sentence", "want"), [
    ("archive all my notes", OPEN),
    ("delete all notes except travel", OPEN - {"trip", "pack"}),
    ("archive my notes tagged travel", {"trip", "pack"}),
    ("delete my last 3 notes", {"bees", "trip", "gym"}),
    ("delete all but the last 3", OPEN - {"bees", "trip", "gym"}),
    ("delete all notes except the zebra payslip", None),
])
def test_a_vault_is_never_taken_counted_or_named(client, vault, opened, sentence, want):
    if not opened:
        locked = client.post("/private-spaces/lock")
        assert locked.status_code == 200
    line, card = ask(client, sentence)
    assert "Zebra" not in line.replace("zebra", "") and "Salary" not in line and "Diary" not in line and "hidden" not in line
    if want is None:
        assert card is None and "leave out" in line, line
        return
    assert card, line
    named = {v: k for k, v in vault.items()}
    taken = [i for s in card["steps"] for i in s["arguments"].get("note_ids") or [s["arguments"]["note_id"]]]
    assert {named.get(i, "a vault note") for i in taken} == want
    assert re.search(rf"\b{len(want)}\b", card["label"]), card["label"]
    assert "Zebra" not in json.dumps(card) and "Diary" not in json.dumps(card)


@pytest.mark.parametrize("sentence", [
    "tag my notes from last week as recent", "remove the travel tag from my notes from january", "untag everything tagged work",
    "move all notes with no category to Home", "archive notes from January", "delete all notes except travel", "pin my notes from january",
    "unpin all my notes", "make all my reminders high priority",
])
def test_undo_that_typed_after_an_act_puts_it_all_back(client, session, ids, sentence):  # noqa: F811
    session.add(Space(id="side", name="Side"))
    session.commit()

    def state():
        session.expire_all()
        notes = session.scalars(select(Entry).order_by(Entry.id).execution_options(include_all_spaces=True))
        return [(e.id, sorted(manager.entry_tags(e)), e.category_id, isinstance(e.archived_at, datetime), e.pinned, e.is_deleted) for e in notes] + [
            (r.text, r.priority) for r in session.scalars(select(Reminder).order_by(Reminder.id))]

    before = state()
    _, card = ask(client, sentence)
    done = client.post("/chat/command/run", json={"consent_id": card["consent_id"], "steps": card["steps"]})
    assert done.status_code == 200 and done.json()["ok"], done.text
    assert state() != before
    line, _ = ask(client, "undo that", [{"question": sentence, "answer": "Done."}])
    assert "ndone" in line, line
    assert state() == before
