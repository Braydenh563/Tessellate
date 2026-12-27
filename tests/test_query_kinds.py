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
from tessellate.core.database import Base, Entry, EntryLink, EntryRevision, Reminder, Space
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
        *(getattr(activity.answer(q, book, nb.NOW), "text", "") for q in ("what did I finish this week", "what did I do this week", "what did I do yesterday")),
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


def test_no_act_names_back_a_reminder_on_a_private_thing(book, unlocked_vault):
    """The acts that look a reminder up by its words: rename, set a repeat twice, tick off."""
    from tessellate.ai import commands_targets, rename_acts, task_acts

    _private(book)
    book.query(Reminder).filter(Reminder.text.like(f"{SECRET}%")).update({"recurring": "weekly"}, synchronize_session=False)
    book.flush()
    words = {"confirm": str, "card": lambda label, steps: (label, steps)}
    renamed = rename_acts._reminder(book, {"old": f"{SECRET} due", "new": "Something else"}, words)  # noqa: SLF001
    assert "card" not in renamed and renamed["line"].startswith("I found no reminder")
    assert commands_targets.like_recurring(book, SECRET, "weekly") == ""
    assert SECRET not in repr([task_acts._reminders(book, done) for done in (False, True)])  # noqa: SLF001


def _said(book, question, earlier=()):
    got = query_answer.answer(question, book, nb.NOW, earlier)
    return got.plain if isinstance(got, query_say.Said) else None


def test_a_picture_shown_in_a_note_is_a_picture_of_that_note(book):
    before = query_answer.answer("how many notes have pictures", book, nb.NOW).value
    book.add(Entry(content="# Heron\n\n![A heron](/media/" + "a" * 32 + ".png)", created_at=nb.NOW))
    book.commit()
    assert query_answer.answer("how many notes have pictures", book, nb.NOW).value == before + 1
    assert "Heron" in _said(book, "notes with images")


@pytest.mark.parametrize("question", [
    "what have I written about Lisbon", "what do I know about Lisbon", "what do I have about the dentist", "what have I saved about running", "where is the sourdough starter", "when is the dentist note's party",
])
def test_what_a_note_says_is_not_answered_with_a_fact_of_the_note(book, question):
    """ "What have I saved about running" was told the day the note Running was written, "where is the wifi password" its category."""
    got = query_answer.answer(question, book, nb.NOW)
    assert not isinstance(got, query_say.Said) or got.plan.agg != "tell", got


@pytest.mark.parametrize("word", ["revision", "versions", "flashcards", "flash cards", "entities"])
def test_a_word_after_about_is_a_subject_and_no_kind(book, word):
    note = Entry(content="# Heron\n\nRevision for the exam: flashcards, entities, two versions.", created_at=nb.NOW)
    book.add(note)
    book.flush()
    book.add(EntryRevision(entry_id=note.id, content="# Heron", created_at=nb.NOW))
    book.commit()
    for asked_as in (f"what did I write about {word}", f"anything about {word}"):
        said = _said(book, asked_as)
        assert not said or not re.search(r"\b(?:one revision|no flashcards|(?:no|one|two|\d+) entit(?:y|ies))", said), said
    assert "revision" in _said(book, "how many revisions do I have")
    where = query_answer.answer("where is Heron", book, nb.NOW)
    assert not isinstance(where, query_say.Said) or where.plan.kind != "revision", where


def test_a_fact_of_the_note_is_still_told(book):
    assert "15 March" in _said(book, "when did I write the sourdough starter note")
    assert "Kitchen" in _said(book, "which category is the sourdough starter note in")


def test_a_question_of_the_whole_notebook_names_its_oldest_note(book):
    oldest = min((r for r in query_kinds.book(book, nb.NOW).rows("note")), key=lambda r: r["created_at"])["_title"]
    for question in ("what was the first note I ever wrote?", "my oldest note"):
        assert oldest in _said(book, question)


