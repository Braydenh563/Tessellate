"""The filing record (L-general-604): beside the category, filing offers a title for a
note with no heading, the gist of a long note and related notes with a link type and why.
Nothing is written until taken; taking the title is an undoable edit."""

from __future__ import annotations

from tessellate.core.database import Entry
from tessellate.entry import filing_offer, manager, manager_links

LONG_FIRST = "Golf grip practice with the new driver at the range this morning, slicing less than last week"


def test_a_title_comes_from_the_first_clause_of_a_long_first_line():
    assert filing_offer.suggested_title(LONG_FIRST + ".\nMore later.") == "Golf grip practice with the new driver"
    assert filing_offer.suggested_title("met Sam about the budget review: numbers due Friday, and the hiring plan after that") == "Met Sam about the budget review"


def test_no_title_is_offered_where_one_is_not_needed():
    assert filing_offer.suggested_title("# Golf\n\n" + LONG_FIRST) == ""  # has a heading
    assert filing_offer.suggested_title("Golf grip notes\n\nslicing less than last week at the range") == ""  # short first line
    assert filing_offer.suggested_title("buy milk") == ""  # too short to need one


def test_the_link_type_is_the_one_kind_the_note_names():
    assert filing_offer.link_type("This is an example of a hook shot, for example on hole 4.") == "example_of"
    assert filing_offer.link_type("Plain words about golf.") == "related"
    assert filing_offer.link_type("For example, this contradicts the coach.") == "related"  # two kinds: no guess


def _make(session, content):
    entry = manager.create_entry(session, content=content, category_name="Hobbies")
    session.commit()
    return entry


def test_related_notes_share_rare_words_and_skip_linked_and_private(session):
    golf = _make(session, "Golf lesson: grip pressure, slicing drives, driver tee height at the range.")
    other = _make(session, "Golf driver slicing again; tee height lower fixed the slicing at the range.")
    hidden = _make(session, "Golf slicing driver tee range notes kept private.")
    hidden.is_private = True
    _make(session, "Lentil soup with cumin and lemon.")
    session.commit()
    found = filing_offer.related(session, golf)
    assert [row["id"] for row in found] == [other.id]
    assert found[0]["link_type"] == "related" and found[0]["type_label"] == "Related"
    assert "“slicing”" in found[0]["reason"]  # the word as written, not its stem
    manager_links.create_link(session, golf, other)
    assert filing_offer.related(session, golf) == []


def test_the_record_rides_the_filing_status_once_settled(client, session):
    words = " ".join(["The long walk round the lake taught me more about pacing than any plan did."] * 12)
    made = client.post("/entries", json={"content": words, "category": "Hobbies"})
    entry_id = made.json()["id"]
    status = client.get(f"/entries/{entry_id}/filing").json()
    offer = status["offer"]
    assert offer["title"] and offer["gist"].startswith("The long walk round the lake")
    assert offer["related"] == []


def test_taking_the_title_writes_a_heading_once(client, session):
    made = client.post("/entries", json={"content": LONG_FIRST + ". Tomorrow the putting green.", "category": "Hobbies"})
    entry_id = made.json()["id"]
    taken = client.post(f"/entries/{entry_id}/filing/title")
    assert taken.status_code == 200
    session.expire_all()
    content = session.get(Entry, entry_id).content
    assert content.startswith("# Golf grip practice with the new driver\n\n" + LONG_FIRST)
    again = client.post(f"/entries/{entry_id}/filing/title")
    assert again.status_code == 409  # a heading now: nothing more to offer


def test_a_near_copy_is_not_offered_as_related(session):
    golf = _make(session, "Golf lesson: grip pressure, slicing drives, driver tee height at the range.")
    _make(session, "Golf lesson: grip pressure, slicing drives, driver tee height at the range again.")
    assert filing_offer.related(session, golf) == []
