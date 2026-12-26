"""A link is written as a note's first few words, so a rename offers to carry those too (roam 1226).

`[[Zebra protocol kickoff notes]]` reaches "Zebra protocol kickoff notes. Decide vendor. #work"; only
the whole opening line was looked for on a rename, so the short link went dead and nothing was said."""

from __future__ import annotations

import pytest

from tessellate.core import vault
from tests.test_wiki_rename_safety import (  # noqa: F401  # `signed_in` is its fixture
    _ask,
    _board,
    _content,
    _document,
    _edit,
    _note,
    _ok,
    _private,
    _retitle,
    signed_in,
)

OLD = "Zebra protocol kickoff notes. Decide vendor. #work"
NEW = "Quokka protocol kickoff notes. Decide vendor. #work"


def test_a_short_link_is_offered_and_rewritten_with_the_new_name(client):
    target = _note(client, OLD)
    note = _note(client, "Follow up on [[Zebra protocol kickoff notes]] before Monday")
    doc = _document(client, "Plan", "See [[zebra protocol|the protocol]].")

    offer = _edit(client, target["id"], NEW)["wiki_rename"]
    assert (offer["notes"], offer["documents"]) == (1, 1)
    assert offer["old_link"] == "Zebra protocol kickoff notes"
    assert offer["new_link"] == "Quokka protocol kickoff notes. Decide vendor"  # before the tag: a link holds no #
    assert "blocked" not in offer  # the whole line holds a #, which no link writes; the short name does

    assert _ok(_ask(client, "entries", target["id"], offer["old"]))["rewritten"] == 2
    assert _content(client, "entries", note["id"]) == "Follow up on [[Quokka protocol kickoff notes. Decide vendor]] before Monday"
    assert _content(client, "documents", doc["id"]) == "See [[Quokka protocol kickoff notes. Decide vendor|the protocol]]."


def test_a_short_link_that_still_reaches_the_note_is_left(client):
    target = _note(client, "Zebra protocol kickoff")
    note = _note(client, "See [[Zebra protocol]]")
    saved = _edit(client, target["id"], "Zebra protocol kickoff, second draft")
    assert saved["wiki_rename"] is None
    assert _content(client, "entries", note["id"]) == "See [[Zebra protocol]]"


def test_a_short_link_another_note_answered_first_is_not_taken(client):
    _note(client, "Budget review for March")
    target = _note(client, "Budget review for April")
    _note(client, "See [[Budget review]]")  # the older note answers it
    assert _edit(client, target["id"], "Spending in April")["wiki_rename"] is None


def test_a_long_first_line_still_carries_its_short_links(client):
    long = "Meeting with the whole department about the new timetable " + "and more " * 20
    target = _note(client, long)
    note = _note(client, "See [[Meeting with the whole department]]")
    offer = _edit(client, target["id"], "Timetable meeting with every member of staff")["wiki_rename"]
    assert offer["notes"] == 1
    _ok(_ask(client, "entries", target["id"], offer["old"]))
    assert _content(client, "entries", note["id"]) == "See [[Timetable meeting with every member of staff]]"


def _box(client, text, **headers):
    board = _ok(client.post("/whiteboard/boards", json={"name": "Wall", "type": "map"}, headers=headers))
    box = {"board_id": board["id"], "kind": "text", "x": 0, "y": 0, "width": 200, "height": 60, "data": {"content": text}}
    _ok(client.post("/whiteboard/objects", json=box, headers=headers))


@pytest.mark.parametrize("taken", ["document", "board", "newer note"])
def test_a_taken_new_name_blocks_the_rename_that_carries_short_links_too(client, taken):
    target = _note(client, "Zebra plan")
    doc = _document(client, "Index", "[[Zebra plan]] and [[Zebra]]")
    if taken == "document":
        _document(client, "Quokka plan")
    elif taken == "board":
        _board(client, "Quokka plan")
    else:
        _note(client, "Quokka plan")

    offer = _edit(client, target["id"], "Quokka plan")["wiki_rename"]
    assert offer["blocked"] == "taken"
    assert _ask(client, "entries", target["id"], "Zebra plan").status_code == 422
    assert _content(client, "documents", doc["id"]) == "[[Zebra plan]] and [[Zebra]]"


def test_a_short_link_takes_the_whole_new_name_never_a_stub(client):
    target = _note(client, "Zebra")
    _edit(client, target["id"], "Zebra protocol kickoff")  # the note's name, then a short link to it
    note = _note(client, "See [[Zebra]] and [[Zebra|the plan]]")
    offer = _edit(client, target["id"], "The quarterly budget")["wiki_rename"]
    assert offer["new_link"] == "The quarterly budget"
    _ok(_ask(client, "entries", target["id"], offer["old"]))
    assert _content(client, "entries", note["id"]) == "See [[The quarterly budget]] and [[The quarterly budget|the plan]]"


