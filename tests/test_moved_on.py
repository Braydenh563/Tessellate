"""A later note that changes an earlier one is found by rule, and two things are never taken for one (`ai/moved_on.py`)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import moved_on
from tessellate.core.database import Entry
from tessellate.entry import timewords
from tests._clock import SUITE_NOW

TODAY = datetime(2026, 12, 26, 10, 0)


def _notes(*said: tuple[int, str]) -> list[moved_on.Note]:
    out = []
    for number, (days_ago, content) in enumerate(said, 1):
        at = TODAY - timedelta(days=days_ago)
        dates = tuple(
            (m.phrase, datetime.combine(m.at, m.time or datetime.min.time()), m.until and datetime.combine(m.until, datetime.min.time()))
            for m in timewords.find(content, at)
        )
        out.append(moved_on.Note(number, content, at, dates))
    return out


def _pairs(*said: tuple[int, str]) -> list[tuple[int, int]]:
    return [(c.was.note.id, c.now.note.id) for c in moved_on.changes(_notes(*said))]


@pytest.mark.parametrize(
    ("older", "newer"),
    [
        ("Meeting with Priya, booking flow\n## Decisions\n- Launch moves to 2 March", "Priya rang, launch has to be 23 February now, the clinic opens a second room."),
        ("Dentist for me: 8 January at 14:30, 12 Mill Lane.", "Dentist moved to 12 January at 10:00"),
        ("Dentist 8 January at 14:30", "Dentist rang, it's now 9 January"),
        ("The launch is 2 March", "Pushed the launch from 2 March to 9 March"),
        ("Harlow launch is 2 March", "Harlow site launch moved to 23 February"),
        ("Lunch with Oona on 9 January", "Oona moved lunch to 12 January"),
        ("Rent is £590 a month", "Rent went up to £640 a month from January."),
        ("Harlow budget is £8,000", "The Harlow budget is now £9,500"),
        ("Kickoff\nDecided to use Webflow for the booking site.", "Changed my mind: we use Framer, not Webflow, for the booking site."),
        ("We chose Mailchimp for the newsletter", "Switched from Mailchimp to Buttondown"),
        ("My address is 12 Oak Street", "My address is now 4 Birch Road"),
        ("Uni days this semester: Tuesday and Thursday", "Uni days are now Monday and Wednesday"),
        ("Pottery class with Leo 14 January at 18:00", "Leo says pottery class is cancelled"),
        # As a tester who was told nothing of the rule wrote them (2026-12-26).
        ("Booked the Lisbon trip: flying out Friday 8 January, back Monday 11 January. Staying at Casa do Rio.",
         "The Lisbon trip has moved: we now fly out Saturday 9 January, back Tuesday 12 January."),
        ("Priya's birthday party is Saturday 9 January at The Crown, 7pm. Bring a bottle.", "Priya's party is off, she has the flu. No new date yet."),
        ("Going with Hartley's Timber for the fence panels, they were friendliest.",
         "Changed my mind: not using Hartley's Timber after all, going with Oakfield Fencing for the panels."),
        ("Dentist with Dr. Patel on Tuesday 5 January at 9:30am, checkup and a filling.", "The dentist rang: Dr. Patel is now on Thursday 7 January at 2pm instead of the 5th."),
        ("Dave the builder quoted £4,200 for redoing the back fence and gate.", "Dave says timber has gone up, the fence is now £4,650, not £4,200."),
    ],
)
def test_a_change_is_found(older: str, newer: str) -> None:
    #: A set: a trip that moved changes the day out and the day back.
    assert set(_pairs((20, older), (0, newer))) == {(1, 2)}


@pytest.mark.parametrize(
    ("older", "newer"),
    [
        # Two clients' launches, two appointments, two invoices.
        ("Oona at Kiln wants the launch on 3 May", "Call with Priya, launch is now 23 February"),
        ("Dentist 8 January at 14:30", "Dentist 9 July at 10:00"),
        ("Invoice 101 due 14 January", "Invoice 102 is now due 20 January"),
        ("Meeting with Oona on 29 December", "Team meeting moved to 4 January"),
        # Not the same thing, though a word is shared.
        ("Launch is 2 March", "Launch party is now 5 March"),
        ("Tax return due 31 January", "Tax instalment moved to 5 February"),
        ("Priya's birthday is 8 February", "Priya moved the launch to 23 February"),
        ("Mum's birthday is 14 January", "Dad's birthday lunch is now 20 January"),
        # Money already spent, and another sort of figure.
        ("Paid rent £590", "Rent went up to £640"),
        ("Rent is £590 a month", "Rent for the year is now £7,680 a year"),
        ("Priyanka's leaving party is Friday 15 January at The Crown.", "Priya's party is off, she has the flu."),
        ("Mum's party is 9 January", "Priya's party is off"),
        ("Dentist for the dog, Mr. Okafor the vet, Tuesday 19 January at 10am", "The dentist rang: Dr. Patel is now on Thursday 7 January at 2pm."),
        # The day had passed, so it was not moved.
        ("Team lunch 10 December", "Team lunch moved to 14 January"),
        # Nothing is changed.
        ("Launch is 2 March", "Launch is 2 March now, confirmed"),
        ("The kitchen is blue", "The kitchen is now painted"),
        ("I use Affinity for logos", "Tried Affinity, not Adobe, for a day"),
        ("I use Affinity for logos", "Use Figma, not Affinity, for the app screens"),
        ("Use a tin for the biscuits", "Use a box, not a tin, for the biscuits"),
    ],
)
def test_two_things_are_not_one(older: str, newer: str) -> None:
    assert _pairs((20, older), (0, newer)) == []


def test_each_older_note_is_given_the_newest_change() -> None:
    said = _pairs((30, "Launch is 2 March"), (20, "Launch moved to 9 March"), (2, "Launch is now 23 February"))
    assert said == [(1, 3), (2, 3)]


def test_a_later_line_of_the_same_note_counts() -> None:
    found = moved_on.changes(_notes((5, "Harlow log\nLaunch is 2 March\nLaunch moved to 23 February")))
    assert [(c.was.said, c.now.said) for c in found] == [("Launch is 2 March", "Launch moved to 23 February")]


def test_both_sides_are_the_persons_own_sentences() -> None:
    (change,) = moved_on.changes(_notes((20, "# Notes\n- [ ] Launch moves to **2 March**"), (0, "Launch is now 23 February. Tell Tom.")))
    assert (change.was.said, change.now.said) == ("Launch moves to **2 March**", "Launch is now 23 February.")


def test_a_ticked_line_is_done_with() -> None:
    assert _pairs((20, "- [x] Launch page by 2 March"), (0, "Launch page moved to 9 March")) == []


def test_a_line_added_to_an_old_note_is_as_new_as_the_edit() -> None:
    old, new = _notes((30, "Harlow log\nLaunch is 2 March"), (10, "Launch moved to 9 March"))
    #: The log gained its last line today, after the other note was written.
    log = "Harlow log\nLaunch is 2 March\nLaunch moved to 23 February"
    (edited,) = _notes((30, log))
    edited = moved_on.Note(1, log, old.at, edited.dates, before=((old.content, TODAY),))
    found = moved_on.changes([edited, new])
    assert {(c.was.said, c.now.said) for c in found} == {
        ("Launch is 2 March", "Launch moved to 23 February"),
        ("Launch moved to 9 March", "Launch moved to 23 February"),
    }


def test_a_price_a_later_note_changed_names_both_notes_as_its_evidence(client, session):
    """The answer quoted two notes and its Evidence listed none, so it read as one nothing backs."""
    from tessellate.api import chat_moved

    ids = [client.post("/entries", json={"content": body}).json()["id"] for body in ("Rent is $1,800 a month.", "Rent goes up to $1,950 in January.")]
    old = session.get(Entry, ids[0])
    old.created_at = SUITE_NOW - timedelta(days=60)
    session.get(Entry, ids[1]).created_at = SUITE_NOW
    session.commit()
    events = chat_moved.events(session, "what is my rent", SUITE_NOW)
    cited = [row for e in events if e["type"] == "grounding" for row in e["sentences"]]
    #: January is still to come in August: the note that holds is cited first.
    assert [row["note_id"] for row in cited] == ids, events
    assert all(row["sentence"] in events[0]["delta"] for row in cited)