@pytest.mark.parametrize("question, never", [("notes not in Garden", "note in Garden"), ("notes not about bread", "note about bread")])
def test_not_is_never_read_as_note(client, book, question, never):
    said = asked.in_chat(client, asked.Asked("filter", ((question, asked.Lacks("zzqq")),))).turns[0][1]
    garden = {r["_title"] for r in query_kinds.book(book, nb.NOW).rows("note") if (r["category"] == "Garden" if "Garden" in question else "bread" in r["content"].lower())}
    assert garden and not any(f"**{title}**" in said for title in garden), said


def test_a_group_of_nothing_says_there_is_nothing(book):
    assert _said(book, "how many cards on each board", ()) is not None
    assert _said(book, "and in Garden", ("how many cards on each board",)).startswith("You have no boards in Garden")


def test_an_order_with_nothing_else_is_the_number_asked_for(client, book):
    for run in (asked.in_chat, asked.in_the_ask_box, asked.in_statistics):
        said = run(client, asked.Asked("extreme", (("my last 3 notes", asked.Lacks("zzqq")),))).turns[0][1]
        newest = sorted(query_kinds.book(book, nb.NOW).rows("note"), key=lambda r: r["created_at"])[-3:]
        assert all(r["_title"] in said for r in newest), said


def test_the_statistics_box_offers_the_nearest_figure_and_never_a_bare_refusal(client, book):
    said = asked.in_statistics(client, asked.Asked("summary", (("summarise my garden notes", asked.Lacks("zzqq")),))).turns[0][1]
    held = sum(r["category"] == "Garden" for r in query_kinds.book(book, nb.NOW).rows("note"))
    assert f"{held} notes in Garden" in said, said


@pytest.mark.parametrize("question", ["put it in today's note", "add this to the daily note", "tag my untagged notes", "link related notes"])
def test_a_starter_that_changes_the_notebook_is_never_answered_as_a_list(book, question):
    from tessellate.api import chat_extra

    assert chat_extra.table_events(book, question, None, nb.NOW) is None


@pytest.mark.parametrize("question", ["who has a birthday soon", "any birthdays coming up", "upcoming birthdays", "list birthdays", "is it anyones birthday soon"])
def test_birthdays_name_the_contacts_that_have_one_the_next_first(book, question):
    said = query_answer.answer(question, book, nb.NOW)
    held = [c for c in nb.CONTACTS if c.birthday]
    ahead = sorted(held, key=lambda c: (c.birthday[-5:] < nb.NOW.strftime("%m-%d"), c.birthday[-5:]))
    assert [r["_title"] for r in said.found.rows] == [c.name for c in ahead], said


def test_every_count_that_can_be_said_is_a_number_to_the_reader():
    from tessellate.ai import query_read, recognise_windows

    said = recognise_windows.spoken_counts()
    assert said["a hundred"] == 100 and said["one hundred and five"] == 105
    assert not [n for n in said if not re.fullmatch(query_read._NUM, n)]
    #: Its length is what the first question with a number in it waits for: 500 counts one by one took 1.6 s to compile.
    assert len(query_read._NUM) < 1000


def test_what_notes_hold_can_be_said_before_the_noun(book):
    """"todo notes" was read as every note: the word was taken for a slip of the keys and dropped."""
    notes = query_kinds.book(book, nb.NOW).rows("note")
    for question, key in (("todo notes", "left"), ("show me my to do notes", "left"), ("checklist notes", "boxes"), ("photo notes", "images"), ("tagged notes", "tags")):
        said = query_answer.answer(question, book, nb.NOW)
        assert {r["_title"] for r in said.found.rows} == {r["_title"] for r in notes if r[key]}, question
    most = query_answer.answer("most linked note", book, nb.NOW).found.rows[0]
    assert len(most["links"]) == max(len(r["links"]) for r in notes)


def test_a_checklist_is_a_note_that_has_one(book):
    held = sum(bool(r["boxes"]) for r in query_kinds.book(book, nb.NOW).rows("note"))
    for question in ("how many checklists", "number of checklists", "how many notes are checklists"):
        assert query_answer.answer(question, book, nb.NOW).text == f"You have {held} checklists.", question


