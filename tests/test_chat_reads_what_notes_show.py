"""The chat reads what Notes shows (L-chat-11501): no archived note and no draft, unless the question asks for them.

The no-model chat quoted both, sealed ones in an open private space among them. The rule is one, on the session that
answers (`core/ai_reads.py`), so it is tried here by several shapes of question rather than by one reader.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core.database import Entry
from tests.test_composer_frame_1110 import _ask
from tests.test_private_run_history_3094 import _private_space
from tests.test_private_sealed_columns import signed_in  # noqa: F401


def _note(client, session, text, space="default", **state) -> int:
    made = client.post("/entries", json={"content": text}, headers={"X-Workspace-ID": space})
    assert made.status_code in (200, 201), made.text
    note = made.json()["id"]
    if state:
        session.query(Entry).filter(Entry.id == note).update(state, synchronize_session=False)
        session.commit()
    return note


def _said(client, question, space="default", **body) -> str:
    client.headers["X-Workspace-ID"] = space
    got = _ask(client, question, [])
    return got["text"] + " " + " ".join(got["titles"])


ASKS = (
    "what do I know about the allotment", "when did I visit the allotment", "what did I write today",
    "list my notes about the allotment", "show me the allotment note", "summarise my notes", "what is my latest note",
    "find allotment", "how much did the allotment cost",
)
GONE = ({"archived_at": datetime(2026, 1, 2)}, {"is_draft": True})


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize("state", GONE, ids=("archived", "draft"))
@pytest.mark.parametrize("private", (False, True), ids=("ordinary", "sealed"))
def test_a_note_notes_does_not_list_is_not_quoted(client, session, state, private):
    space = _private_space(client) if private else "default"
    _note(client, session, "Visited the allotment today, the shed cost £80 and Quillfeather keeps the key.", space, **state)
    for question in ASKS:
        assert "Quillfeather" not in _said(client, question, space), question


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize("private", (False, True), ids=("ordinary", "sealed"))
def test_an_archived_note_asked_for_by_name_is_read(client, session, private):
    space = _private_space(client) if private else "default"
    _note(client, session, "The allotment shed key is with Quillfeather.", space, archived_at=datetime(2026, 1, 2))
    assert "Quillfeather" in _said(client, "what do my archived notes say about the allotment", space)


@pytest.mark.usefixtures("signed_in")
def test_a_sealed_archived_note_is_not_read_from_outside_its_space(client, session):
    space = _private_space(client)
    _note(client, session, "The allotment shed key is with Quillfeather.", space, archived_at=datetime(2026, 1, 2))
    assert "Quillfeather" not in _said(client, "what do my archived notes say about the allotment")


@pytest.mark.usefixtures("signed_in")
def test_an_attached_archived_note_is_read(client, session):
    note = _note(client, session, "The allotment shed key is with Quillfeather.", archived_at=datetime(2026, 1, 2))
    with client.stream("POST", "/chat/stream", json={"question": "summarise this", "note_ids": [note]}) as response:
        assert "Quillfeather" in "".join(response.iter_lines())
