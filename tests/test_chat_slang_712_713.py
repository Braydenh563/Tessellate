"""Slang greetings greet and filler is read past (L-chat-712, L-chat-713, the owner 2026-12-14).

"what upp" got "Not sure what you mean" with notes and web offers; "erm, recent
notes ig" got "No luck in your notes" and "Search the web for ig".
"""

from __future__ import annotations

import json

import pytest

from tessellate.ai import composer_smalltalk, intent, question_noise
from tessellate.entry import manager


@pytest.mark.parametrize("message", ["what upp", "what up", "whatsup", "whats upp", "wazzup", "whaddup", "sup", "supp", "yo", "yoo", "what uppp", "wagwan"])
def test_a_slang_hello_takes_the_greeting_path(message):
    assert intent.classify(message) == intent.SMALLTALK
    assert composer_smalltalk.social_kind(message) in ("greeting", "how")


@pytest.mark.parametrize("message", ["what up with my gym notes", "what is up with the sync rewrite", "upp", "what is the upper limit"])
def test_a_question_that_only_starts_like_one_is_still_a_question(message):
    assert composer_smalltalk.social_kind(message, intent.classify(message)) not in ("greeting", "how") or intent.classify(message) != intent.SMALLTALK


@pytest.mark.parametrize(
    "typed, read",
    [
        ("erm, recent notes ig", "recent notes"),
        ("recent notes ig", "recent notes"),
        ("recent notes lol", "recent notes"),
        ("idk, recent notes", "recent notes"),
        ("lol what did I write about golf tbh", "what did I write about golf"),
        ("ngl my gym routine, idk", "my gym routine"),
        ("erm recent notes ig lol", "recent notes"),
    ],
)
def test_filler_is_dropped_before_anything_reads_the_question(typed, read):
    assert question_noise.drop_filler(typed) == read
    assert intent.classify(typed) == intent.classify(read)


@pytest.mark.parametrize(
    "kept",
    ["idk lol", "lol", "ig", "idk", "lol ok", "what is ig", "post it to ig", "my ig", "what does idk mean", "delete ig", "ig post ideas", "lol is a word", "who said lol"],
)
def test_filler_that_is_the_message_or_its_subject_stays(kept):
    assert question_noise.drop_filler(kept) == kept


@pytest.mark.parametrize("word", ["ig", "idk", "lol", "erm", "tbh", "ngl"])
def test_a_filler_word_is_never_a_subject(word):
    assert question_noise.filler_subject(word)


def _said(client, question: str) -> str:
    out = []
    with client.stream("POST", "/chat/stream", json={"question": question, "history": [], "use_tools": True}) as response:
        for line in response.iter_lines():
            if line.strip():
                out.append(json.loads(line))
    return "".join(e.get("delta", "") for e in out if e["type"] == "answer") + " | " + json.dumps([e for e in out if e["type"] != "answer"])


@pytest.fixture
def notebook(session):
    manager.create_entry(session, "# Gym routine\n\nLegs on Monday, push on Wednesday, pull on Friday.", "Health")
    manager.create_entry(session, "# Golf\n\nMy handicap is 24.", "Hobbies")
    session.commit()


def test_what_upp_is_greeted_in_chat(client, notebook):
    said = _said(client, "what upp")
    assert "Not sure what you mean" not in said and "Search the web" not in said, said


def test_recent_notes_with_filler_lists_the_recent_notes(client, notebook):
    said = _said(client, "erm, recent notes ig")
    assert "No luck" not in said and "Search the web for ig" not in said and "“ig”" not in said, said
    assert "Golf" in said and "Gym routine" in said, said
