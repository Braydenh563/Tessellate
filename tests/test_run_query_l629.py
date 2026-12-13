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
FASTEST = "Fastest by pace: 5k in 26:55 on 29 November, 5:23 per km."
FASTEST_5K = "Fastest 5k: 26:55 on 29 November."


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
    "which 5k run was fastest", "fastest 5 km", "my 5k PB", "what's my best time for 5k",
])
def test_the_fastest_at_one_distance_is_by_time(ask, question):
    assert ask(question) == FASTEST_5K


@pytest.mark.parametrize(("question", "said"), [
    ("how many runs in November", "2 runs in November."),
    ("how many times did I run in November?", "2 runs in November."),
    ("number of runs in November", "2 runs in November."),
    ("how many runs did I do last month", "2 runs in November."),
    ("count my runs in November", "2 runs in November."),
    ("how many runs in November, just the number", "2 runs in November."),
    ("how many runs have I logged", "7 runs."),
    ("how many runs in October", "2 runs in October."),
    ("how many runs this month", "1 run in December."),
    ("how many runs from October to November", "4 runs from October to November."),
])
def test_runs_are_counted(ask, question, said):
    assert ask(question) == said


@pytest.mark.parametrize(("question", "said"), [
    ("list my runs in November", "2 runs in November, oldest first:\n- 15 November, 5km, 27:40\n- 29 November, 5k, 26:55"),
    ("my runs newest first with date and pace", "7 runs, newest first:\n- 6 December, 6:13 per km\n- 29 November, 5:23 per km\n"
     "- 15 November, 5:32 per km\n- 28 October, 5:50 per km\n- 18 October, 5:37 per km\n- 13 September, 5:34 per km\n- 6 September, 5:48 per km"),
    ("longest run", "Longest run: 21.1km on 18 October, in 1:58:40."),
    ("my slowest run", "Slowest by pace: 3.1 miles in 31:00 on 6 December, 6:13 per km."),
    ("how far did I run in total", "59.1 km in 7 runs."),
    ("total distance run in November, just the number", "10 km in 2 runs in November."),
    ("my last run", "Last run: 6 December, 3.1 miles in 31:00."),
    ("first run I logged", "First run: 6 September, 10km in 58:02."),
    ("runs by month", "Runs by month:\n- September: 2\n- October: 2\n- November: 2\n- December: 1"),
    ("where did I run", "4 runs with a place, oldest first:\n- 6 September, Victoria Park\n- 15 November, the river\n"
     "- 29 November, Hyde Park\n- 6 December, the lake"),
])
def test_other_shapes(ask, question, said):
    assert ask(question) == said