def test_a_short_link_only_in_a_private_note_is_counted_and_never_named_while_locked(client):
    target = _note(client, "Zebra protocol kickoff")
    secret = _note(client, "Secretly [[Zebra protocol]]")
    _private(client, secret["id"])
    offer = _edit(client, target["id"], "Quokka work")["wiki_rename"]
    assert offer["private"] == 1
    done = _ok(_ask(client, "entries", target["id"], offer["old"]))
    assert (done["rewritten"], done["private"]) == (0, 1)
    assert _content(client, "entries", secret["id"]) == "Secretly [[Zebra protocol]]"

    vault.close()
    offer = _ok(_ask(client, "entries", target["id"], "Zebra protocol kickoff", preview=True))
    assert offer["locked"] is True and "private" not in offer and "old_link" not in offer


def test_a_short_link_only_in_a_board_text_box_is_counted(client):
    target = _note(client, "Zebra protocol kickoff")
    _box(client, "go [[Zebra protocol]]")
    offer = _edit(client, target["id"], "Quokka work")["wiki_rename"]
    assert offer["boxes"] == 1
    assert _ok(_ask(client, "entries", target["id"], offer["old"]))["boxes"] == 1


@pytest.mark.parametrize("asked_from", ["all", "home"])
def test_a_link_in_another_space_is_that_spaces_own(client, asked_from):
    other = {"X-Workspace-ID": _ok(client.post("/spaces", json={"name": "Elsewhere"}))["id"]}
    theirs = _note(client, "Zebra plan", **other)
    holder = _note(client, "See [[Zebra plan]] and [[Zebra]]", **other)
    mine = _document(client, "Zebra plan", **{"X-Workspace-ID": "default"})
    here = _note(client, "Mine says [[Zebra plan]]", **{"X-Workspace-ID": "default"})
    _box(client, "go [[Zebra plan]]", **other)
    view = {"X-Workspace-ID": asked_from if asked_from == "all" else "default"}

    _retitle(client, mine["id"], "Gamma", **view)
    done = _ok(_ask(client, "documents", mine["id"], "Zebra plan", **view))
    assert done["rewritten"] == 1 and "boxes" not in done
    assert _ok(client.get(f"/entries/{here['id']}", headers=view))["content"] == "Mine says [[Gamma]]"
    assert _ok(client.get(f"/entries/{holder['id']}", headers=other))["content"] == "See [[Zebra plan]] and [[Zebra]]"
    assert theirs


def test_undo_puts_a_short_link_back(client):
    target = _note(client, "Zebra protocol kickoff")
    note = _note(client, "See [[Zebra protocol]]")
    offer = _edit(client, target["id"], "Quokka work")["wiki_rename"]
    done = _ok(_ask(client, "entries", target["id"], offer["old"]))
    assert _content(client, "entries", note["id"]) == "See [[Quokka work]]"
    back = _ok(client.post("/entries/wiki/undo", json={"notes": done["notes"], "documents": done["documents"]}))
    assert back["restored"] == 1
    assert _content(client, "entries", note["id"]) == "See [[Zebra protocol]]"


def test_a_binned_note_carrying_the_short_link_is_left_alone(client):
    target = _note(client, "Zebra protocol kickoff")
    gone = _note(client, "See [[Zebra protocol]]")
    client.delete(f"/entries/{gone['id']}")
    assert _edit(client, target["id"], "Quokka work")["wiki_rename"] is None


@pytest.mark.parametrize(
    "name",
    [
        "Call Dr. Singh about results",
        "Meet at St. John's hall",
        "Ask J. K. Rowling today",
        "Release 2. Final notes",
    ],
)
def test_a_tagged_first_line_takes_the_words_before_the_tag_never_a_stub(client, name):
    target = _note(client, "Zebra protocol kickoff")
    note = _note(client, "See [[Zebra protocol]]")
    offer = _edit(client, target["id"], f"{name} #work")["wiki_rename"]
    assert offer["new_link"] == name
    _ok(_ask(client, "entries", target["id"], offer["old"]))
    assert _content(client, "entries", note["id"]) == f"See [[{name}]]"


def test_the_offer_names_a_link_as_a_public_note_writes_it(client):
    target = _note(client, "Zebra protocol kickoff notes")
    public = _note(client, "See [[Zebra protocol]]")
    secret = _note(client, "Secretly [[Zebra protocol kickoff]]")
    _private(client, secret["id"])
    offer = _edit(client, target["id"], "Quokka work")["wiki_rename"]
    assert (offer["old_link"], offer["notes"], offer["private"]) == ("Zebra protocol", 1, 1)
    assert public
