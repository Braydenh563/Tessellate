"""A Confirm card says notes, documents and reminders by name; nobody can look up "#2" (audit 2026-12-22 a1 harness)."""

from __future__ import annotations

import pytest

from tessellate.ai import tools
from tessellate.core.database import Document, Reminder
from tests._clock import SUITE_LOCAL
from tessellate.entry import manager

TITLES = ["Harbor project", "Pancake recipe", "Boiler log", "Marathon plan", "Reading list"]


@pytest.fixture
def ids(session):
    made = [manager.create_entry(session, f"# {title}\n\nWords.") for title in TITLES]
    session.commit()
    return [e.id for e in made]


@pytest.mark.parametrize(("count", "said"), [
    (2, "“Harbor project” and “Pancake recipe”"),
    (3, "“Harbor project”, “Pancake recipe” and “Boiler log”"),
    (4, "“Harbor project”, “Pancake recipe”, “Boiler log” and 1 more note"),
    (5, "“Harbor project”, “Pancake recipe”, “Boiler log” and 2 more notes"),
])
def test_up_to_three_notes_are_named_and_the_rest_counted(session, ids, count, said):
    some = ids[:count]
    assert tools.confirm_label("tag_note", {"note_ids": some, "add": ["x"]}, session) == f"Tag {said}: add “x”"
    assert tools.confirm_label("move_notes", {"ids": some, "category": "Travel"}, session) == f"Move {said} to the category “Travel”"
    assert tools.confirm_label("export_notes", {"note_ids": some}, session) == f"Export {said} as a zip"


def test_both_ends_of_a_link_are_named(session, ids):
    one = {"note_id": ids[0], "other_note_id": ids[1]}
    assert tools.confirm_label("link_notes", one, session) == "Link “Harbor project” to “Pancake recipe”"
    assert tools.confirm_label("unlink_notes", one, session) == "Unlink “Harbor project” from “Pancake recipe”"
    many = {"note_id": ids[0], "other_note_ids": ids[1:3]}
    assert tools.confirm_label("link_notes", many, session) == "Link “Harbor project” to “Pancake recipe” and “Boiler log”"


def test_documents_and_reminders_are_named(session):
    document = Document(title="Site plan", content="")
    reminder = Reminder(text="Call the plumber", due_at=SUITE_LOCAL)
    session.add_all([document, reminder])
    session.commit()
    assert tools.confirm_label("edit_document", {"document_id": document.id}, session) == "Change the document “Site plan”"
    assert tools.confirm_label("delete_document", {"document_id": document.id}, session) == "Delete the document “Site plan”"
    #: "Remove", never "Cancel" on a card whose other button is Cancel (d75a90798f).
    assert tools.confirm_label("delete_reminder", {"reminder_id": reminder.id}, session) == "Remove the reminder “Call the plumber”"
    assert tools.confirm_label("complete_reminder", {"reminder_id": reminder.id}, session) == "Mark the reminder “Call the plumber” done"


def test_a_private_note_among_them_keeps_its_number(session, ids):
    manager.get_entry(session, ids[1]).is_private = True
    session.commit()
    label = tools.confirm_label("tag_note", {"note_ids": ids[:2], "add": ["x"]}, session)
    assert "Pancake" not in label and f"note #{ids[1]}" in label and "Harbor project" in label


def test_a_call_with_no_target_still_draws_no_card(session):
    assert not tools.confirm_resolves("link_notes", {"note_id": None}, session)
    assert not tools.confirm_resolves("delete_reminder", {}, session)


def test_a_board_its_cards_and_topics_are_named(session):
    """L-chat-8600: "to map #3" and "card #12" meant nothing to the person pressing Confirm."""
    import json

    from tessellate.core.database import Entry, WhiteboardNode, WhiteboardObject

    board = Entry(content="# Kiln plan", is_private=False)
    card = Entry(content="Fire on Saturday", is_private=False)
    session.add_all([board, card])
    session.flush()
    node = WhiteboardNode(board_id=board.id, entry_id=card.id)
    topic = WhiteboardObject(board_id=board.id, kind="text", data=json.dumps({"content": "Glaze"}))
    session.add_all([node, topic])
    session.commit()
    assert tools.confirm_label("add_map_node", {"text": "Clay", "board_id": board.id}, session) == "Add “Clay” to the map “Kiln plan”"
    assert tools.confirm_label("link_map_nodes", {"from_id": topic.id, "to_id": topic.id, "board_id": board.id}, session) == "Link the topic “Glaze” to the topic “Glaze” on the board “Kiln plan”"
    assert "the card “Fire on Saturday”" in tools.confirm_label("add_whiteboard_link", {"from_card_id": node.id, "to_card_id": node.id}, session)
    assert tools.confirm_label("add_map_node", {"text": "Clay", "board_id": board.id}) == f"Add “Clay” to map #{board.id}"
