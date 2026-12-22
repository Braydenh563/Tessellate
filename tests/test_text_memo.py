"""Source text: one test reads the code for a cache of note text left off the registry; the rest run it.

One registry empties every cache that holds a note's words (core/text_memo.py).
The review of 2026-12-22: `title_rank.flat`, `composer_money_records._read_note` and `recognise_questions.dated_sentence`
kept a private note's text in memory after it was sealed and after the vault locked."""

from __future__ import annotations

import ast
from datetime import date, datetime
from pathlib import Path

import pytest

from tessellate.ai import composer_money_records, embeddings, factgraph, personal, recognise_questions
from tessellate.core import spacelock, text_memo, vault
from tessellate.search import title_rank

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"
WORDS = "Clinic pills cost $40 on Friday"
#: `text` here is a phrase of the app's own (`{name}` templates), never a person's.
OWN_PHRASES = {"composer_compose.py::_fields"}
LRUS = (title_rank.flat, composer_money_records._read_note, recognise_questions.dated_sentence)


def _fill() -> None:
    """The caches as a search, a money question and a plan leave them."""
    title_rank.flat(WORDS)
    recognise_questions.dated_sentence(WORDS)
    composer_money_records._read_note(1, "", WORDS, "", (), date(2026, 12, 1))
    factgraph.facts({"id": 1, "content": WORDS, "created_at": datetime(2026, 12, 1)})
    personal._NOTES_MEMO.update(key="k", rows=((1, WORDS, None),))


def _held() -> list[str]:
    held = [fn.__name__ for fn in LRUS if fn.cache_info().currsize]
    return held + (["facts"] if len(factgraph._CACHE) else []) + (["personal"] if personal._NOTES_MEMO else [])


@pytest.fixture(autouse=True)
def empty():
    text_memo.forget()
    yield
    text_memo.forget()


def test_making_a_note_private_empties_them(client, unlocked_vault):
    note = client.post("/entries", json={"content": WORDS}).json()
    _fill()
    assert len(_held()) == 5
    sealed = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert sealed.status_code == 200
    assert _held() == []


def test_a_write_that_seals_nothing_keeps_them(client):
    note = client.post("/entries", json={"content": WORDS}).json()
    client.get("/statistics")
    title_rank.flat(WORDS)
    edited = client.put(f"/entries/{note['id']}", json={"content": WORDS + " again"})
    assert edited.status_code == 200
    assert title_rank.flat.cache_info().currsize


@pytest.mark.parametrize("lock", (vault.close, lambda: vault.revoke(["gone"]), spacelock.close_all, lambda: spacelock.close_for("t")))
def test_a_lock_empties_them(app_state, lock):
    _fill()
    lock()
    assert _held() == []


def test_the_idle_window_shutting_the_private_spaces_empties_them(app_state, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(spacelock, "_now", lambda: now[0])
    spacelock.open_for("t")
    _fill()
    now[0] += 241 * 60
    assert not spacelock.is_open("t")
    assert _held() == []


def test_an_embedded_text_goes_from_every_live_service(app_state):
    from tessellate.core import deps

    service = deps.get_embeddings()
    assert isinstance(service, embeddings.EmbeddingService)
    service._embed_cache[WORDS] = object()
    text_memo.forget()
    assert not service._embed_cache


def test_rows_keeps_the_newest_and_is_emptied():
    rows = text_memo.Rows(2)
    for key in "abc":
        rows.put(key, key.upper())
    assert rows.get("a") is None and rows.get("b") == "B"
    rows.put("d", "D")
    assert rows.get("c") is None and rows.get("b") == "B"
    text_memo.forget()
    assert not rows


def test_no_function_is_kept_by_a_persons_words_outside_the_registry():
    """Source text: a new `lru_cache` over a note's or a question's text is the fault again; use `text_memo.lru`."""
    found = []
    for path in SRC.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        if "cache" not in source or path.name == "text_memo.py":
            continue
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.FunctionDef):
                continue
            marks = " ".join(ast.unparse(d) for d in node.decorator_list)
            takes = {a.arg for a in node.args.args} & {"text", "content", "question", "body", "sentence"}
            if takes and ("lru_cache" in marks or marks.endswith("cache")) and f"{path.name}::{node.name}" not in OWN_PHRASES:
                found.append(f"{path.relative_to(SRC)}::{node.name}")
    assert not found, "keep these with text_memo.lru: " + ", ".join(found)
