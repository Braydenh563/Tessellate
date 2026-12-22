"""An attached note goes to the model as whole as the window allows, and Evidence says how much went (audit 1222 C1).

Fake transport only: what is measured is the prompt that was built, not an answer a model wrote."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import agent_turn, context, librarian, why

LONG = "Orchard manual\n" + "".join(f"Section {n:04d} prune the row. " for n in range(1, 700))


def _notes(*sizes, attached=1):
    return [
        {"id": i, "category": "Home", "content": (f"Note {i}\n" + "word " * size)[:size], **({"attached": True} if i <= attached else {})}
        for i, size in enumerate(sizes, start=1)
    ]


def _budget(tokens=32_768):
    return context.plan(tokens, 6_000)


@pytest.mark.parametrize("build", ["agent", "plain"])
def test_an_attached_note_is_sent_whole_when_there_is_room(build):
    notes = _notes(6_000, 6_000)
    if build == "agent":
        text = agent_turn._notes_section(notes, _budget())
    else:
        text = librarian.build_messages("what does it say", notes, budget=_budget())[-1]["content"]
    assert notes[0]["content"] in text
    assert notes[1]["content"] not in text  # a found note is still cut
    assert notes[0]["sent"] == 6_000 and notes[1]["sent"] < 6_000


def test_a_longer_one_is_cut_where_the_marker_says_with_a_way_on():
    notes = _notes(20_000)
    text = agent_turn._notes_section(notes, _budget())
    sent = notes[0]["sent"]
    assert 8_000 < sent < 20_000
    assert f"at {sent:,} of 20,000 characters, call get_note(1, start={sent - 200})" in text


@pytest.mark.parametrize("tokens", [2_048, 4_096, 8_192, 32_768])
@pytest.mark.parametrize("sizes, attached", [((20_000,), 1), ((20_000,) * 4, 4), ((20_000,) * 6, 2), ((300, 20_000), 2)])
def test_the_attached_stay_inside_the_notes_share(tokens, sizes, attached):
    notes, budget = _notes(*sizes, attached=attached), _budget(tokens)
    limit = context.attached_limit(notes, budget.notes_chars, 900)
    assert 900 <= limit <= context.MOST_ATTACHED_CHARS
    if limit > 900:
        assert sum(min(limit, size) for size in sizes[:attached]) <= budget.notes_chars
        kept, dropped = context.fit_notes(notes[:attached], budget.notes_chars, lambda n: librarian.sent_note(n, limit))
        assert dropped == 0


def test_a_short_attached_note_leaves_its_room_to_the_long_one():
    alone = context.attached_limit(_notes(20_000, 20_000, attached=2), 9_000, 900)
    with_short = context.attached_limit(_notes(300, 20_000, attached=2), 9_000, 900)
    assert with_short > alone


def test_wide_text_counts_for_the_room_it_takes():
    wide = [{"id": 1, "content": "桜" * 20_000, "attached": True}]
    assert context.attached_limit(wide, 12_000, 900) * 4 <= 12_000


def test_nothing_attached_changes_nothing():
    assert context.attached_limit(_notes(5_000, attached=0), 40_000, 900) == 900
    assert context.attached_limit([], 40_000, 900) == 900


def test_the_trail_names_what_was_cut_first_and_counts_the_rest():
    notes = [{"content": f"Note {i}\nbody", "sent": 11} for i in range(4)] + [{"content": "Big\n" + "x" * 2_000, "sent": 900}, {"content": "Left out"}]
    said = why.sent_say(notes)
    assert said == "Sent to the model: “Big”, the first 900 of 2,004 characters; “Note 0” in full; “Note 1” in full; 2 more in full."
    assert why.sent_say([{"content": "Left out"}]) == "" == why.sent_say([])


def test_a_note_that_did_not_fit_is_not_said_to_be_sent():
    notes = _notes(5_000, 5_000, 5_000, attached=0)
    kept, dropped = context.fit_notes(notes, 1_200, lambda n: librarian.sent_note(n, librarian.MAX_NOTE_CHARS))
    assert dropped == 2 and [bool(n.get("sent")) for n in notes] == [True, False, False]


def _trail(client, question, **fields):
    lines = client.post("/chat/stream", json={"question": question, **fields}).text.splitlines()
    return " ".join(s["text"] for e in map(json.loads, filter(None, lines)) if e["type"] == "why" for s in e["lines"])


@pytest.mark.parametrize("tools", [True, False])
def test_a_turn_says_how_much_of_the_attached_was_sent(ai_client, tools):
    note = ai_client.post("/entries", json={"content": LONG}).json()["id"]
    said = _trail(ai_client, "what are the risks of this approach", note_ids=[note], use_tools=tools)
    assert "Sent to the model: “Orchard manual”, the first " in said
    assert f"of {len(LONG):,} characters" in said


def test_an_answer_no_model_wrote_says_nothing_was_sent(client):
    note = client.post("/entries", json={"content": LONG}).json()["id"]
    assert "Sent to the model" not in _trail(client, "what are the risks of this approach", note_ids=[note])
