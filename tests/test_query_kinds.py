"""The one query layer (`ai/query_kinds` to `ai/query_answer`): every table is accounted for, every read is a read, and
nothing private is in any row, name or answer."""

from __future__ import annotations

import ast
import re
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import event

from tessellate.ai import query_answer, query_kinds, query_read, query_say
from tessellate.core.database import Base, Entry, EntryLink, Reminder, Space
from tessellate.core.database_models_more import Document
from tests import _composer_asked as asked
from tests import _composer_book as nb
from tests._clock import pin_clock

QUERY = sorted(Path(query_kinds.__file__).parent.glob("query_*.py"))
SECRET = "zebrafinch"


@pytest.fixture()
def book(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)
    return session


def test_every_table_is_a_kind_a_part_or_left_out_by_name():
    tables = {t.name for t in Base.metadata.sorted_tables if not t.name.startswith(("alembic", "sqlite"))}
    kinds = {kind.model.__tablename__ for kind in query_kinds.KINDS.values() if kind.model is not None}
    named = kinds | query_kinds.PARTS | query_kinds.LEFT_OUT
    assert tables - named == set(), "a new table is a kind (`_KINDS`), a part (`PARTS`) or left out by name (`LEFT_OUT`)"
    assert (query_kinds.PARTS | query_kinds.LEFT_OUT) - tables == set()


def test_no_question_is_run_as_code_or_joined_into_a_statement():
    for path in QUERY:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        called = {n.func.id if isinstance(n.func, ast.Name) else getattr(n.func, "attr", "") for n in ast.walk(tree) if isinstance(n, ast.Call)}
        assert not called & {"eval", "exec", "text", "literal_column", "exec_driver_sql", "commit", "flush", "add_all"}, path.name


def test_answering_writes_nothing(book):
    said = []
    listen = lambda conn, cursor, statement, *rest: said.append(statement.split(None, 1)[0].upper())  # noqa: E731
    event.listen(book.get_bind(), "before_cursor_execute", listen)
    try:
        for a in asked.ASKED[:150]:
            query_answer.answer(a.turns[0][0], book, nb.NOW)
    finally:
        event.remove(book.get_bind(), "before_cursor_execute", listen)
    assert said and set(said) <= {"SELECT", "PRAGMA", "WITH"}
    assert not book.new and not book.dirty and not book.deleted


def _private(session) -> None:
    note = Entry(content=f"# {SECRET} plan\n{SECRET} words", tags=f'["{SECRET}tag"]', is_private=True, created_at=nb.NOW)
    board = Entry(content=f"{SECRET} board", is_board=True, is_private=True, created_at=nb.NOW)
    page = Document(title=f"{SECRET} page", content=f"{SECRET} text", is_private=True, created_at=nb.NOW)
    session.add_all([note, board, page, Space(id="hid", name=f"{SECRET} space", is_private=True)])
    session.flush()
    first = session.query(Entry).filter(Entry.is_private.is_(False)).first()
    session.add_all([
        Reminder(text=f"{SECRET} due", due_at=nb.NOW, entry_id=note.id), Reminder(text=f"{SECRET} read", due_at=nb.NOW, document_id=page.id),
        Reminder(text=f"{SECRET} late", due_at=nb.NOW - timedelta(days=2), entry_id=note.id), Reminder(text=f"{SECRET} next", due_at=nb.NOW + timedelta(days=1), document_id=page.id),
        *(Reminder(text=f"{SECRET} done", due_at=nb.NOW, done=True, done_at=nb.NOW - timedelta(hours=1), created_at=nb.NOW, **on) for on in ({"entry_id": note.id}, {"document_id": page.id})),
        Reminder(text=f"{SECRET} meeting", kind="event", location=f"{SECRET} hall", due_at=nb.NOW, entry_id=note.id),
        EntryLink(source_entry_id=first.id, target_entry_id=note.id, reason=f"{SECRET} why"),
    ])
    session.commit()


def test_nothing_private_is_in_any_kinds_rows(book, unlocked_vault):
    _private(book)
    read = query_kinds.book(book, nb.NOW)
    for key in query_kinds.KINDS:
        assert SECRET not in repr(read.rows(key)).lower(), key


