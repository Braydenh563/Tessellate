"""L-chat-629: runs read once into records (date, distance, time, pace,
place, note) from the notes, so the query reader can answer over them. The
1212 notebook plus `tests/_seed_runs_1213.py`; fixed clock."""

from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace

from tessellate.ai import run_records
from tessellate.ai.recognise_units import stopwatch_times


def _note(content, tags="[]", made=datetime(2026, 11, 20)):
    return SimpleNamespace(id=1, content=content, created_at=made, tags=tags)


def test_a_run_sentence_gives_distance_time_place_and_note():
    (run,) = run_records.runs_of(_note("Ran 5km in 27:40 along the river. Knee fine."))
    assert (run.metres, run.distance, run.seconds, run.time) == (5000, "5km", 1660, "27:40")
    assert (run.place, run.note, run.day) == ("the river", "Knee fine.", date(2026, 11, 20))
    assert run_records.pace_words(run.pace) == "5:32 per km"


def test_a_log_note_gives_one_run_per_line_on_its_own_day():
    runs = run_records.runs_of(_note("Running log\n- 6 Sep: 10km in 58:02 at Victoria Park\n- 13 Sep: 8k in 44:30"))
    assert [(r.day, r.distance, r.time, r.place) for r in runs] == [
        (date(2026, 9, 6), "10km", "58:02", "Victoria Park"), (date(2026, 9, 13), "8k", "44:30", "")]


def test_hours_miles_and_minutes_are_read():
    (race,) = run_records.runs_of(_note("Half marathon race: 21.1km in 1:58:40. Legs gone."))
    assert (race.seconds, run_records.time_words(race.seconds), race.note) == (7120, "1:58:40", "Legs gone.")
    (jog,) = run_records.runs_of(_note("Easy jog, 3.1 miles in 31 minutes around the lake."))
    assert (round(jog.metres), jog.seconds, jog.place) == (4989, 1860, "the lake")


def test_a_pace_or_a_clock_is_no_run_time():
    (run,) = run_records.runs_of(_note("Morning run: 8k at 7:30 am, pace 5:38/km"))
    assert run.time is None
    assert stopwatch_times("pace 5:38/km, 5:40 per km, at 7:30, 7:30am") == []


def test_notes_that_are_no_runs_give_none():
    for text in ("Drove 120km to Bath for the wedding.", "Walked 5km with Sam after lunch.",
                 "# Goals for this year\n\n- Run a half marathon\n- Save $5,000 for Japan",
                 "Serverless means you run functions without managing servers."):
        assert run_records.runs_of(_note(text, tags='["running"]')) == [], text


def test_the_seeded_notebook_holds_seven_runs_oldest_first(session):
    from tessellate.core.database import Entry
    from tests._seed_runs_1213 import seed

    seed(session)
    runs = run_records.all_runs(session.query(Entry).all())
    assert [(r.day.isoformat(), r.distance, r.time) for r in runs] == [
        ("2026-09-06", "10km", "58:02"), ("2026-09-13", "8k", "44:30"), ("2026-10-18", "21.1km", "1:58:40"),
        ("2026-10-28", "5km", "29:10"), ("2026-11-15", "5km", "27:40"), ("2026-11-29", "5k", "26:55"),
        ("2026-12-06", "3.1 miles", "31 minutes")]
