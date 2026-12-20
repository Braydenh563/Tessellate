"""A word that sits only in a code span does not make a document an answer (L-chat-718, the owner 2026-12-14).

Ask "uni classes", model off: the answer was built from the "windows-playtest" document, whose
only hit was "Classes" inside a registry path in inline code, while five real uni notes ranked
above it. Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core import clock, deps
from tessellate.core.database import Entry
from tessellate.entry import manager
from tests._clock import pin_clock
from tests._meaning_fake import MeaningEmbeddings

NOW = datetime(2026, 12, 6, 10, 0)

UNI = [
    "Uni classes\n\nMy uni classes this semester are on Tuesday and Thursday.",
    "Timetable\n\nUni timetable: lectures at nine, classes after lunch.",
    "Design class\n\nHad design class for prototyping at uni.",
    "This semester\n\nThis semester at university I am doing one IT subject and three Design subjects.",
]
PLAYTEST = (
    "# windows-playtest\n\nStart Snipdeck, then check the context menu entry:\n\n"
    "To uninstall, delete the entry.\n\n`reg query \"HKCU\\Software\\Classes\\*\\shell\\Snipdeck.SaveFile\"`\n\nHotkeys: ctrl+shift+s saves a snip."
)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


@pytest.fixture
def notebook(client, session):
    fake = MeaningEmbeddings()
    deps.override_ai(embeddings=fake)
    ids = [manager.create_entry(session, text, category_name="Courses & Study", tags=["uni"]).id for text in UNI]
    session.commit()
    document = client.post("/documents", json={"title": "windows-playtest", "content": PLAYTEST}).json()["id"]
    for entry in session.query(Entry).all():
        entry.created_at = entry.updated_at = NOW
        fake.store_for_entry(session, entry)
    session.commit()
    return {"notes": ids, "document": document}


def _ask(client, question="uni classes"):
    events = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": []}) as r:
        for line in r.iter_lines():
            if line.strip():
                e = json.loads(line)
                events.setdefault(e["type"], []).append(e)
    events["text"] = "".join(e["delta"] for e in events.get("answer", []))
    return events


def test_a_code_token_hit_is_not_a_record_or_a_source(client, notebook):
    out = _ask(client)
    rows = out["meta"][-1].get("raw_results") or []
    kinds = {(r.get("kind"), r["id"]) for r in rows}
    cited = {(g.get("kind"), g.get("note_id")) for e in out.get("grounding", []) for g in e.get("sentences") or []}
    assert ("document", notebook["document"]) not in kinds, rows
    assert ("document", notebook["document"]) not in cited, cited
    assert "Snipdeck" not in out["text"] and "reg query" not in out["text"], out["text"]
    assert {i for _k, i in cited} & set(notebook["notes"]), out["text"]


def _composed(notes):
    from tessellate.ai import composer

    return composer.compose("uni classes", notes, today=NOW.date())


def _fixture_notes():
    from tests.test_composer_688 import _note

    uni = [_note(i + 1, text, i + 1) for i, text in enumerate(UNI)]
    doc = {**_note(9, f"windows-playtest\n\n{PLAYTEST.split(chr(10), 2)[2]}", 6), "kind": "document", "category": "Document"}
    return uni, doc


def test_the_composer_never_answers_from_a_code_token(monkeypatch):
    uni, doc = _fixture_notes()
    for pool in ([*uni, doc], [doc, *uni]):
        said = _composed(pool)
        cited = {row["note_id"] for row in said["grounding"]}
        assert 9 not in cited, said["text"]
        assert "reg query" not in said["text"] and "Snipdeck" not in said["text"], said["text"]
        assert cited & {1, 2, 3, 4}, said["text"]


def test_the_composer_with_only_the_code_document_says_it_has_nothing():
    _uni, doc = _fixture_notes()
    said = _composed([doc])
    assert 9 not in {row["note_id"] for row in said["grounding"]}, said["text"]


def test_a_chat_record_ranks_below_the_notes_even_when_the_newest_notes_lead(monkeypatch):
    """A Chat record found through its own quoted prompt text is listed last (L-chat-718)."""
    from types import SimpleNamespace

    from tessellate.api import chat_pool, entry_out

    chat, doc = SimpleNamespace(kind="chat"), SimpleNamespace(kind="recording")
    found = SimpleNamespace(entries=[], as_of_then={}, mode="recent", items=[chat, doc])
    monkeypatch.setattr(entry_out, "to_out_bulk", lambda *_a, **_k: [])
    monkeypatch.setattr(chat_pool, "_source_boards", lambda *_a, **_k: [])
    monkeypatch.setattr(chat_pool.chat_items, "document_rows", lambda *_a, **_k: [])
    assert chat_pool._raw_results(None, found, []) == [doc, chat]
