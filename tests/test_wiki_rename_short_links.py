"""A link is written as a note's first few words, so a rename offers to carry those too (roam 1226).

`[[Zebra protocol kickoff notes]]` reaches "Zebra protocol kickoff notes. Decide vendor. #work"; only
the whole opening line was looked for on a rename, so the short link went dead and nothing was said."""

from __future__ import annotations

from tests.test_wiki_rename_safety import (  # noqa: F401  # `signed_in` is its fixture
    _ask,
    _content,
    _document,
    _edit,
    _note,
    _ok,
    signed_in,
)

OLD = "Zebra protocol kickoff notes. Decide vendor. #work"
NEW = "Quokka protocol kickoff notes. Decide vendor. #work"


def test_a_short_link_is_offered_and_rewritten_in_as_many_words(client):
    target = _note(client, OLD)
    note = _note(client, "Follow up on [[Zebra protocol kickoff notes]] before Monday")
    doc = _document(client, "Plan", "See [[zebra protocol|the protocol]].")

    offer = _edit(client, target["id"], NEW)["wiki_rename"]
    assert (offer["notes"], offer["documents"]) == (1, 1)
    assert offer["old_link"] == "Zebra protocol kickoff notes"
    assert offer["new_link"] == "Quokka protocol kickoff notes"
    assert "blocked" not in offer  # the whole line holds a #, which no link writes; the short name does

    assert _ok(_ask(client, "entries", target["id"], offer["old"]))["rewritten"] == 2
    assert _content(client, "entries", note["id"]) == "Follow up on [[Quokka protocol kickoff notes]] before Monday"
    assert _content(client, "documents", doc["id"]) == "See [[Quokka protocol|the protocol]]."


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
    assert _content(client, "entries", note["id"]) == "See [[Timetable meeting with every member]]"
