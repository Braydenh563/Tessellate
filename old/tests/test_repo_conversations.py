"""The conversations repository's writes, against a real session.

The routes are held unchanged by `test_conversations_api.py` and
`test_conversation_fork.py`; these hold the verbs they moved behind: `add`
flushes for an id, `delete` removes the row, and neither commits.
"""

from __future__ import annotations

from tessellate.core.database import Conversation
from tessellate.repo import conversations


def test_add_flushes_for_an_id_and_exists_sees_it(session):
    row = conversations.add(session, Conversation(title="Chat", messages="[]"))
    assert row.id is not None
    assert conversations.exists(session, row.id)


def test_delete_removes_the_row(session):
    row = conversations.add(session, Conversation(title="Chat", messages="[]"))
    row_id = row.id
    conversations.delete(session, row)
    session.flush()
    assert not conversations.exists(session, row_id)


def test_add_and_delete_leave_the_commit_to_the_caller(session):
    kept = conversations.add(session, Conversation(title="Kept", messages="[]"))
    session.commit()
    kept_id = kept.id
    added = conversations.add(session, Conversation(title="Added", messages="[]"))
    added_id = added.id
    conversations.delete(session, session.get(Conversation, kept_id))
    session.rollback()
    assert conversations.exists(session, kept_id), "delete must not have committed"
    assert not conversations.exists(session, added_id), "add must not have committed"