@pytest.mark.parametrize("question", [
    f"notes about {SECRET}", f"how many notes mention {SECRET}", "my reminders", "how many reminders do I have today", "my newest note", "my boards",
    f"notes tagged {SECRET}tag", "which spaces do I have", "links with a reason", f"when did I write the {SECRET} plan note", "list my documents", "my tags",
    "recap this week", "recap today", "what have I been up to lately", "what did I finish this week", "brief me", "what is overdue", "what is coming up", "/due", "/due week", "what is due today",
])
def test_no_answer_tells_of_a_private_thing(client, book, unlocked_vault, question):
    _private(book)
    a = asked.Asked("count", ((question, asked.Lacks("zzqq")),))
    for run in (asked.in_chat, asked.in_statistics):
        _, said, _ = run(client, a).turns[0]
        #: What was typed may be said back; nothing it did not say may.
        assert SECRET not in re.sub(rf"{SECRET}(?:tag| plan)?", "", said.lower()) if SECRET in question else SECRET not in said.lower()
        if SECRET in question:
            assert not re.search(rf"{SECRET} (?:words|text|due|read|board|page|why)|\b(?:\d+|one) notes? (?:mentions?|about|tagged) (?:.{{0,3}}){SECRET}", said.lower()), said


def test_no_lister_of_reminders_says_the_words_of_one_on_a_private_thing(book, unlocked_vault):
    from tessellate.ai import activity, briefing, day_digest, persona_jobs, review_digest, slash_more
    from tessellate.ai.tools import looking_back, tool_events, tool_write

    _private(book)
    told = [
        review_digest.week(book, nb.NOW), review_digest.day(book, nb.NOW), review_digest.reminder_note(book, nb.NOW), day_digest.compose(book, nb.NOW), day_digest._empty(book, nb.NOW),
        briefing._lines(book, nb.NOW.replace(tzinfo=None), nb.NOW.replace(tzinfo=None) - timedelta(days=1)), slash_more._due(book, "week", nb.NOW), persona_jobs.next_step(book, f"{SECRET} next", [], nb.NOW),
        tool_events._list_events(book, {"include_past": True}), tool_write._list_reminders(book, {"include_done": True}), looking_back._month_figures(book, {"month": "this month"}),
        activity.answer(book, "what did I finish this week", nb.NOW) if hasattr(activity, "answer") else "",
    ]
    for one in told:
        assert SECRET not in repr(one).lower(), one


def test_a_plan_said_back_reads_as_the_same_plan(book):
    """`question(plan)` is what the ask box sends back with the next follow-on: it must be read as what was answered."""
    lost = []
    for a in asked.ASKED:
        if a.held or len(a.turns) > 1:
            continue
        first = query_answer.answer(a.turns[0][0], book, nb.NOW)
        if not isinstance(first, query_say.Said):
            continue
        asked_back = query_say.question(first.plan, query_kinds.book(book, nb.NOW))
        again = query_answer.answer(asked_back, book, nb.NOW)
        #: "Any" is told yes or no first, and "list" is not.
        told = [one.plain.removeprefix("Yes, ").lower() for one in (first, again) if isinstance(one, query_say.Said)]
        if len(told) < 2 or told[0] != told[1]:
            lost.append((a.turns[0][0], asked_back))
    assert lost == [], "\n".join(map(str, lost))


@pytest.mark.parametrize("question", [
    "how many notes by weekday", "which weekday has the most notes in Work", "which category has the most notes tagged harbor", "which month has the fewest notes in Garden",
    "total words in notes by category", "notes with nothing in them but a title", "average number of tags of notes in Work", "notes tagged harbor by month", "how many reminders by priority",
    "notes without the word harbor", "notes not about bread", "longest note about running", "notes from last week with a picture", "how many files by type", "the 3 oldest documents",
])
def test_a_question_and_its_full_words_have_one_answer(book, question):
    first = query_answer.answer(question, book, nb.NOW)
    assert isinstance(first, query_say.Said), first
    again = query_answer.answer(query_say.question(first.plan, query_kinds.book(book, nb.NOW)), book, nb.NOW)
    assert isinstance(again, query_say.Said) and again.plain == first.plain, (query_say.question(first.plan, query_kinds.book(book, nb.NOW)), first.plain)


def test_a_left_over_word_is_never_guessed_past(book):
    read = query_answer.answer("how many notes with a purple flavour", book, nb.NOW)
    assert isinstance(read, query_read.Unread) and "purple" in read.words


@pytest.mark.parametrize("day", ["8 October", "11 October"])
def test_chat_dates_a_note_on_the_persons_own_day(client, book, day):
    """Read raw, a note written at 9 in the morning in Hobart was the day before's: Chat said Wednesday, Statistics Thursday."""
    a = asked.Asked("count", (("what did I write last week", asked.Lacks("zzqq")),))
    said = [run(client, a).turns[0][1] for run in (asked.in_chat, asked.in_statistics)]
    assert all(day[:-4] in one for one in said), said


@pytest.mark.parametrize("question", ["what share of my notes are tagged harbor", "how many notes this week compared to last week", "what percentage of my notes have pictures"])
def test_chat_and_the_ask_box_say_one_share(client, book, question):
    a = asked.Asked("count", ((question, asked.Lacks("zzqq")),))
    chat, box = (run(client, a).turns[0][1] for run in (asked.in_chat, asked.in_statistics))
    assert chat == box
