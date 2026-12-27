"""A plan leaves the week only when a later note says, as a fact, that this very thing moved or is off.

Both sides of that rule, asked with no model on Monday 28 December 2026."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import promises
from tessellate.core.database import Entry
from tests._clock import SUITE_NOW, pin_clock
from tests.test_moved_readers_1227 import ask


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 28, 9, tzinfo=SUITE_NOW.tzinfo))


def _week(client, *notes) -> str:
    for note in notes:
        assert client.post("/entries", json={"content": note}).status_code == 201
    return ask(client, "What is on this week?").lower()


PILATES, BAND = "Pilates on 30 December", "Band night on 29 December"

IN_DOUBT = [
    (PILATES, "I think pilates is cancelled"),
    (PILATES, "Pilates may get cancelled"),
    (PILATES, "Pilates can be cancelled up to 24 hours before"),
    (PILATES, "Pilates gets cancelled when fewer than four turn up"),
    (PILATES, "Last year pilates was cancelled"),
    (PILATES, "Pilates was cancelled last week"),
    (PILATES, "Ask Ines why pilates is cancelled so often"),
    (BAND, "Bo wants band night moved to 5 January"),
    (BAND, "Ines asked for band night to be moved to 5 January"),
    (BAND, "Don't let band night be moved to 5 January"),
    (PILATES, "Apparently pilates is cancelled"),
    (PILATES, "Pilates is probably cancelled"),
    (PILATES, "Pilates sometimes gets cancelled"),
    (PILATES, "Pilates is usually cancelled over Christmas"),
    (PILATES, "Find out how pilates gets cancelled"),
    (PILATES, "Bo asked for pilates to be cancelled"),
    (PILATES, "Bo asked me to cancel pilates"),
    (PILATES, "Worried pilates is cancelled"),
    (PILATES, "Pilates seems to be cancelled"),
    (BAND, "Thinking of moving band night to 5 January"),
    (BAND, "Should band night be moved to 5 January"),
    (BAND, "We can move band night to 5 January"),
    (PILATES, "Pilates used to be cancelled at New Year"),
]

PLAIN = [
    (PILATES, "Pilates is cancelled"),
    (PILATES, "Pilates cancelled"),
    (PILATES, "Pilates has been cancelled"),
    (PILATES, "Pilates was cancelled"),
    (PILATES, "They cancelled pilates"),
    (PILATES, "Ines said pilates is cancelled"),
    (PILATES, "Pilates is off"),
    (PILATES, "Pilates has been called off"),
    (PILATES, "Pilates is not happening"),
    (PILATES, "Pilates fell through"),
    (PILATES, "Sorry, pilates is cancelled this week"),
    (PILATES, "Pilates is cancelled because the hall is cold"),
    (PILATES, "Pilates moved to 5 January"),
    (PILATES, "Pilates has moved to 5 January"),
    (PILATES, "We moved pilates to 5 January"),
    (PILATES, "Pilates is now on 5 January"),
    (PILATES, "Pilates postponed to 5 January"),
    (BAND, "Band night moved to 5 January"),
    (BAND, "Band night is called off"),
    (BAND, "Band night has been pushed back to 5 January"),
    (BAND, "Band night rescheduled for 5 January"),
    (BAND, "Band night is moving to 5 January"),
    (BAND, "Band night will now be 5 January"),
]


@pytest.mark.parametrize(("plan", "said"), IN_DOUBT)
def test_in_doubt_it_stays_with_the_words_beside_it(client, plan, said):
    out = _week(client, plan, said)
    assert plan.split(" on ")[0].lower() in out and said.lower() in out, out


@pytest.mark.parametrize(("plan", "said"), PLAIN)
def test_plainly_said_it_leaves(client, plan, said):
    day = plan.split(" on ")[1].split()[0]
    assert f"{day} dec" not in _week(client, plan, said)


@pytest.mark.parametrize(
    "said",
    [
        "Pilates was cancelled, but it is back on now",
        "Pilates was cancelled but now it's back on",
        "Pilates was cancelled. It is back on now.",
        "Pilates was cancelled and then reinstated",
    ],
)
def test_taken_back_in_the_same_words(client, said):
    assert "pilates" in _week(client, PILATES, said)


@pytest.mark.parametrize(
    ("notes", "kept", "gone"),
    [
        (("Ines's pilates on 30 December", "My pilates on 31 December", "Ines's pilates is cancelled"), "31 dec", "30 dec"),
        (("Ines's pilates on 30 December", "My pilates on 31 December", "My pilates is cancelled"), "30 dec", "31 dec"),
        (("My yoga on 30 December", "Bo's yoga is cancelled"), "30 dec", None),
        (("Bo's swim on 30 December", "Bo's swim is cancelled"), "nothing", "30 dec"),
    ],
)
def test_only_whose_it_is(client, notes, kept, gone):
    out = _week(client, *notes)
    assert kept in out and (gone is None or gone not in out), out


WHOLE = [
    ("Fish and chips night on 30 December", "Fish and chips night moved to 8 January"),
    ("Rock and roll night on 30 December", "Rock and roll night moved to 8 January"),
    ("Book club on 30 December at Ines's, bring wine and crisps", "Book club is cancelled"),
    ("Parents evening on 30 December, bring the forms", "Parents evening moved to 8 January"),
    ("Pilates on 30 December, ring Bo first", "Pilates is cancelled"),
    ("Bank visit on 30 December. Take the chequebook", "Bank visit is cancelled"),
    ("Sack and spoon race on 30 December", "The sack and spoon race is cancelled"),
]


@pytest.mark.parametrize(("plan", "said"), WHOLE)
def test_a_line_is_never_cut_into_nonsense(client, plan, said):
    out = _week(client, plan, said)
    assert "30 dec" not in out, out
    noted = client.get("/reminders/noted?limit=50").json()["dates"]
    assert not [d for d in noted if d["on"] == "2026-12-30"], noted


@pytest.mark.parametrize("said", ["Deposit for the hall might be going up to £150", "Is the deposit for the hall now £150?"])
def test_an_unsure_figure_is_not_current(client, said):
    for note in ("Deposit for the hall is £100", said):
        client.post("/entries", json={"content": note})
    out = ask(client, "How much is the deposit for the hall?")
    assert "£100" in out, out


def test_a_name_with_and_in_it_is_whole_or_gone(client):
    """"Bed and breakfast" is too common a word to be sure of: it may stand, and stands whole."""
    out = _week(client, "Bed and breakfast on 30 December", "Bed and breakfast is cancelled")
    assert "30 dec" not in out or "bed and breakfast on" in out, out


def test_the_other_day_of_a_line_still_stands(client):
    for note in ("Yoga on 29 December and 5 January", "Yoga on 29 December is cancelled"):
        client.post("/entries", json={"content": note})
    assert "yoga" in ask(client, "What is on 5 January?").lower()
    assert "nothing is planned" in ask(client, "What is on this week?").lower()


def test_an_archived_notes_move_no_longer_counts(client):
    client.post("/entries", json={"content": PILATES})
    moved = client.post("/entries", json={"content": "Pilates is cancelled"}).json()["id"]
    assert client.post(f"/entries/{moved}/archive").status_code == 200
    assert "pilates" in ask(client, "What is on this week?").lower()


@pytest.mark.parametrize(
    ("said", "open_still"),
    [("I paid Bo back", False), ("Paid Bo back the £40", False), ("I paid Bo £10 back", True), ("I might pay Bo back tomorrow", True), ("I haven't paid Bo back", True)],
)
def test_a_sum_paid_back_is_no_longer_owed(session, said, open_still):
    for content in ("I owe Bo £40", said):
        session.add(Entry(content=content, created_at=datetime(2026, 12, 27, 9)))
        session.commit()
    assert bool(promises.Ledger(session).of("open")) is open_still


@pytest.mark.parametrize("said", ["Loan repayment moved to 8 January", "Loan repayment is now due 8 January"])
def test_the_list_of_days_leaves_out_what_moved(client, said):
    for note in ("Loan repayment of £100 on 30 December", said):
        client.post("/entries", json={"content": note})
    assert "30 december: loan" not in ask(client, "What is due this week?").lower()
