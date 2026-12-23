"""L-world-class-1028: "run by" or "run a club" is managing, never exercise."""

import pytest

from tessellate.ai import tagging


@pytest.mark.parametrize("note", [
    "A tutoring service run by two students",
    "The bakery is run by Sam",
    "The hall was run by volunteers",
    "I run a book club on Mondays",
    "She runs a small charity",
])
def test_managing_is_not_running(note):
    assert tagging.grounded(note, ["running"]) == []


@pytest.mark.parametrize("note", [
    "Went for a run by the river",
    "I run by the lake before work",
    "5k run on Sunday",
    "Joined a running club",
    "Out running by myself",
])
def test_exercise_keeps_the_tag(note):
    assert tagging.grounded(note, ["running"]) == ["running"]
