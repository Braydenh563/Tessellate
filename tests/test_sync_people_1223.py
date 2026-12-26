"""Contacts, goals and chats across a sync (L-general-3191). The pairs are `test_sync_segments.py`'s."""

from __future__ import annotations

import json
from datetime import timedelta

from sqlalchemy import select

from tessellate.core.database import Bookmark, Contact, ContactInteraction, ContactRelation, Conversation, Goal, GoalItem, Reminder
from tessellate.core import sync_state
from tessellate.entry import manager, sync_extras, sync_kinds, sync_left, sync_people, sync_rows
from tessellate.entry.bin import including_binned
from tessellate.entry.manager_private import set_private
from tessellate.repo import bookmarks, contact_relations, contacts, conversations, goal_notes, goals, other_names
from tests.test_folder_sync_q34 import settle, two  # noqa: F401
from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_media_1223 import change, every, png, put
from tests.test_sync_segments import Notebook, _at, pair  # noqa: F401


def person(book: Notebook, name: str = "Sam Lee", minute: int = 1, log: tuple = (), also: tuple = (), **more: object) -> Contact:
    row = contacts.create(book.session, name=name, **more)
    for text, notes in log:
        contacts.add_interaction(book.session, row, at=_at(minute), text=text, note_ids=notes)
    for other in also:
        other_names.add(book.session, other, contact=row, anyway=True)
    row.created_at, row.updated_at = _at(minute), _at(minute)
    book.session.commit()
    return row


def page(book: Notebook, n: int = 0) -> dict:
    return contacts.page(book.session, every(book, Contact)[n])


def aim(book: Notebook, title: str = "Fix the boiler", minute: int = 1, steps: tuple = ("Ring Sam",), **more: object) -> Goal:
    row = goals.create(book.session, title, items=[{"text": s} for s in steps], **more)
    book.session.commit()
    change(book, row, minute, created_at=_at(minute))
    return row


def steps(book: Notebook, n: int = 0) -> list[str]:
    return [x.text for x in goals.items_of(book.session, every(book, Goal)[n].id)]


def chat(book: Notebook, *said: str, title: str = "Boiler", minute: int = 1, **last: object) -> Conversation:
    messages = [{"role": "assistant" if n % 2 else "user", "content": text} for n, text in enumerate(said)]
    messages[-1].update(last)
    row = Conversation(title=title, messages=json.dumps(messages), created_at=_at(minute), updated_at=_at(minute))
    book.session.add(row)
    book.session.commit()
    return row


def turns(book: Notebook, n: int = 0) -> list[dict]:
    return json.loads(every(book, Conversation)[n].messages)


def quiet(*pulls: dict) -> bool:
    return all(p["error"] == "" and p["applied"] == p["conflicts"] == 0 for p in pulls)


# --- contacts ----------------------------------------------------------------------


def test_a_contact_arrives_whole_and_does_not_come_back(pair):  # noqa: F811
    a, b, pull, _ = pair
    b.write("Takes the first id", 1)
    note = a.write("Quote from Sam", 1)
    person(a, log=(("Rang about the boiler", [note.id]),), also=("Sammy",), description="The plumber",
           details=[{"kind": "phone", "label": "work", "value": "0499 888 777"}], fields=[{"label": "Company", "value": "Lee and Co"}],
           birthday="28 December")
    pull(b)
    there, here = page(a), page(b)
    for key in ("name", "also_called", "description", "details", "fields", "birthday", "created_at", "updated_at"):
        assert there[key] == here[key], key
    assert [(x["at"], x["text"], [n["title"] for n in x["notes"]]) for x in here["log"]] == [(_at(1).replace(tzinfo=None).isoformat(), "Rang about the boiler", ["Quote from Sam"])] or \
        here["log"][0]["text"] == "Rang about the boiler" and here["log"][0]["notes"][0]["title"] == "Quote from Sam"
    pull(a)
    assert quiet(pull(b), pull(a)) and len(every(a, Contact)) == len(every(b, Contact)) == 1


