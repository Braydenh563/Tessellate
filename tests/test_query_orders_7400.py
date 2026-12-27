"""Put in order by any field a kind has, in any words, and the columns a table is asked for (L-chat-7400): an independent
review found these answered before the older records readers went and refused after. Fixed clock, rows made by the routes."""

from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from tessellate.ai import query_answer
from tessellate.core.database_models_more import WhiteboardObject
from tests._clock import pin_clock
from tests.test_parity_1110 import stream


def _on(session, table: str, row: int, **days: str) -> None:
    session.execute(text(f"update {table} set {', '.join(f'{k} = :{k}' for k in days)} where id = :row"),
                    {"row": row, **{k: f"{day} 09:00:00.000000" for k, day in days.items()}})
    session.commit()


@pytest.fixture()
def ask(client, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 13, 10, 0))
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "testpassword123"}).json()["token"]

    def made(path: str, **body) -> int:
        got = client.post(path, json=body)
        assert got.status_code < 300, got.text
        return got.json()["id"]

    for name, words, day, edited in (("Alpha", 30, "2026-12-01", "2026-12-11"), ("Bravo", 5, "2026-12-03", "2026-12-04"), ("Charlie", 12, "2026-12-05", "2026-12-06")):
        _on(session, "documents", made("/documents", title=name, content="word " * words), created_at=day, updated_at=edited)
    for name, target, steps, day in (("Run", "2027-03-01", "abc", "2026-11-03"), ("Read", "2027-01-15", "d", "2026-11-02"), ("Paint", "2027-02-10", "ef", "2026-11-01")):
        _on(session, "goals", made("/goals", title=name, target_date=target, items=[{"text": s} for s in steps]), created_at=day)
    session.execute(text("update goal_items set done_at = '2026-12-01 09:00:00.000000' where text in ('a', 'e')"))
    session.commit()
    for name, words, day, edited in (("Long", 40, "2026-12-01", "2026-12-12"), ("Short", 3, "2026-12-02", "2026-12-03"), ("Middle", 15, "2026-12-05", "2026-12-06")):
        _on(session, "entries", made("/entries", content=f"# {name}\n\n" + "word " * words), created_at=day, updated_at=edited)
    for name, things, day in (("Road", 3, "2026-12-01"), ("Empty", 0, "2026-12-02"), ("Trip", 1, "2026-12-03")):
        board, at = made("/whiteboard/boards", name=name, type="board"), dt.datetime.fromisoformat(f"{day}T09:00:00")
        session.add_all(WhiteboardObject(board_id=board, kind="shape", data="{}", x=40.0 * i, y=0.0, width=30.0, height=30.0, created_at=at, updated_at=at) for i in range(things))
        _on(session, "entries", board, created_at=day, updated_at=day)
    note = made("/entries", content="# Zanzibar\n\nThe zanzibar plan.")
    for name, day, on in (("Later", "2027-01-20", {}), ("Sooner", "2026-12-20", {}), ("Mid", "2027-01-02", {}), ("Zanzibar call", "2026-12-25", {"entry_id": note})):
        made("/reminders", text=name, due_at=f"{day}T09:00:00Z", **on)
    assert client.post(f"/entries/{note}/privacy", json={"private": True}).status_code == 200
    return lambda question: stream(client, question, use_tools=True)["text"]


def _names(said: str) -> list[str]:
    """What each line of the list, or row of the table, is of."""
    return re.findall(r"^(?:- |\| )\[\*\*(.+?)\*\*\]", said, re.M)


GOALS, REMINDERS = ["Read", "Paint", "Run"], ["Sooner", "A reminder on a private note", "Mid", "Later"]
LONGEST, EDITED = ["Alpha", "Charlie", "Bravo"], ["Alpha", "Charlie", "Bravo"]


@pytest.mark.parametrize(("question", "names"), [
    ("sort my goals by target date", GOALS), ("list my goals by deadline", GOALS), ("goals sorted by target date", GOALS), ("goals ordered by date set", ["Run", "Read", "Paint"]),
    ("sort my documents by edited date", EDITED), ("documents sorted by last edited", EDITED), ("list my documents by date edited, oldest first", EDITED[::-1]),
    ("list my documents by words", LONGEST), ("list my documents by size", LONGEST), ("documents by size, smallest first", LONGEST[::-1]),
    ("list my reminders by due date", REMINDERS), ("order my reminders by due date", REMINDERS), ("reminders by due date, latest first", REMINDERS[::-1]), ("make a table of my reminders", REMINDERS),
    ("list my boards by items", ["Road", "Trip", "Empty"]), ("sort my boards by date edited", ["Trip", "Empty", "Road"]),
    ("list my notes by length", ["Long", "Middle", "Short"]), ("list my notes by date edited", ["Long", "Middle", "Short"]), ("sort my notes by words, fewest first", ["Short", "Middle", "Long"]),
])
def test_a_list_is_in_the_order_asked(ask, question, names):
    said = ask(question)
    assert _names(said) == names, said


