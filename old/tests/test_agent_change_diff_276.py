"""Every agent edit shows its lines out and in under its change row (L-chat-276).

Only `edit_note` drew the before-and-after; an accepted `edit_document`, a board item's
new text and a renamed tag showed a label alone, so what changed was not on the screen.
The old value is the Undo's argument (the same tool, back to before), so each diff is
read from the call's own arguments and its Undo, with no second read of the database."""
from tessellate.ai.plan_writes import change_diff as _change_diff


def _undo(tool, **arguments):
    return {"tool": tool, "arguments": arguments}


def test_a_note_edit_keeps_its_diff():
    diff = _change_diff("edit_note", {"note_id": 1, "content": "a\nB"}, _undo("edit_note", note_id=1, content="a\nb"))
    assert diff == {"removed": ["b"], "added": ["B"], "more": 0}


def test_an_accepted_document_edit_shows_its_lines_out_and_in():
    diff = _change_diff(
        "edit_document",
        {"document_id": 4, "content": "# Plan\nShip on Friday."},
        _undo("edit_document", document_id=4, content="# Plan\nShip on Monday."),
    )
    assert diff == {"removed": ["Ship on Monday."], "added": ["Ship on Friday."], "more": 0}


def test_a_board_items_new_text_shows_the_old_text():
    diff = _change_diff(
        "edit_board_item",
        {"kind": "object", "item_id": 9, "text": "Launch review"},
        _undo("edit_board_item", kind="object", item_id=9, text="Launch"),
    )
    assert diff == {"removed": ["Launch"], "added": ["Launch review"], "more": 0}


def test_a_board_items_colour_alone_has_no_text_diff():
    undo = _undo("edit_board_item", kind="object", item_id=9, color="#fff")
    assert _change_diff("edit_board_item", {"kind": "object", "item_id": 9, "color": "#000"}, undo) is None


def test_a_renamed_tag_shows_the_old_name_and_the_new():
    diff = _change_diff("rename_tag", {"old": "todo", "new": "tasks"}, _undo("rename_tag", old="tasks", new="todo"))
    assert diff == {"removed": ["#todo"], "added": ["#tasks"], "more": 0}


def test_a_write_with_no_old_value_has_no_diff():
    assert _change_diff("create_note", {"content": "x"}, _undo("delete_note", note_id=3)) is None
    assert _change_diff("edit_document", {"document_id": 4, "content": "x"}, None) is None


def test_a_filing_move_shows_each_note_out_of_and_into_its_category():
    """L-general-758: the librarian's moves had a label and no before and after."""
    undo = _undo("move_notes", ids=[1, 2], restore_categories=[
        {"id": 1, "category": "Inbox", "title": "Pasta"}, {"id": 2, "category": "Work"}])
    diff = _change_diff("move_notes", {"ids": [1, 2], "category": "Recipes"}, undo)
    assert diff == {"removed": ["Pasta: Inbox", "Note 2: Work"], "added": ["Pasta: Recipes", "Note 2: Recipes"], "more": 0}


def test_a_move_to_a_space_has_no_category_diff():
    assert _change_diff("move_notes", {"ids": [1], "space": "S"}, _undo("move_notes", ids=[1], restore_spaces={"1": "x"})) is None