def test_a_change_to_the_log_alone_travels_and_keeps_a_private_notes_link(keyed):  # noqa: F811
    a, b, pull, keys = keyed
    person(a, log=(("Rang", []), ("Came round", [])))
    pull(b)
    keys.at(b)
    secret = b.write("What Sam owes", 2)
    [first, _] = b.session.scalars(select(ContactInteraction).order_by(ContactInteraction.id))
    contacts.link_note(b.session, every(b, Contact)[0], first.id, secret.id)
    set_private(b.session, secret, True)
    b.session.commit()
    keys.at(a)
    row = every(a, Contact)[0]
    before = row.updated_at
    contacts.remove_interaction(a.session, row, a.session.scalars(select(ContactInteraction).order_by(ContactInteraction.id.desc())).first().id)
    a.session.commit()
    assert row.updated_at > before
    change(a, row, 900_000)
    pull(b)
    [left] = b.session.scalars(select(ContactInteraction))
    assert left.text == "Rang"
    assert b.session.scalars(select(contacts.ContactNote.entry_id)).all() == [secret.id]
    pull(a)
    assert "What Sam owes" not in json.dumps(page(a)) and page(a)["log"][0]["notes"] == []


def test_a_contact_changed_on_both_keeps_what_only_one_says_as_a_second(pair):  # noqa: F811
    a, b, pull, _ = pair
    person(a, description="Plumber")
    pull(b)
    change(a, every(a, Contact)[0], 10, description="Plumber, dear")
    change(b, every(b, Contact)[0], 20, description="Plumber, cheap")
    pull(a)
    pull(b)
    for book in (a, b):
        assert sorted(c.description for c in every(book, Contact)) == ["Plumber, cheap", "Plumber, dear"]
    assert quiet(pull(a), pull(b))


def test_a_private_contact_stays_home_and_one_made_private_later_is_taken_back(keyed):  # noqa: F811
    a, b, pull, keys = keyed
    person(a, "Doctor Who", is_private=True)
    person(a, "Sam Lee", 2)
    pull(b)
    assert [c.name for c in every(b, Contact)] == ["Sam Lee"]
    keys.at(a)
    contacts.set_private(a.session, every(a, Contact)[1], True)
    a.session.commit()
    pull(b)
    assert every(b, Contact) == []
    assert "2 private contacts" in sync_left.said(a.session, "network")


def test_a_deleted_contact_goes_unless_it_was_changed_there(pair):  # noqa: F811
    a, b, pull, _ = pair
    person(a, "Sam Lee")
    person(a, "Ann Poe", 2)
    pull(b)
    change(b, every(b, Contact)[1], 9, description="Moved to Leeds")
    for row in every(a, Contact):
        contacts.delete(a.session, row)
    a.session.commit()
    pull(b)
    assert [c.name for c in every(b, Contact) if c.deleted_at is None] == ["Ann Poe"]
    with including_binned(a.session):
        gone = next(c for c in every(a, Contact) if c.name == "Sam Lee")
        contacts.purge(a.session, gone)
    a.session.commit()
    pull(b)  # emptied out of the bin there, so out of the one here
    assert {(c.description, c.deleted_at is None) for c in every(b, Contact)} == {("", False), ("Moved to Leeds", True)}


def links_on(book: Notebook) -> set[tuple[str, str]]:
    """(a contact's name, "kind name" of each contact on its page)."""
    return {(c.name, f"{r['kind']} {r['name']}") for c in every(book, Contact) for r in contact_relations.listing(book.session, c)}


def linked(book: Notebook, one: str, other: str, kind: str) -> None:
    named = {c.name: c for c in every(book, Contact)}
    contact_relations.link(book.session, named[one], named[other], kind)
    book.session.commit()


def unlinked(book: Notebook, one: str) -> None:
    contact = next(c for c in every(book, Contact) if c.name == one)
    contact_relations.unlink(book.session, contact, contact_relations.of(book.session, contact.id)[0].id)
    book.session.commit()


def test_links_between_contacts_travel_and_one_taken_off_goes(pair):  # noqa: F811
    a, b, pull, _ = pair
    person(b, "Takes the first id")
    person(a, "Sam Lee")
    person(a, "Ann Poe", 2)
    linked(a, "Sam Lee", "Ann Poe", "manager")
    pull(b)
    assert links_on(b) == {("Sam Lee", "manager Ann Poe"), ("Ann Poe", "report Sam Lee")}
    pull(a)  # the one only they had
    assert quiet(pull(a), pull(b))
    assert links_on(a) == links_on(b)
    unlinked(b, "Ann Poe")
    pull(a)
    pull(b)
    assert links_on(a) == links_on(b) == set()
    linked(b, "Ann Poe", "Sam Lee", "friend")
    pull(a)
    assert links_on(a) == {("Sam Lee", "friend Ann Poe"), ("Ann Poe", "friend Sam Lee")}
    pull(b)  # both have it now
    unlinked(a, "Sam Lee")
    linked(a, "Sam Lee", "Ann Poe", "colleague")  # its kind changed: both happen in one pull
    pull(b)
    assert links_on(b) == {("Sam Lee", "colleague Ann Poe"), ("Ann Poe", "colleague Sam Lee")}


