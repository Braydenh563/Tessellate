"""The composer reads a question that names a kind of item and a subject (L-chat-2880; the owner,
2026-12-22: "all app items and things should be able to show in the matching records and be
retrieved by the composer and ai"). The wordings here are not the ones the finding quoted."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

import tests._seed_r9_1109 as sd
from tessellate.ai import composer_kind_asks
from tessellate.core.database import Bookmark, Document, Goal, Reminder
from tessellate.core.database_models_more import MediaUpload, Recording
from tessellate.entry import manager
from tessellate.repo import contacts

TODAY = date(2026, 11, 9)


@pytest.mark.parametrize(
    ("typed", "kind", "subject"),
    [
        ("which pdfs deal with the lighthouse", "file", "lighthouse"),
        ("are there any spreadsheets concerning the budget?", "file", "budget"),
        ("do we have photographs of the lighthouse", "image", "lighthouse"),
        ("any flowcharts covering onboarding", "diagram", "onboarding"),
        ("give me the whiteboards for the house move", "board", "house move"),
        ("is there a mind map on the wedding", "map", "wedding"),
        ("show every voice memo mentioning Priya", "recording", "priya"),
        ("find me saved links related to gardening", "bookmark", "gardening"),
        ("what websites have I saved about sourdough", "bookmark", "sourdough"),
        ("have i got any targets to do with running", "goal", "running"),
        ("reminders that mention the dentist", "reminder", "dentist"),
        ("what to-dos relate to the kitchen", "task", "kitchen"),
        ("which action items involve Sam", "task", "sam"),
        ("who do I know at Acme", "contact", "acme"),
        ("people connected with the allotment", "contact", "allotment"),
        ("have we chatted about the roof", "chat", "roof"),
        ("did I ever ask you about tide times", "chat", "tide times"),
        ("can you list docs regarding the lease please", "document", "lease"),
        #: The kind alone, for the two kinds no other reader lists.
        ("list all my contacts", "contact", ""),
        ("address book", "contact", ""),
        ("what are my bookmarks", "bookmark", ""),
        ("show me the saved links", "bookmark", ""),
        #: Answered with the app's help page for Bookmarks (audit 1222).
        ("what's in my bookmarks", "bookmark", ""),
    ],
)
def test_a_kind_and_its_subject_are_read(typed, kind, subject):
    assert composer_kind_asks.read(typed, TODAY) == (kind, subject)


@pytest.mark.parametrize(
    "typed",
    [
        "reminders for today",
        "documents from last week",
        "tasks due this week",
        "reminders about it",
        "goals that are overdue",
        "which board has the most cards",
        "documents with the most words",
        "what files do I have",
        "my goals",
        "notes about the lighthouse",
        "how do I add a contact",
        "delete the reminder about the plumber",
        "remind me about the dentist tomorrow",
        "the lighthouse documents are out of date",
        "links between my notes about gardening",
        "what did I say about the roof",
        "my documents about the roof and how many words are in them",
        "the file says the roof is fine",
    ],
)
def test_other_questions_are_left_to_their_own_readers(typed):
    assert composer_kind_asks.read(typed, TODAY) is None, composer_kind_asks.read(typed, TODAY)


@pytest.fixture()
def shed(client, session, monkeypatch, unlocked_vault):
    """One of each kind about a lighthouse, and a note that only mentions it."""
    sd.fix_clock(monkeypatch)
    manager.create_entry(session, "# Coast trip\n\n- [ ] photograph the lighthouse steps\n\nWe stay near the lighthouse.", category_name="Uncategorised")
    made = {
        "reminder": Reminder(text="Book the lighthouse tour", due_at=sd.NOW + timedelta(days=2)),
        "goal": Goal(title="Paint the lighthouse picture", kind="goal"),
        "bookmark": Bookmark(url="https://example.com/beacons", title="Lighthouse keepers of Scotland"),
        "document": Document(title="Lighthouse history", content="Built in 1830."),
        "recording": Recording(title="Lighthouse walk audio", filename="a.webm", state="saved"),
        "image": MediaUpload(filename="b.png", original_name="lighthouse-dusk.png"),
    }
    session.add_all(made.values())
    session.commit()
    made["contact"] = contacts.create(session, name="Ines Varga", description="Lighthouse warden")
    contacts.create(session, name="Ines Secret", description="Lighthouse diver", is_private=True)
    session.commit()
    return {kind: row.id for kind, row in made.items()}


def _final(result: dict) -> str:
    finals = [e["text"] for e in result["events"] if e.get("type") == "answer_final"]
    return finals[-1] if finals else result["text"]


@pytest.mark.parametrize("notes_only", [True, False])
@pytest.mark.parametrize(
    ("typed", "kind", "address"),
    [
        ("any reminders concerning the lighthouse", "reminder", "#/reminders/{}"),
        ("which targets involve the lighthouse", "goal", "#/notes/goals/{}"),
        ("saved links related to the lighthouse", "bookmark", "#/library/links/{}"),
        ("is there a voice memo on the lighthouse", "recording", "#/library/recording/{}"),
        ("do we have photographs of the lighthouse", "image", "#/library/image/{}"),
        ("who do I know at the lighthouse", "contact", "#/library/contacts/{}"),
    ],
)
def test_each_kind_is_answered_with_its_items_and_their_records(client, shed, typed, kind, address, notes_only):
    result = sd.ask(client, typed, notes_only=notes_only)
    said = _final(result)
    assert f"]({address.format(shed[kind])})" in said, said
    metas = [e for e in result["events"] if e.get("type") == "meta"]
    listed = {(row.get("kind"), row["id"]) for row in (metas[-1].get("raw_results") or [])} if metas else set()
    assert (kind, shed[kind]) in listed, (listed, said)
    assert "Secret" not in said


def test_tasks_about_a_subject_name_reminders_goals_and_open_lines(client, shed):
    said = _final(sd.ask(client, "which action items involve the lighthouse"))
    for needle in (f"(#/reminders/{shed['reminder']})", f"(#/notes/goals/{shed['goal']})", "photograph the lighthouse steps", "Coast trip"):
        assert needle in said, said


@pytest.mark.parametrize("typed", ["address book", "list all my contacts"])
def test_contacts_alone_are_listed(client, shed, typed):
    said = _final(sd.ask(client, typed))
    assert f"(#/library/contacts/{shed['contact']})" in said and "Secret" not in said, said


@pytest.mark.parametrize("typed", ["what are my bookmarks", "show me the saved links"])
def test_bookmarks_alone_are_listed(client, shed, typed):
    said = _final(sd.ask(client, typed))
    assert f"(#/library/links/{shed['bookmark']})" in said, said


def test_a_kind_with_nothing_on_the_subject_says_so(client, shed):
    said = _final(sd.ask(client, "any bookmarks concerning volcanoes"))
    assert said.startswith("No, you have no bookmarks about volcanoes."), said


def test_an_earlier_chat_is_named_when_asked_about(client, shed):
    made = client.post("/conversations", json={"question": "When does the lighthouse open?", "answer": "At ten."})
    assert made.status_code == 201, made.text
    said = _final(sd.ask(client, "have we chatted about the lighthouse"))
    assert f"(#/chat/{made.json()['id']})" in said, said
