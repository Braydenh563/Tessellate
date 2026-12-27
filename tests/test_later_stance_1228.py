"""What a later note says of a plan: off, moved, back on, or unsure. One table, asked of every reader.

Plan written 1 December, the later note 20 December, asked on Monday 28 December 2026, all with no model."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.core import deps
from tessellate.core.database import Entry
from tests._clock import SUITE_NOW, pin_clock
from tests.test_moved_readers_1227 import ask

NOW = datetime(2026, 12, 28, 9, tzinfo=SUITE_NOW.tzinfo)
PLAN = "Pilates on 30 December"


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _notes(client, *notes) -> None:
    """The first written 1 December, each later one a day after the one before from 20 December."""
    ids = [client.post("/entries", json={"content": note}).json()["id"] for note in notes]
    with deps.get_db().session() as session:
        for n, made in enumerate(ids):
            session.get(Entry, made).created_at = datetime(2026, 12, 1, 9) if not n else datetime(2026, 12, 19, 9) + timedelta(days=n)
        session.commit()


def _readers(client) -> dict[str, str]:
    asked = {"week": "What is on this week?", "when": "When is pilates?", "is": "Is pilates still on?", "day": "What is on 30 December?"}
    said = {name: ask(client, question).lower() for name, question in asked.items()}
    noted = client.get("/reminders/noted?limit=50").json()["dates"]
    said["noted"] = " ".join(f"{d['on']} {d['text']}" for d in noted).lower()
    return said


#: The week, the day and the list of days hold a plan by its day; "when" and "is it on" by saying it.
def _stands(said: dict[str, str]) -> bool:
    listed = "30 december" in said["week"] and "pilates on 30 december" in said["day"] and "2026-12-30" in said["noted"]
    return listed and all("it is off" not in said[name] and "30 december" in said[name] for name in ("when", "is"))


def _gone(said: dict[str, str]) -> bool:
    listed = "30 december**" not in said["week"] and "[pilates on 30 december]" not in said["day"] and "2026-12-30" not in said["noted"]
    return listed and ("it is off" in said["is"] + said["when"] or "5 january" in said["when"])


UNSURE = [
    "has pilates been cancelled",
    "is pilates cancelled",
    "pilates cancellation policy: cancelled classes are refunded",
    "pilates is cancelled on bank holidays",
    "pilates was cancelled in November",
    "they may move pilates to 5 January",
    "move pilates to 5 January",
    "did they cancel pilates",
    "cancel pilates",
    "pilates might be off",
    "pilates is off if it snows",
    "I hear pilates could be cancelled",
    "pilates is never cancelled",
    "pilates is only cancelled when the hall floods",
    "Ines wants pilates cancelled",
    "need to move pilates to 5 January",
    "remember to cancel pilates",
    "pilates is cancelled for beginners only",
    "pilates got cancelled twice last term",
    "can we move pilates to 5 January",
    "they are thinking of moving pilates",
    "if pilates is cancelled I will swim",
    "pilates cancellations happen a lot",
]
NOT_ABOUT = [
    "the pilates on 6 January moved to 13 January",
    "yoga is cancelled",
    "Bo cancelled the car insurance",
    "pilates mat is a lovely blue",
    "the party is off",
]
BACK = [
    "ignore that, pilates is on",
    "scratch that, pilates is going ahead",
    "actually it's not cancelled",
    "pilates is still happening",
    "pilates is back on",
    "pilates is on again",
    "good news, pilates is not cancelled after all",
    "pilates is still on",
    "correction: pilates is going ahead",
    "my mistake, pilates is on",
]
OFF = [
    "pilates is cancelled",
    "pilates class is cancelled",
    "just heard pilates is off",
    "pilates is not going ahead",
    "pilates isn't happening",
    "pilates wont be happening",
    "pilates on the 30th is cancelled",
    "Wednesday pilates is cancelled",
    "pilates cancelled again",
    "pilates is scrapped",
    "pilates has been postponed",
    "pilates's been moved to 5 January",
    "pilates has been moved to 5 January",
    "they've cancelled pilates",
    "pilates won't be running",
    "no pilates this week",
    "pilates is off, sadly",
    "text from Ines: pilates is cancelled",
    "Ines says pilates is off",
    "heads up, pilates is called off",
]


@pytest.mark.parametrize("said", UNSURE + NOT_ABOUT)
def test_not_said_as_a_fact_of_this_one_it_stays(client, said):
    _notes(client, PLAN, said)
    answers = _readers(client)
    assert _stands(answers), answers


@pytest.mark.parametrize("said", [UNSURE[0], UNSURE[3], UNSURE[5], UNSURE[6]])
def test_unsure_words_are_shown_beside_it(client, said):
    _notes(client, PLAN, said)
    answers = _readers(client)
    assert all(said.lower() in answers[name] for name in ("week", "when", "is", "day")), answers


@pytest.mark.parametrize("said", OFF)
def test_said_as_a_fact_the_old_day_is_gone(client, said):
    _notes(client, PLAN, said)
    answers = _readers(client)
    assert _gone(answers), answers
    if "5 January" in said:
        assert "5 january" in answers["when"], answers


@pytest.mark.parametrize("said", BACK)
@pytest.mark.parametrize("first", ["pilates is cancelled", "pilates has moved to 5 January"])
def test_taken_back_the_day_stands(client, first, said):
    _notes(client, PLAN, first, said)
    answers = _readers(client)
    assert "30 december" in answers["week"] and "2026-12-30" in answers["noted"] and "it is off" not in answers["is"], answers


def test_the_latest_counts(client):
    _notes(client, PLAN, "pilates is cancelled", "pilates is back on", "pilates is cancelled again")
    assert _gone(_readers(client))


def test_an_unsure_line_never_brings_back_a_day(client):
    _notes(client, PLAN, "pilates is cancelled", "is pilates on")
    assert _gone(_readers(client))


def test_vet_and_brunch_keep_the_other_thing(client):
    _notes(client, "30 December: pilates, brunch with Ana", "pilates is cancelled")
    week = ask(client, "What is on this week?").lower()
    assert "\n- 30 december: brunch with ana" in week, week


def test_only_the_day_named_goes(client):
    _notes(client, "Pilates on 30 December and 31 December", "pilates on the 30th is cancelled")
    noted = [d["on"] for d in client.get("/reminders/noted?limit=50").json()["dates"]]
    assert noted == ["2026-12-31"]


def test_the_vet_moved_leaves_the_bins(client):
    _notes(client, "Vet on 29 December and bins on 29 December", "the vet moved to 5 January")
    noted = [d["text"].lower() for d in client.get("/reminders/noted?limit=50").json()["dates"] if d["on"] == "2026-12-29"]
    assert noted == ["bins on 29 december"], noted


def test_the_thing_named_in_the_line_before(client):
    _notes(client, "Vet on 30 December", "rang the vet, appointment moved to 5 January")
    assert "30 december**" not in ask(client, "What is on this week?").lower()


def test_an_archived_notes_word_is_no_longer_counted(client):
    _notes(client, PLAN, "pilates is cancelled")
    later = client.get("/entries").json()
    made = next(e["id"] for e in (later["entries"] if isinstance(later, dict) else later) if e["content"] == "pilates is cancelled")
    done = client.post(f"/entries/{made}/archive")
    assert done.status_code == 200
    answers = _readers(client)
    assert _stands(answers) and "cancelled" not in answers["is"], answers