def test_a_link_to_a_private_contact_is_not_told(keyed):  # noqa: F811
    a, b, pull, _ = keyed
    person(a, "Doctor Who", is_private=True)
    person(a, "Sam Lee", 2)
    with including_binned(a.session):
        sam, doctor = sorted(every(a, Contact), key=lambda c: c.is_private)
        a.session.add(ContactRelation(contact_id=sam.id, other_id=doctor.id, kind="friend"))
    a.session.commit()
    pull(b)
    assert [c.name for c in every(b, Contact)] == ["Sam Lee"] and b.session.scalars(select(ContactRelation)).all() == []
    pull(a)
    assert len(a.session.scalars(select(ContactRelation)).all()) == 1  # it stays here


def test_the_contacts_list_keeps_the_key_an_older_version_reads(pair):  # noqa: F811
    """A version from before contact links refuses a list with no "on" object in `more` as damaged."""
    a, _b, _pull, _ = pair
    person(a, "Sam Lee")
    names = sync_extras.Names(a.session, a.device, sync_state.arrived(a.dir), a.dir)
    more = sync_rows.export(a.session, a.dir, names, next(k for k in sync_kinds.KINDS if k.name == "contact"))["more"]
    assert more["on"] == {} and "links" in more


def test_a_link_to_one_made_private_and_back_is_still_here(keyed):  # noqa: F811
    """The other computer no longer holds the contact, so its list saying nothing of the link is not an unlinking."""
    a, b, pull, _ = keyed
    person(a, "Sam Lee")
    person(a, "Ann Poe", 2)
    linked(a, "Sam Lee", "Ann Poe", "friend")
    pull(b)
    pull(a)
    contacts.set_private(a.session, next(c for c in every(a, Contact) if c.name == "Ann Poe" or c.is_private), True)
    a.session.commit()
    pull(b)
    contacts.set_private(a.session, next(c for c in every(a, Contact) if c.name == "Ann Poe" or c.is_private), False)
    a.session.commit()
    pull(a)  # before the other has it back
    assert len(a.session.scalars(select(ContactRelation)).all()) == 1
    pull(b)
    pull(a)
    assert len(a.session.scalars(select(ContactRelation)).all()) == 1 and len(b.session.scalars(select(ContactRelation)).all()) == 1


def test_contact_links_leave_what_saved_links_are_put_on_alone(pair):  # noqa: F811
    """Two kinds are attached three ways, each against its own last time: a note taken off a saved link stays off."""
    a, b, pull, _ = pair
    note = a.write("Read this", 1)
    mark = bookmarks.create(a.session, url="https://example.com/a", title="A")
    bookmarks.attach_to_entry(a.session, note.id, mark[0].id)
    a.session.commit()
    person(a, "Sam Lee")
    person(a, "Ann Poe", 2)
    linked(a, "Sam Lee", "Ann Poe", "friend")
    pull(b)
    pull(b)
    bookmarks.detach_from_entry(b.session, b.notes()[0].id, every(b, Bookmark)[0].id)
    b.session.commit()
    pull(b)
    assert bookmarks.attached_to_entry(b.session, b.notes()[0].id) == []


# --- goals -------------------------------------------------------------------------


def test_a_goal_arrives_with_its_steps_their_notes_and_reminders(pair):  # noqa: F811
    a, b, pull, _ = pair
    b.write("Takes the first id", 1)
    note = a.write("The quote", 1)
    ring = Reminder(text="Ring Sam", due_at=_at(0) + timedelta(days=30), created_at=_at(1))
    a.session.add(ring)
    goal = aim(a, steps=("Ring Sam", "Pay"), target_date="2027-01-31", term="short")
    first, second = goals.items_of(a.session, goal.id)
    first.reminder_id, second.done_at = ring.id, _at(3)
    goal_notes.link(a.session, goal.id, note.id)
    goal_notes.link(a.session, goal.id, note.id, second.id)
    a.session.commit()
    change(a, goal, 4)
    pull(b)
    [there] = every(b, Goal)
    one, two_ = goals.items_of(b.session, there.id)
    assert (there.title, there.target_date, there.term, one.text, two_.text, two_.done_at) == (
        "Fix the boiler", "2027-01-31", "short", "Ring Sam", "Pay", _at(3))
    assert b.session.get(Reminder, one.reminder_id).text == "Ring Sam"
    links = goal_notes.links_of(b.session, there.id)
    assert {x["item_id"] for x in links} == {None, two_.id} and {b.session.get(manager.Entry, x["entry_id"]).content for x in links} == {"The quote"}
    pull(a)
    assert quiet(pull(b), pull(a))


