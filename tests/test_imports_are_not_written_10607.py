"""An import is brought in, not written (L-general-10607): Home said "You have written 1000 notes today" of one, and
"61 notes written since this time yesterday" over two the person did write."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import day_digest, realise
from tessellate.core.database import Entry
from tessellate.repo import voice
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _notes(session, brought_in: int, own: int) -> datetime:
    session.add_all([Entry(content=f"# Page {n}\nWords", source_path=f"obsidian:{n}.md", created_at=SUITE_NOW) for n in range(brought_in)])
    session.add_all([Entry(content=f"# Mine {n}\nWords", created_at=SUITE_NOW) for n in range(own)])
    session.commit()
    return SUITE_NOW + timedelta(minutes=1)


def _changed(session, now) -> list[str]:
    return [line["text"] for line in day_digest.compose(session, now)["lines"] if line["part"] == "changed"]


def test_home_says_an_import_came_in(client, session):
    _notes(session, 1200, 0)
    for seed in range(4):
        assert client.get(f"/insights/today-line?seed={seed}").json()["text"] == "1,200 notes came in today."


def test_home_says_what_you_wrote_beside_an_import(client, session):
    _notes(session, 300, 2)
    for seed in range(0, 12, 2):
        said = client.get(f"/insights/today-line?seed={seed}").json()["text"]
        assert "two" in said.lower() and "300" not in said and "Page" not in said, said


def test_the_day_so_far_tells_them_apart_and_quotes_yours(client, session):
    now = _notes(session, 59, 2)
    lines = _changed(session, now)
    assert lines[0] == "Two notes written and 59 notes brought in since this time yesterday."
    assert "Mine" in lines[1] and "Mine" in lines[2]


def test_the_week_is_what_you_wrote(session):
    now = _notes(session, 40, 3)
    assert voice.week_counts(session, now.date(), 7)[0] == 3


def test_a_count_of_a_thousand_has_its_comma():
    assert [realise.count_noun(n, "note") for n in (1, 13, 1000)] == ["one note", "13 notes", "1,000 notes"]
