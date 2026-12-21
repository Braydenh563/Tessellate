"""L-chat-962: an Ask answer that names notes by link lists them in Matching records. Before, an answer the
app wrote from a command or a date reader (the oldest note, what is due this week, how long until the
doctor) carried links in its text and an empty `raw_results`, so the column read "No matching records"
beside an answer that named four notes (INBOX 1906 c)."""

from __future__ import annotations

import re

import pytest

import tests._seed_r9_1109 as sd


@pytest.fixture()
def ask(client, session, monkeypatch):
    sd.seed(session)
    sd.fix_clock(monkeypatch)
    return lambda q: sd.ask(client, q, notes_only=True)


def _listed(result: dict) -> set[int]:
    metas = [e for e in result["events"] if e.get("type") == "meta"]
    return {row["id"] for row in (metas[-1].get("raw_results") or [])} if metas else set()


@pytest.mark.parametrize(
    "question",
    [
        "what's due this week",
        "what's coming up",
        "how long until my doctor appointment",
        "show my oldest notes",
        "what is the oldest note",
        "what is the latest note",
        "what is my longest note",
        "what do I need to do",
        "what happened last week",
        "list my notes about the kitchen",
    ],
)
def test_every_note_an_answer_links_is_a_matching_record(ask, question):
    result = ask(question)
    linked = {int(i) for i in re.findall(r"\]\(#/notes/(\d+)\)", result["text"])}
    assert linked, result["text"]
    assert linked <= _listed(result), (linked - _listed(result), result["text"])


def test_an_answer_that_links_no_note_lists_none(ask):
    result = ask("how many notes do I have")
    assert "#/notes/" not in result["text"]
    assert _listed(result) == set()