def test_a_step_ticked_added_or_taken_off_travels(pair):  # noqa: F811
    a, b, pull, _ = pair
    goal = aim(a, steps=("One", "Two"))
    pull(b)
    there = every(b, Goal)[0]
    was = there.updated_at
    goals.update_item(b.session, there.id, goals.items_of(b.session, there.id)[0].id, done=True)
    b.session.commit()
    assert every(b, Goal)[0].updated_at > was  # a tick alone is a change
    goals.add_item(b.session, there, "Three")
    goals.delete_item(b.session, there.id, goals.items_of(b.session, there.id)[1].id)
    b.session.commit()
    pull(a)
    assert [(x.text, bool(x.done_at)) for x in goals.items_of(a.session, goal.id)] == [("One", True), ("Three", False)]
    assert quiet(pull(a), pull(b))


def test_a_goal_changed_on_both_keeps_a_step_only_one_has(pair):  # noqa: F811
    a, b, pull, _ = pair
    aim(a)
    pull(b)
    for book, minute, text in ((a, 10, "Only on a"), (b, 20, "Only on b")):
        goals.add_item(book.session, every(book, Goal)[0], text)
        book.session.commit()
        change(book, every(book, Goal)[0], minute)
    pull(a)
    pull(b)
    for book in (a, b):
        assert sorted(steps(book, n) for n in range(2)) == [["Ring Sam", "Only on a"], ["Ring Sam", "Only on b"]]
    assert quiet(pull(a), pull(b))


def test_a_goals_private_note_is_not_named_and_its_link_stays(keyed):  # noqa: F811
    a, b, pull, keys = keyed
    goal = aim(a)
    secret = a.write("The doctor said", 1)
    goal_notes.link(a.session, goal.id, secret.id, goals.items_of(a.session, goal.id)[0].id)
    set_private(a.session, secret, True)
    a.session.commit()
    pull(b)
    assert goal_notes.links_of(b.session, every(b, Goal)[0].id) == []
    change(b, every(b, Goal)[0], 900_000, title="Fix it all")
    pull(a)
    assert every(a, Goal)[0].title == "Fix it all" and [x["entry_id"] for x in goal_notes.links_of(a.session, goal.id)] == [secret.id]


def test_a_deleted_goal_goes_and_a_repeating_list_keeps_its_past(pair):  # noqa: F811
    a, b, pull, _ = pair
    past = [{"start": "2026-10-30", "items": [{"text": "Bins", "done": True}]}]
    aim(a, "Chores", kind="list", repeat="weekly", steps=("Bins",))
    aim(a, "Gone soon", 2)
    change(a, every(a, Goal)[0], 3, history=json.dumps(past))
    pull(b)
    assert (every(b, Goal)[0].repeat, json.loads(every(b, Goal)[0].history)) == ("weekly", past)
    goals.delete(a.session, every(a, Goal)[1].id)
    a.session.commit()
    pull(b)
    assert [g.title for g in every(b, Goal) if g.deleted_at is None] == ["Chores"]
    with including_binned(a.session):
        goals.purge(a.session, every(a, Goal)[1])
    a.session.commit()
    pull(b)
    assert [g.title for g in every(b, Goal)] == ["Chores"] and len(b.session.scalars(select(GoalItem)).all()) == 1


# --- chats -------------------------------------------------------------------------


