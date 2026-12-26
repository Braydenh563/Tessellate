"""A plan or a promise marked done shows so on its own note (L-chat-7963): a tick box did, a sentence did not."""

from __future__ import annotations

import pytest

from tessellate.ai import one_tick
from tessellate.entry import manager
from tests._js_run import function, run

SHED = "I want to repaint the shed before winter. The garden looks tired."
BUDGET = "Met Priya. I'll send Priya the budget by Friday."
BOX = "# House\n\n- [ ] buy stamps"


@pytest.fixture
def notes(session):
    made = {name: manager.create_entry(session, text) for name, text in (("shed", SHED), ("budget", BUDGET), ("box", BOX))}
    session.commit()
    return made


def _row(client, entry_id: int) -> dict:
    listed = {e["id"]: e for e in client.get("/entries").json()}
    one = client.get(f"/entries/{entry_id}").json()
    assert listed[entry_id].get("done_jobs") == one.get("done_jobs")
    return one


def test_a_plan_and_a_promise_marked_done_say_so_on_their_note(client, session, notes):
    assert "done_jobs" not in _row(client, notes["shed"].id)
    one_tick.mark(session, notes["shed"].id, "I want to repaint the shed before winter.")
    one_tick.mark(session, notes["budget"].id, "I'll send Priya the budget by Friday.")
    assert _row(client, notes["shed"].id)["done_jobs"] == ["I want to repaint the shed before winter."]
    assert _row(client, notes["budget"].id)["done_jobs"] == ["I'll send Priya the budget by Friday."]


def test_a_tick_box_keeps_its_own_tick_and_no_second_mark(client, session, notes):
    one_tick.mark(session, notes["box"].id, "buy stamps")
    row = _row(client, notes["box"].id)
    assert "[x] buy stamps" in row["content"] and "done_jobs" not in row


def test_the_mark_is_taken_off_and_put_back_from_the_note(client, session, notes):
    note = notes["shed"].id
    said = "I want to repaint the shed before winter."
    one_tick.mark(session, note, said)
    opened = client.post(f"/entries/{note}/job", json={"words": said, "done": False})
    assert opened.status_code == 200 and "done_jobs" not in opened.json()
    assert "done_jobs" not in _row(client, note)
    for _ in range(2):  # said twice is no error
        marked = client.post(f"/entries/{note}/job", json={"words": said, "done": True})
        assert marked.json()["done_jobs"] == [said]


def test_a_sentence_rewritten_or_made_private_shows_no_mark(client, session, notes):
    note = notes["shed"]
    one_tick.mark(session, note.id, "I want to repaint the shed before winter.")
    client.put(f"/entries/{note.id}", json={"content": "I want to sell the shed."})
    assert "done_jobs" not in _row(client, note.id)


def test_words_no_job_says_are_not_found(client, notes):
    gone = client.post(f"/entries/{notes['shed'].id}/job", json={"words": "wash the dog", "done": True})
    assert gone.status_code == 404


def test_what_chat_ran_at_once_is_drawn_on_the_lists_and_a_reopened_turn_reads_nothing():
    stands = "let reads = 0; const refreshAfterToolChanges = () => (reads += 1), document = { querySelectorAll: () => [] };"
    body = """
    const seen = [];
    for (const event of [{ done: true }, { done: true, state: "done" }, { label: "Delete it" }]) { reads = 0; settledBySentence(event); seen.push(reads); }
    return seen;
    """
    assert run(function("ask-compose.js", "settledBySentence"), stands, body) == [1, 0, 0]