def test_open_tasks_say_what_is_open_outside_the_notes_too(book):
    kept = query_kinds.book(book, nb.NOW)
    whole = sum(len(r["left"]) for kind in ("note", "document") for r in kept.rows(kind)) + sum(len(r["left"]) for r in kept.rows("goal") if not r["done"])
    assert f"{whole} in all" in query_answer.answer("how many open tasks do I have", book, nb.NOW).text


def test_every_tag_is_the_tags_and_not_a_split_by_tag(book):
    said = query_answer.answer("show me every tag i have", book, nb.NOW)
    assert said.plan.kind == "tag" and not said.plan.group


def test_what_a_note_is_linked_to_comes_with_the_reasons_kept(book):
    from tessellate.core.database import EntryLink

    kept = query_kinds.book(book, nb.NOW)
    names = {r["id"]: r["_title"] for r in kept.rows("note")}
    link = next(x for x in book.query(EntryLink) if x.reason and x.source_entry_id in names and x.target_entry_id in names)
    said = query_answer.answer(f"what is {names[link.source_entry_id]} linked to", book, nb.NOW).text
    assert names[link.target_entry_id] in said and link.reason.rstrip(".") in said, said


@pytest.mark.parametrize(("asked_for", "first", "last"), [
    ("notes before 2026", None, "2025-12-31"), ("notes prior to 2026", None, "2025-12-31"), ("notes older than 2026", None, "2025-12-31"), ("notes after 2025", "2026-01-01", None),
    ("notes until 2025", None, "2025-12-31"), ("notes older than june", None, "2026-05-31"), ("notes newer than september", "2026-10-01", None), ("notes after christmas", "2025-12-26", None),
    ("notes after 2026", "2027-01-01", None),
])
def test_a_side_of_a_day_is_that_side_and_not_the_day(book, asked_for, first, last):
    def day(row):
        return row["created_at"].date().isoformat()

    want = {r["id"] for r in query_kinds.book(book, nb.NOW).rows("note") if (first is None or day(r) >= first) and (last is None or day(r) <= last)}
    assert {r["id"] for r in query_answer.answer(asked_for, book, nb.NOW).found.rows} == want


def test_an_age_is_said_as_an_age(book):
    assert "more than 2 weeks ago" in query_answer.answer("notes older than 2 weeks", book, nb.NOW).plain
    assert "2000 words" in query_answer.answer("notes over 2000 words", book, nb.NOW).plain


def test_due_by_a_day_holds_every_day_up_to_it(book):
    due = {r["id"] for r in query_answer.answer("reminders due by friday", book, nb.NOW).found.rows}
    assert {r["id"] for r in query_kinds.book(book, nb.NOW).rows("reminder") if not r["done"] and r["due_at"].date().isoformat() <= "2026-10-16"} == due and due


def test_a_category_only_a_private_note_uses_is_neither_counted_nor_named(book, unlocked_vault):
    from tessellate.core.database import Category

    before = [query_answer.answer(q, book, nb.NOW).text for q in ("how many categories", "list my categories")]
    hidden, empty = Category(name=f"{SECRET}cat"), Category(name="Spare")
    book.add(hidden)
    book.flush()
    book.add(Entry(content=f"{SECRET} words", is_private=True, category_id=hidden.id, created_at=nb.NOW))
    book.commit()
    assert [query_answer.answer(q, book, nb.NOW).text for q in ("how many categories", "list my categories")] == before
    book.add(empty)
    book.commit()
    assert "Spare" in query_answer.answer("list my categories", book, nb.NOW).text


def test_a_lock_drops_the_rows_kept(book, unlocked_vault):
    from tessellate.core import vault

    query_kinds.book(book, nb.NOW)
    assert query_kinds._BOOKS  # noqa: SLF001
    vault.close()
    assert not query_kinds._BOOKS  # noqa: SLF001
