"""An act asked about and not told, and the table questions the blind test of 2026-12-27 found misread (L-chat-7401,
L-chat-7402). Clock: Wednesday 23 December 2026, 10:00."""

from __future__ import annotations

import pytest

from tests._chat_acts import ask
from tests.test_table_sets_l7401 import _fixed_now, ids  # noqa: F401  # fixtures


@pytest.mark.parametrize(("asked", "names", "not_named"), [
    ("if i deleted the january notes what would i lose", ("Packing", "Wifi"), ("Gym log",)),
    ("if i deleted the old january notes what would i lose", ("Packing", "Wifi"), ("Gym log",)),
    ("should i pin my travel notes", ("Lisbon trip",), ("Diary", "Gym log")),
    ("should i archive notes from january?", ("Packing", "Wifi"), ("Old lease",)),
    ("dont delete anything but which notes would you bin", ("First idea", "Blank page"), ("Gym log",)),
])
def test_an_act_asked_about_names_the_notes_and_plans_nothing(client, ids, asked, names, not_named):  # noqa: F811
    line, card = ask(client, asked)
    assert card is None
    assert "your call" in line, line
    assert all(name in line for name in names) and not any(name in line for name in not_named), line


@pytest.mark.parametrize(("asked", "want"), [
    ("how many are tagged work", "2 notes tagged work"),
    ("which reminders are high priority", "high priority"),
    ("which reminders are low priority", "Call Anna"),
    ("whats not ticked off yet", "Pay rent"),
])
def test_short_table_questions(client, ids, asked, want):  # noqa: F811
    line, _ = ask(client, asked)
    assert want in line, line


def test_a_tag_nothing_has_is_said_to_be_on_nothing(client, ids):  # noqa: F811
    line, _ = ask(client, "how many are tagged inbox")
    assert "inbox" in line and "distinct" not in line, line


def test_which_are_high_when_none_is_lists_none(client, ids):  # noqa: F811
    line, _ = ask(client, "which reminders are high priority")
    assert "Pay rent" not in line, line


def test_what_is_pinned_is_not_of_the_last_question(client, ids):  # noqa: F811
    line, _ = ask(client, "whats pinned", [{"question": "how many notes are tagged travel", "answer": "2"}])
    assert "Gym log" in line and "travel" not in line, line


def test_put_it_back_undoes_what_was_confirmed(client, ids):  # noqa: F811
    _, card = ask(client, "untag everything tagged work")
    done = client.post("/chat/command/run", json={"consent_id": card["consent_id"], "steps": card["steps"]})
    assert done.status_code == 200 and done.json()["ok"], done.text
    ask(client, "how many notes are tagged work")
    line, _ = ask(client, "put it back", [{"question": "untag everything tagged work", "answer": "Done."}])
    assert "ndone" in line, line
    assert "2 notes tagged work" in ask(client, "how many notes are tagged work")[0]
