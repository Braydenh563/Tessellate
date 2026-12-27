"""Money and deadline questions a review of chat with no model found answered wrongly: a list under a heading counted
in part, a price that moved or was cancelled said as it was, "no note mentions" of a note that names the thing another
way, and another person's debt given for one nobody noted. Clock: Monday 10 August 2026, 10:30."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_overview_1743 import ask

NOW = datetime(2026, 8, 10, 10, 30)

SUBS = "Subscriptions: Netflix 10.99 a month, Spotify 11.99 a month, iCloud 2.99 a month"
WITH_DISNEY = "Subscriptions: Disney 7.99 a month, Netflix 10.99 a month, Spotify 11.99 a month, iCloud 2.99 a month"
INSURED = "Insurance: car 45 a month, home 12 a month, pet 20 a month"
CAR = "Car: insurance 45 a month, tax 15 a month"
BROADBAND = ["broadband 29 a month", "broadband going up to 34 in September"]

#: (the notes, the question, words the answer must hold, words it must not).
CASES = {
    "a headed list is all of it": ([SUBS], "how much do I spend on subscriptions a month", ["25.97", "Netflix", "Spotify", "iCloud"], []),
    "the cancelled one is left out": ([WITH_DISNEY, "Cancelled Disney, 7.99 a month."], "how much do I spend on subscriptions a month", ["25.97"], ["Disney"]),
    "cancelled with no figure": ([f"{SUBS}, Disney 7.99 a month", "Cancelled Disney last week."], "what subscriptions do I pay for", ["25.97"], ["Disney"]),
    "asked for the total": ([SUBS], "how much are my subscriptions", ["25.97"], []),
    "a heading asked of": ([INSURED], "what do I pay for insurance", ["77"], []),
    "one item of a headed list": ([INSURED], "how much is my pet insurance", ["20 a month:"], []),
    "a heading that is the thing": ([CAR], "how much do I pay for the car", ["60 a month in all"], []),
    "one item under the thing": ([CAR], "how much is car tax", ["15 a month:"], []),
    "the price it went up to": (["Gym 32 a month. Gym went up to 36 a month."], "how much do I pay for the gym", ["36 a month"], ["68"]),
    "the newer price of two notes": (["Netflix 10.99 a month", "Netflix now 12.99 a month"], "what do I pay for Netflix", ["12.99"], ["10.99"]),
    "a coming price stands beside": (BROADBAND, "how much is broadband", ["29 a month", "going to 34 in September"], []),
    "a coming price in a sum": (BROADBAND, "what do I pay for broadband", ["29 a month (going up to 34 in September)"], []),
    "a coming rent asked plainly": (["Rent is 900 a month", "Rent going up to 950 from September"], "what is my rent", ["900 a month"], []),
    "a cancelled price is not paid": (["Cancelled the gym, 36 a month."], "how much is the gym", ["Nothing now"], []),
    "do I still pay for a cancelled one": ([SUBS, "Cancelled Netflix in June."], "do I still pay for Netflix", ["No.", "Cancelled Netflix in June"], []),
    "a dissertation is the thesis": (["Dissertation: hand in by 3 May 2027"], "when is the thesis deadline", ["3 May 2027", "dissertation"], ["No note mentions"]),
    "a vacation is the holiday": (["Vacation budget is 900 euros"], "what's the budget for the holiday", ["900 euros", "vacation"], ["No note mentions"]),
    "a website is the site": (["Website redesign deadline is 21 August"], "when is the site revamp deadline", ["21 August", "website"], ["No note mentions"]),
    "nothing near is still said": (["Website redesign deadline is 21 August"], "when is the garden deadline", ["No note mentions garden"], []),
    "nobody else's debt": (["I owe Marta £10"], "what do I owe dad", ["No note says you owe Dad anything."], ["Marta"]),
}


@pytest.mark.parametrize("notes, question, holds, lacks", CASES.values(), ids=CASES)
def test_answered_from_what_the_notes_say(client, session, monkeypatch, notes, question, holds, lacks):
    pin_clock(monkeypatch, NOW)
    for text in notes:
        manager.record_dates(session, manager.create_entry(session, text, None, []), now=NOW)
    session.commit()
    answer = ask(client, question)["text"]
    assert not [w for w in holds if w not in answer], answer
    assert not [w for w in lacks if w in answer], answer
