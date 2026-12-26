"""L-chat-629: runs answered like rows of a table. The probe's questions on
the row, each with eight or more other wordings (columns, orders, months,
"as a table", "just the number"), answer exactly what was asked and nothing
else, from the runs `ai/run_records.py` reads. "Fastest" compares pace, or
time at one distance, and never reaches a note that is no run. The 1212
notebook plus `tests/_seed_runs_1213.py`; fixed clock."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

ALL_DDT = (
    "7 runs, oldest first:\n- 6 September, 10km, 58:02\n- 13 September, 8k, 44:30\n- 18 October, 21.1km, 1:58:40\n"
    "- 28 October, 5km, 29:10\n- 15 November, 5km, 27:40\n- 29 November, 5k, 26:55\n- 6 December, 3.1 miles, 31:00"
)
TABLE = (
    "7 runs, oldest first:\n\n| Date | Distance | Time |\n| --- | --- | --- |\n| 6 September | 10km | 58:02 |\n"
    "| 13 September | 8k | 44:30 |\n| 18 October | 21.1km | 1:58:40 |\n| 28 October | 5km | 29:10 |\n"
    "| 15 November | 5km | 27:40 |\n| 29 November | 5k | 26:55 |\n| 6 December | 3.1 miles | 31:00 |"
)
FASTEST = "29 November: 5k in 26:55 (5:23 a km), the fastest pace."
RUN_5K = "29 November: 5k in 26:55, your fastest 5k."
#: A time written again and again is a number the person keeps (`ai/kept_numbers_ask.py`), which answers before the
#: runs do, with its note linked and its chart: the same time on the same day, in that reader's words.
FASTEST_5K = "Your fastest **5k** is 26:55, on [Sunday 29 November](#/notes/{note}), out of 3 readings since 28 October."


@pytest.fixture
def ask(client, session, monkeypatch):
    from tests._seed_runs_1213 import NOW, seed

    pin_clock(monkeypatch, NOW)
    seed(session)
    return lambda q: _chat(client, q)["text"].strip()


@pytest.mark.parametrize("question", [
    "list all my runs with date, distance and time",
    "List every run I did with the date, distance and time",
    "show my runs: date, distance, time",
    "all runs with their date, distance and time please",
    "give me a list of my runs with dates, distances and times",
    "what runs have I done? date distance and time",
    "my runs with date, distance and time, oldest first",
    "list my runs in order with date, distance and time",
    "every run I logged with the date, the distance and the time",
])
def test_every_run_with_the_named_columns(ask, question):
    assert ask(question) == ALL_DDT


@pytest.mark.parametrize("question", [
    "runs oldest first as a table",
    "my runs as a table, oldest first",
    "show all my runs in a table",
    "table of my runs",
    "put my runs in a table with date, distance and time",
    "can you make a table of every run I did",
    "runs as a table sorted oldest first",
    "list my runs as a table in date order",
])
def test_every_run_as_a_table(ask, question):
    assert ask(question) == TABLE


@pytest.mark.parametrize("question", [
    "fastest run", "what was my fastest run?", "which run was the fastest", "my quickest run",
    "which was my fastest run ever", "best pace I've run", "when did I run my fastest pace",
    "what's my fastest run so far",
])
def test_the_fastest_run_is_by_pace(ask, question):
    said = ask(question)
    assert said == FASTEST, said
    assert "Serverless" not in said and "None" not in said


@pytest.mark.parametrize("question", [
    "fastest 5k", "my fastest 5km run", "what is my best 5k time", "quickest 5k I ran",
    "which 5k run was fastest", "fastest 5 km", "fastest 5kms", "my best 5 kilometre time", "my 5k PB", "what's my best time for 5k",
])
def test_the_fastest_at_one_distance_is_by_time(ask, session, question):
    from tessellate.core.database import Entry

    note = session.query(Entry).filter(Entry.content.like("%5k in 26:55%")).one()
    assert ask(question) == FASTEST_5K.format(note=note.id)


@pytest.mark.parametrize(("question", "said"), [
    ("number of runs in November", "2 runs in November."),
    ("count my runs in November", "2 runs in November."),
    ("count the runs in October", "2 runs in October."),
    ("number of runs this month", "1 run in December."),
    ("number of runs from October to November", "4 runs from October to November."),
    ("count all runs", "7 runs."),
    ("count my runs last month", "2 runs in November."),
    ("number of runs I logged in November, just the number", "2 runs in November."),
    ("number of runs in total", "7 runs."),
])
def test_runs_are_counted(ask, question, said):
    assert ask(question) == said


@pytest.mark.parametrize(("question", "said"), [
    ("list my runs in November", "2 runs in November, oldest first:\n- 15 November, 5km, 27:40\n- 29 November, 5k, 26:55"),
    ("my runs newest first with date and pace", "7 runs, newest first:\n- 6 December, 6:13 a km\n- 29 November, 5:23 a km\n"
     "- 15 November, 5:32 a km\n- 28 October, 5:50 a km\n- 18 October, 5:37 a km\n- 13 September, 5:34 a km\n- 6 September, 5:48 a km"),
    ("longest run", "18 October: 21.1km in 1:58:40, your longest run."),
    ("my slowest run", "6 December: 3.1 miles in 31 minutes (6:13 a km), the slowest pace."),
    ("my last run", "6 December: 3.1 miles in 31 minutes, your last run."),
    ("first run I logged", "6 September: 10km in 58:02, your first run."),
    ("runs by month", "Runs by month:\n- September: 2\n- October: 2\n- November: 2\n- December: 1"),
    ("where did I run", "4 runs with a place, oldest first:\n- 6 September, Victoria Park\n- 15 November, the river\n"
     "- 29 November, Hyde Park\n- 6 December, the lake"),
])
def test_other_shapes(ask, question, said):
    assert ask(question) == said


@pytest.mark.parametrize(("question", "facts"), [
    ("list all my runs with date, distance and time", ALL_DDT), ("fastest 5k", RUN_5K), ("number of runs in November", "2 runs in November."),
])
def test_a_model_up_is_handed_the_same_rows(ai_client, fake_ollama, session, monkeypatch, question, facts):
    """Decision 75: with a model up the same reader runs first and its answer is the model's facts
    (`chat_service_offline._fact_events`), so the model words what the rows say."""
    from tests._seed_runs_1213 import NOW, seed
    from tests.test_parity_1110 import prompt_of, stream

    pin_clock(monkeypatch, NOW)
    seed(session)
    stream(ai_client, question, use_tools=True)
    assert facts in prompt_of(fake_ollama)


@pytest.mark.parametrize(("question", "lead", "first"), [
    ("my runs sorted by distance", "Seven runs, by km:", "- 18 October (1:58:40) [**21.1km**]"),
    ("the 3 longest runs", "The three runs with the most km:", "- 18 October (1:58:40) [**21.1km**]"),
    #: The engine's sum sentence moved to "N things, with X in total" (L-chat-631, 8912eaf6); the sum is still the engine's.
    ("total distance of my runs in November", "Two runs in November, with 10 km in total.", None),
])
def test_the_shared_reader_takes_the_clauses_only_it_reads(ask, question, lead, first):
    """Runs are a source of the shared query reader (`ai/run_source.py`): a sort, a limit or a sum
    is the engine's clause over the same rows, so drives and walks never join them."""
    said = ask(question)
    assert said.startswith(lead), said
    assert first is None or said.split("\n")[2].startswith(first), said
    assert "Bath" not in said and "Sam" not in said


@pytest.mark.parametrize("question", [
    "what is the newest on running", "what's the latest on running", "list my running notes", "show me notes tagged running",
    "list my notes in running", "show me all my running notes",
])
def test_a_notes_ask_about_running_is_not_the_runs_table(question):
    #: "Running notes" and "the latest on running" ask for notes (the newest note leads, audit 1031); only the runs are the table's.
    from tessellate.ai import run_query

    assert not run_query.asks_runs(question), question


@pytest.mark.parametrize("question", ["list my runs", "show my runs newest first", "my fastest run", "list my runs with their notes"])
def test_a_runs_ask_is_still_the_runs_table(question):
    from tessellate.ai import run_query

    assert run_query.asks_runs(question), question
