"""One meta shape on both chat paths (L-chat-311).

Fable backend audit, 2026-12-06: three of four composed no-match questions
answered 500 on the blocking POST /chat, while /chat/stream was fine. The
composed and the web metas sent `when_phrase: None` where the response model
reads a string. Every meta the stream sends now comes from one builder, and
the blocking route reads it through the same shape.
"""

from __future__ import annotations

import json

import pytest

from tessellate.api import chat_meta as chat_request
from tessellate.entry import manager

NO_MATCH = [
    "what did I write about quantum gravity",
    "tell me about my trip to mars",
    "what is my dentist's phone number",
    "how many times did I go sailing",
]


@pytest.fixture
def notebook(session):
    manager.create_entry(session, "Gym\n\nPush day: bench press and dips.")
    manager.create_entry(session, "Groceries\n\nMilk, eggs and rice.")
    session.commit()


@pytest.mark.parametrize("question", NO_MATCH)
def test_the_blocking_route_answers_a_composed_no_match(client, notebook, question):
    response = client.post("/chat", json={"question": question})
    assert response.status_code == 200, (question, response.text[:400])
    assert response.json()["when_phrase"] == "", response.json()


@pytest.mark.parametrize("question", NO_MATCH)
def test_every_streamed_meta_has_the_one_shape(client, notebook, question):
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        metas = [e for e in (json.loads(line) for line in response.iter_lines() if line.strip()) if e["type"] == "meta"]
    assert metas, question
    for meta in metas:
        assert set(chat_request.META_SHAPE) <= set(meta), sorted(set(chat_request.META_SHAPE) - set(meta))
        chat_request.check_meta(meta)


def test_the_builders_share_the_shape():
    from tessellate.api import chat_web

    for meta in (chat_web.NOT_NOTES, *chat_web.nothing_found_meta({"search_mode": "keyword"})):
        chat_request.check_meta(meta)
    with pytest.raises(ValueError):
        chat_request.check_meta({**chat_web.NOT_NOTES, "when_phrase": None})