def test_a_chat_arrives_and_what_it_names_is_found_there(pair):  # noqa: F811
    a, b, pull, _ = pair
    b.write("Takes the first id", 1)
    put(b, "own.png", png(9))
    note, photo = a.write("The quote is 400", 1), put(a, "a.png", png(1))
    first = chat(a, "Hello", "Hi")
    chat(a, "What did Sam ask?", f"400, see [it](#/notes/{note.id})", title="Quote", minute=2, raw_results=[{"id": note.id, "content": "The quote is 400"}, {"id": 999, "content": "gone"}],
         connected_ids=[note.id, 999], frame={"note_ids": [note.id], "refs": [{"kind": "note", "id": note.id}]}, sentence_grounding=[{"sentence": "400", "note_id": note.id}],
         acts=[{"do": "delete"}], resume={"token": "x"}, image_media_ids=[photo.id])
    change(a, every(a, Conversation)[1], 3, forked_from_id=first.id, forked_at_turn=1, folder="House", pinned=True)
    pull(b)
    there = next(n for n in b.notes() if n.content == "The quote is 400")
    [one, two_], answer = every(b, Conversation), turns(b, 1)[1]
    assert there.id != note.id and answer["content"] == f"400, see [it](#/notes/{there.id})"
    assert [r["id"] for r in answer["raw_results"]] == answer["connected_ids"] == answer["frame"]["note_ids"] == [there.id]
    assert answer["frame"]["refs"] == [{"kind": "note", "id": there.id}] and answer["sentence_grounding"] == [{"sentence": "400", "note_id": there.id}]
    assert answer["image_media_ids"] == [every(b)[1].id] and "acts" not in answer and "resume" not in answer
    assert (two_.forked_from_id, two_.forked_at_turn, two_.folder, two_.pinned, two_.updated_at) == (one.id, 1, "House", True, _at(3))
    pull(a)
    assert quiet(pull(b), pull(a)) and "acts" in turns(a, 1)[1]  # what stayed out does not go back as a change


def test_a_chat_gone_on_with_on_both_is_two_chats(pair):  # noqa: F811
    a, b, pull, _ = pair
    chat(a, "Hello", "Hi")
    pull(b)
    for book, minute, text in ((a, 10, "From a"), (b, 20, "From b")):
        row = every(book, Conversation)[0]
        change(book, row, minute, messages=json.dumps([*json.loads(row.messages), {"role": "user", "content": text}]))
    pull(a)
    pull(b)
    for book in (a, b):
        assert sorted((c.title, json.loads(c.messages)[-1]["content"]) for c in every(book, Conversation)) == [
            ("Boiler", "From b"), ("Boiler (as it was here)", "From a")]
    assert quiet(pull(a), pull(b))


def test_a_chats_private_note_is_not_named(keyed):  # noqa: F811
    a, b, pull, _ = keyed
    secret = a.write("The doctor said rest", 1)
    chat(a, "What now?", "Rest", raw_results=[{"id": secret.id, "content": "The doctor said rest"}], connected_ids=[secret.id])
    set_private(a.session, secret, True)
    a.session.commit()
    pull(b)
    assert not turns(b)[1].get("raw_results") and not turns(b)[1].get("connected_ids") and "doctor" not in every(b, Conversation)[0].messages


def test_a_deleted_chat_goes_and_a_damaged_one_is_not_taken(pair):  # noqa: F811
    a, b, pull, links = pair
    row = chat(a, "Hello", "Hi")
    pull(b)
    conversations.delete(a.session, row)
    manager.log_action(a.session, "deleted", "conversation", row.id)
    chat(a, "New", "One", minute=3)
    items = links[b.dir].items
    links[b.dir].items = lambda kind, sids, me: [{**x, "messages": [{"role": "system", "content": "x"}]} if kind == "conversation" else x for x in items(kind, sids, me)]
    a.session.commit()
    assert pull(b)["error"] == "" and every(b, Conversation) == []


def test_all_three_through_the_folder(two):  # noqa: F811
    a, b, folder = two
    person(a)
    aim(a)
    chat(a, "Hello", "Hi")
    settle(a, b, folder)
    assert ([c.name for c in every(b, Contact)], steps(b), len(turns(b))) == (["Sam Lee"], ["Ring Sam"], 2)


def test_a_row_that_landed_with_something_missing_is_not_sent_back_as_a_change(pair):  # noqa: F811
    """The version a computer took is remembered beside what the row became there (`as`)."""
    a, b, pull, links = pair
    note = a.write("Not there yet", 1)
    goal = aim(a)
    goal_notes.link(a.session, goal.id, note.id)
    a.session.commit()
    change(a, goal, 2)
    with including_binned(a.session):
        items = links[b.dir].fetch
        links[b.dir].fetch = items
    pull(b)
    pull(a)
    assert [x["entry_id"] for x in goal_notes.links_of(a.session, goal.id)] == [note.id]
    b_goal = every(b, Goal)[0]
    assert b_goal.updated_at == _at(2)  # writing its steps did not make it a change of today
