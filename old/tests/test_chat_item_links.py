"""Source text: the browser half is the wiring of the records list; the server half is asserted by running it.

Every stored item an answer names is a link to it and a Matching record (the owner,
2026-12-22: "reminders and other app items dont show in the ask tab and also there was no
card or hyperlink to go to the reminder or do anything")."""

from __future__ import annotations

import json
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest

import tests._seed_r9_1109 as sd
from tessellate.api import chat_named_links
from tessellate.core.database import Bookmark, Document, Goal, Reminder

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def items(client, session, monkeypatch):
    sd.fix_clock(monkeypatch)
    made = {
        "reminder": Reminder(text="Ring the plumber about the harbor tap", due_at=sd.NOW + timedelta(days=1)),
        "goal": Goal(title="Finish the harbor report", kind="goal"),
        "document": Document(title="Harbor survey", content="The harbor wall needs repointing."),
        "bookmark": Bookmark(url="https://example.com/tides", title="Harbor tide tables"),
    }
    session.add_all(made.values())
    session.commit()
    return {kind: row.id for kind, row in made.items()}


def _final(result: dict) -> str:
    """What the page shows: the last `answer_final`, else the deltas."""
    finals = [e["text"] for e in result["events"] if e.get("type") == "answer_final"]
    return finals[-1] if finals else result["text"]


def _listed(result: dict) -> set[tuple[str, int]]:
    metas = [e for e in result["events"] if e.get("type") == "meta"]
    return {(row.get("kind"), row["id"]) for row in (metas[-1].get("raw_results") or [])} if metas else set()


@pytest.mark.parametrize(
    ("question", "kind", "address"),
    [
        ("what's due this week", "reminder", "#/reminders/{}"),
        ("what are my reminders", "reminder", "#/reminders/{}"),
        ("show my goals", "goal", "#/notes/goals/{}"),
        ("what documents do I have about harbor", "document", "#/docs/{}"),
    ],
)
def test_an_item_the_answer_names_is_linked_and_listed(client, items, question, kind, address):
    result = sd.ask(client, question, notes_only=True)
    said = _final(result)
    assert f"]({address.format(items[kind])})" in said, said
    assert (kind, items[kind]) in _listed(result), (_listed(result), said)


@pytest.mark.parametrize(
    ("text", "linked"),
    [
        ("- Ring the plumber about the harbor tap (reminder, 1am)", "- [Ring the plumber about the harbor tap](#/reminders/{reminder}) (reminder, 1am)"),
        ("Your goal Finish the harbor report has no steps.", "Your goal [Finish the harbor report](#/notes/goals/{goal}) has no steps."),
        ("| Harbor survey | 7 words |", "| [Harbor survey](#/docs/{document}) | 7 words |"),
        # A short name inside a longer sentence is the sentence's words, not the item.
        ("We walked past the Harbor survey office today.", "We walked past the Harbor survey office today."),
        # Already a link, or code: left as it is.
        ("[Harbor survey](#/docs/{document}) and `Harbor tide tables`", "[Harbor survey](#/docs/{document}) and `Harbor tide tables`"),
    ],
)
def test_names_are_linked_where_they_stand_as_names(client, session, items, text, linked):
    assert chat_named_links.link_names(session, text.format(**items)) == linked.format(**items)


def test_a_note_with_the_same_name_keeps_the_words(client, session, items):
    from tessellate.entry import manager

    manager.create_entry(session, "# Harbor survey\n\nMy own notes on it.", category_name="Uncategorised")
    assert chat_named_links.link_names(session, "- Harbor survey") == "- Harbor survey"


def test_every_item_address_in_an_answer_is_a_record(client, session, items):
    text = "See [a](#/reminders/{reminder}), [b](#/library/links/{bookmark}) and [c](#/docs/{document}).".format(**items)
    rows = chat_named_links.item_rows(session, text)
    assert {(row.kind, row.id) for row in rows} == {(k, items[k]) for k in ("reminder", "bookmark", "document")}


def test_a_reminder_row_says_when_it_is_due_and_whether_it_is_done(client, session, items):
    """The card's one fact is the due time (the index keeps the day only), and
    Done and Tomorrow are offered while it is open."""
    (row,) = chat_named_links.item_rows(session, f"[it](#/reminders/{items['reminder']})")
    assert row.state == "open"
    assert row.created_at.strftime("%Y-%m-%d %H:%M") == (sd.NOW + timedelta(days=1)).strftime("%Y-%m-%d %H:%M")
    session.get(Reminder, items["reminder"]).done = True
    session.commit()
    (row,) = chat_named_links.item_rows(session, f"[it](#/reminders/{items['reminder']})")
    assert row.state == "done"


