"""The ask-history repository's writes, against a real session.

`test_ask_history.py` holds the routes unchanged; these hold the verbs they
moved behind: the deletes and the restore only touch the session, and the
restore keeps an old id while it is free.
"""

from __future__ import annotations

from tessellate.core import undo_bin
from tessellate.core.database import AskTurn
from tessellate.repo import ask_history


def _turn(session, question: str) -> AskTurn:
    turn = AskTurn(question=question, answer="a")
    session.add(turn)
    session.flush()
    return turn


def test_delete_turn_and_delete_turns_remove_the_rows(session):
    one, two, three = (_turn(session, q) for q in ("one", "two", "three"))
    ask_history.delete_turn(session, one)
    ask_history.delete_turns(session, [two, three])
    session.flush()
    assert ask_history.counts(session) == (0, 0)


def test_restore_turn_keeps_a_free_id_and_gives_a_fresh_one_when_taken(session):
    turn = _turn(session, "q")
    data = undo_bin.row_dict(turn)
    old_id = turn.id
    ask_history.delete_turn(session, turn)
    session.flush()
    back = ask_history.restore_turn(session, data)
    session.flush()
    assert back.id == old_id and back.question == "q"
    again = ask_history.restore_turn(session, data)
    session.flush()
    assert again.id != old_id, "a taken id gets a fresh one"


def test_the_writes_leave_the_commit_to_the_caller(session):
    kept = _turn(session, "kept")
    session.commit()
    kept_id = kept.id
    ask_history.delete_turn(session, kept)
    added = ask_history.restore_turn(session, {**undo_bin.row_dict(kept), "id": kept_id + 50})
    session.flush()
    added_id = added.id
    session.rollback()
    assert session.get(AskTurn, kept_id) is not None, "delete must not have committed"
    assert session.get(AskTurn, added_id) is None, "restore must not have committed"
