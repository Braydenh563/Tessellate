"""L-chat-820: a long plain title is replaced on rename, not kept under the new one.
L-chat-821: typed refs (reminder, goal, document) survive the page's echo of the turn frame."""

from __future__ import annotations

import pytest

from tessellate.ai import act_steps

LONG = "Notes from the quarterly planning meeting with the design team"


@pytest.mark.parametrize(
    ("content", "want"),
    [
        (f"{LONG}\n\nWe agreed on the roadmap.", "# Bus day\n\nWe agreed on the roadmap."),  # long plain title over a blank line
        (LONG, "# Bus day"),  # long plain title, nothing else
        ("Atlas ideas\nwhat if", "# Bus day\nwhat if"),  # short title
        ("I missed the bus to uni and then ran into an old friend there\nWe talked.", "# Bus day\n\nI missed the bus to uni and then ran into an old friend there\nWe talked."),  # title-less, no blank line: body
        ("I missed the bus to uni, but I ran into a friend. We talked.", "# Bus day\n\nI missed the bus to uni, but I ran into a friend. We talked."),  # title-less sentence
    ],
)
def test_rename_replaces_a_long_plain_title_and_keeps_body(content, want):
    assert act_steps.retitled(content, "Bus day") == want


FRAME = {"note_ids": [], "subject": "sam", "refs": [{"kind": "reminder", "id": 5}, {"kind": "goal", "id": 2}]}


def test_refs_survive_the_chat_request_echo():
    from tessellate.entry.schemas import TurnFrame

    assert TurnFrame(**FRAME).model_dump()["refs"] == FRAME["refs"]


def test_a_bad_ref_is_dropped_and_refs_are_bounded():
    from pydantic import ValidationError

    from tessellate.entry.schemas import TurnFrame

    frame = TurnFrame(refs=[{"kind": "reminder", "id": 1}, {"kind": "evil", "id": 2}, {"kind": "goal", "id": "x"}])
    assert frame.refs == [{"kind": "reminder", "id": 1}]
    with pytest.raises(ValidationError):
        TurnFrame(refs=[{"kind": "goal", "id": i} for i in range(40)])


def test_refs_survive_save_and_reopen(client):
    made = client.post("/conversations", json={"question": "q1", "answer": "a1"}).json()
    client.post(f"/conversations/{made['id']}/turns", json={"question": "who is Sam?", "answer": "Your brother.", "frame": FRAME})
    assistant = client.get(f"/conversations/{made['id']}").json()["messages"][-1]
    assert assistant["frame"]["refs"] == FRAME["refs"]