def test_a_board_row_opens_as_a_board(client, session, items):
    """A row without `board_kind` is opened by the record card as a note."""
    from tessellate.entry import manager

    board = manager.create_entry(session, "Harbor layout plan", category_name="Uncategorised")
    board.is_board = True
    session.commit()
    (row,) = chat_named_links.item_rows(session, f"[it](#/library/board/{board.id})")
    assert (row.kind, row.board_kind, row.is_board) == ("board", "board", True)


def test_an_item_linked_in_an_answer_that_missed_is_still_listed(client, session, items):
    """A miss empties the column; the board its words go on to link is put back, never left beside "No matching records"."""
    from tessellate.entry import manager

    board = manager.create_entry(session, "# Harbor pylon map", category_name="Uncategorised")
    board.is_board = True
    session.commit()
    result = sd.ask(client, "harbor pylon map", notes_only=True)
    said = _final(result)
    assert f"](#/library/board/{board.id})" in said, said
    assert board.id in {ident for _, ident in _listed(result)}, (_listed(result), said)


def test_a_reminders_source_card_in_chat_is_asks_record_card():
    """L-chat-2426: the card with the due time, Done and Tomorrow is built once
    (`clickableResult`), and Chat's Sources panel draws that one."""
    kit = (ROOT / "frontend" / "js" / "answer-kit.js").read_text(encoding="utf-8")
    start = kit.index("  function chatSourcesFrom(")
    body = kit[start : kit.index("\n  }\n", start) + 4]
    script = (
        "const Kit = { citeKey: (k, i) => `${k}:${i}`, isItemRow: (e) => !!e.kind, openRecordItem() {} };\n"
        "const TOUCHED_KINDS = {}; const chatToolSources = () => {}; const sourcesByFirstMention = (s) => s;"
        " const plainText = String;\n"
        + body
        + "\nconst rows = [{kind: 'reminder', id: 2, title: 'Ring the plumber', content: '', state: 'open', category: 'Reminder'},"
        " {kind: 'goal', id: 1, title: 'Finish the report', content: '', category: 'Goal'}];\n"
        "const out = chatSourcesFrom({ meta: { raw_results: rows } });\n"
        "process.stdout.write(JSON.stringify(out.map((s) => [s.kind, s.record ? s.record.state : null])));"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(done.stdout) == [["reminder", "open"], ["goal", None]]
    panel = kit[kit.index("  function chatSourcesPanel(") :]
    assert "clickableResult.amongSources(grid, sources, numbering, row);" in panel
    cite = (ROOT / "frontend" / "js" / "answer-cite.js").read_text(encoding="utf-8")
    card = cite[cite.index("  clickableResult.amongSources = ") :][:900]
    #: The same builder and the same dressing as the Matching records card: no second one.
    assert "clickableResult(record)" in card and "replyRecordCards(list, [record]" in card
    assert "reminderDueText" not in card and "snoozeReminderTo" not in card


def test_a_contact_among_the_sources_is_counted_as_one():
    """Chat's "Sources:" line counts by kind; a kind with no row there was counted as nothing."""
    kit = (ROOT / "frontend" / "js" / "answer-kit.js").read_text(encoding="utf-8")
    panel = kit[kit.index("  function chatSourcesPanel(") :]
    assert '["contact", "address-book", "contact", "contacts"]' in panel
    assert "const counts = groups.map(" in panel


def test_an_at_sign_before_a_linked_name_goes_into_the_link(monkeypatch):
    """"@Ada Lovelace" in an answer is one link, and a [[@link]] already is one."""
    from tessellate.api import chat_named_links as links

    monkeypatch.setattr(links, "_candidates", lambda session, text: [("Ada Lovelace", "#/library/contacts/1", True)])
    assert links.link_names(None, "Met @Ada Lovelace twice.") == "Met [@Ada Lovelace](#/library/contacts/1) twice."
    assert links.link_names(None, "Met Ada Lovelace twice.") == "Met [Ada Lovelace](#/library/contacts/1) twice."
    assert links.link_names(None, "Met [[@Ada Lovelace]] twice.") == "Met [[@Ada Lovelace]] twice."


def test_an_item_named_on_two_lines_opens_from_both(session, items):
    """The owner, 2026-12-25: a week told by day named a reminder under two days, and only the first was a link."""
    name, at = "Ring the plumber about the harbor tap", f"#/reminders/{items['reminder']}"
    said = chat_named_links.link_names(session, f"Friday: made the reminder {name}, and {name} again.\n\nThursday: finished {name}.")
    assert said == f"Friday: made the reminder [{name}]({at}), and {name} again.\n\nThursday: finished [{name}]({at})."
    assert chat_named_links.link_names(session, said) == said