def test_soonest_first_is_said_of_days_and_not_fewest(ask):
    assert "soonest first" in ask("sort my goals by target date")


@pytest.mark.parametrize(("question", "name", "not_"), [
    ("which document did I edit last", "Alpha", "Charlie"), ("which board did I change last", "Trip", "Road"), ("which document did I edit first", "Bravo", "Charlie"),
])
def test_the_one_edited_last_is_not_the_newest_made(ask, question, name, not_):
    said = ask(question)
    assert name in said and not_ not in said, said


@pytest.mark.parametrize(("question", "head", "row"), [
    ("goals as a table with goal, target, items, left", "| Goal | Deadline | Steps | Steps left |", "| 1 March 2027 | 3 | 2 |"),
    ("goals as a table with target and left", "| Goal | Deadline | Steps left |", "| 1 March 2027 | 2 |"),
    ("table of my goals with progress", "| Goal | Progress |", "| 1 of 3, 33% |"),
    ("boards as a table with title, made and edited", "| Board | Made | Changed |", "| 1 December | 1 December |"),
])
def test_a_table_has_the_columns_asked_for(ask, question, head, row):
    said = ask(question)
    assert head in said and row in said, said


def test_a_finished_goal_has_its_progress_in_the_table(ask, session):
    session.execute(text("update goals set done_at = '2026-12-02 09:00:00.000000' where title = 'Read'"))
    session.commit()
    assert set(_names(ask("table of my goals with progress"))) == {"Run", "Read", "Paint"}


@pytest.mark.parametrize("question", ["make a table of my reminders", "list my reminders by due date", "anything about zanzibar", "list everything I made in December", "what do I know about zanzibar", "list my notes"])
def test_a_private_note_and_its_reminder_are_never_told(ask, question):
    assert "zanzibar" not in ask(question).lower().replace("about zanzibar", "").replace("“zanzibar”", "")


# --- found by asking 2,993 questions of the code before and after -------------------


@pytest.mark.parametrize(("question", "has", "never"), [
    ("What is a board?", "A board is a pannable canvas", "You have"),
    ("What is on the map?", "No board or map is open", "You have"),
    ("1917: order my documents by words from highest to lowest", "longest first", "1917"),
    ("boards from June", "made in June", "from June"),
    ("boards with more than 1 item", "one board with more than 1 item", "over"),
])
def test_an_answer_the_older_readers_gave_is_still_given(ask, question, has, never):
    said = ask(question)
    assert has in said and never not in said, said


def test_a_reminder_on_a_private_note_is_not_said_to_have_none(ask):
    assert "private note" not in ask("reminders with no note").lower()


def test_what_is_finished_is_oldest_first_and_not_soonest(ask, session):
    session.execute(text("update reminders set done = 1, done_at = '2026-12-10 09:00:00.000000'"))
    session.commit()
    assert "oldest first" in ask("which reminders did I finish, oldest first")


def test_a_run_is_on_the_day_it_was_where_the_person_is(client, session, monkeypatch):
    """Eight in the morning in Sydney is still the day before in UTC, the day a note is stored on."""
    zone = ZoneInfo("Australia/Sydney")
    pin_clock(monkeypatch, dt.datetime(2026, 12, 13, 10, 0, tzinfo=zone))
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "testpassword123"}).json()["token"]
    for content, day in (("# Morning run\n\nRan 5 km in 27:30.", "2026-12-09"), ("# Long run\n\nRan 12 km in 70 minutes. Felt strong.", "2026-12-11")):
        _on(session, "entries", client.post("/entries", json={"content": content}).json()["id"], created_at=day)
    session.execute(text("update entries set created_at = replace(created_at, '09:00:00', '22:00:00')"))
    session.commit()
    said = stream(client, "list my runs with their notes", use_tools=True)["text"]
    assert "10 December, 5 km, 27:30" in said and "12 December, 12 km" in said and "Felt strong" in said and "no note" not in said, said


@pytest.mark.parametrize(("question", "has"), [("what is a document", "3 documents"), ("What is a board?", "3 boards"), ("what is a space", "Default space")])
def test_statistics_which_has_no_word_for_it_says_which_there_are(ask, client, question, has):
    """Chat explains the word; the counts said "Your pictures, files and recordings take 33 MB" to the last of these."""
    said = client.post("/statistics/ask", json={"question": question}).json()["text"]
    assert has in said, said


def test_a_question_makes_no_pattern_the_one_before_it_made(ask, session, monkeypatch):
    """Eighteen kinds read for each question filled the 512 patterns `re` keeps, and 40 ms went on making them again."""
    query_answer.answer("and why so", session, dt.datetime(2026, 12, 13, 10, 0))
    made, real = [], re.compile
    monkeypatch.setattr(re, "compile", lambda pattern, flags=0: made.append(pattern) or real(pattern, flags))
    query_answer.answer("so why is that", session, dt.datetime(2026, 12, 13, 10, 0))
    assert len(made) < 10, made[:20]
