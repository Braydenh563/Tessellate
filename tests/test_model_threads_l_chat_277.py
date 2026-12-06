"""Source text: the rule is what the frontend script sends to the answer panel, so it reads the script's words; no browser runs in pytest.

L-chat-277 (decision 75, parity): a model-written Ask answer sends `support.threads` too.

The thread chips filter the Matching records column and the column is the same cards either way (a tag every retrieved note carries joins nothing, as in the composer), so a model
answer that cites notes joined by a tag gets the chips the composer's overview does. A turn that cites no two
joined notes sends none."""

from __future__ import annotations

import json

from tessellate.entry import manager


def _ask(client, question):
    events = []
    with client.stream("POST", "/chat/stream", json={"question": question, "notes_only": True}) as r:
        for line in r.iter_lines():
            if line.strip():
                events.append(json.loads(line))
    return events


def _support(events):
    return next(e["support"] for e in events if e.get("type") == "grounding")


def test_a_model_answer_citing_tag_joined_notes_sends_a_thread(ai_client, fake_ollama, session):
    first = manager.create_entry(session, "The beans need netting next week", "Home", ["garden"])
    second = manager.create_entry(session, "The beans were sown in the long bed in April", "Home", ["garden"])
    manager.create_entry(session, "Beans on toast for supper on Sunday", "Food", ["recipes"])
    session.commit()
    fake_ollama.librarian_reply = "The beans need netting next week. The beans were sown in the long bed in April."
    support = _support(_ask(ai_client, "what did I write about beans"))
    assert support.get("by_model", True) is not False
    threads = support.get("threads")
    assert threads, support
    assert {str(i) for i in threads[0]["note_ids"]} == {str(first.id), str(second.id)}
    assert threads[0]["label"].strip() and len(threads[0]["label"]) <= 40


def test_a_model_answer_citing_one_note_sends_no_thread(ai_client, fake_ollama, session):
    manager.create_entry(session, "The beans need netting next week", "Home", ["garden"])
    manager.create_entry(session, "Beans on toast for supper on Sunday", "Food", ["recipes"])
    session.commit()
    fake_ollama.librarian_reply = "The beans need netting next week."
    assert not _support(_ask(ai_client, "what did I write about beans")).get("threads")


def test_the_page_draws_a_model_answers_threads_too():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "answer-ground.js").read_text(encoding="utf-8")
    head, _, rest = source.partition("Kit.renderAnswerSupport(answerEl, support);")
    assert "digestMore.threads?.(support.threads)" in rest.split("Kit.addInlineCitations", 1)[0], (
        "the non-digest branch no longer hands support.threads to the chip row"
    )
