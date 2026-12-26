"""Which note answers, and what is concluded from it (audits of 2026-12-22: a1, b1, c1, b2). No model, fixed clock.

The composer denied what search had found, called it general knowledge, answered from a note on something else, or
said yes where the note says no. Every case below runs through POST /chat/stream in Ask and in Chat.
"""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = dt.datetime(2026, 12, 22, 10, 0, 0)

NOTES = [
    ("Kiln room: Dana asked if we can fire raku pieces this term. The college says it is out of scope until the flue is fixed.", ()),
    ("Choir tour budget check: spent €1,250 of €4,000 so far.", ()),
    ("Paid the gas bill, €310.40", ()),
    ("# Nadia Petrova\n\nTeaches violin on Thursdays. Allergic to nuts.", ()),
    ("Nadia sent the score for the winter concert.", ()),
    ("Lift home from Nadia on Saturday.", ()),
    ("# Loft conversion\n\nArchitect: Bell & Moor, fee £3,200. Windows from Velora (ordered, arriving 1 May).\n\nStill to choose:\n- [ ] flooring\n- [ ] blinds", ()),
    ("# Fig tree\n\nLeaf scorch came back in July. This time: water deeply, shade it at noon.", ()),
    ("ledger export gives dates day first, not month first", ()),
    ("# Regex for postcodes\n\n```python\nre.compile(r'[A-Z]{1,2}\\d')\n```", ()),
    ("# Parcel route\n\n```mermaid\nflowchart LR\n  Depot --> Van --> Door\n```", ()),
    ("# Compost heap\n\nTurn the heap every two weeks. In autumn mix in dry leaves, it gets too wet.", ()),
    ("Concert programmes bought, 3 x £12, for grandad", ()),
    ("# Shed door\n\nHinges from the ironmonger. The varnish is still with Omar.", ()),
    ("# Spring fair retro\n\n## What went well\n\nThe bake stall sold out.\n\n## What did not go well\n\nThe card reader failed twice.", ()),
    ("# Allotment\n\nThe allotment is plot nine. Owner: Wren Okoro. Rent day: 1 March.\n\n- [x] Clear the bed\n- [x] Fix the tap\n- [ ] Order seed potatoes", ()),
    ("# Call with Wren\n\nIvo will own the watering rota for the allotment.", ()),
    ("Last candle batch was lumpy. Probably poured too cold. Try 70 C next time.", ()),
    ("# Recipe: lentil dal\n\nToast the spices first. Serves 6.", ()),
    ("Broadband is £34 a month, taken on the 5th", ()),
    ("Gym pass £28, pool pass £19 a month", ()),
    ("# Fitness log\n\nResting pulse 58 in December, was 66 in September.", ()),
    ("# Decision: the newsletter moves to Ghost, not Substack\n\nAgreed with Omar on 3 October. Cheaper per reader and no tracking.", ()),
    ("# Wild mushrooms\n\nSome here upset the stomach, so never eat raw mushrooms.", ()),
    ("# Norway trip\n\nA rail pass costs more than singles for this trip, so skip it. Staying near Voss.", ()),
    ("Norway budget: ferry 210, cabin 640, food 300.", ()),
    ("# Panel for the bursary\n\nPanel: Dana, Omar and Wren.", ()),
]


@pytest.fixture
def go(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for i, (text, tags) in enumerate(NOTES):
        entry = manager.create_entry(session, text, "Personal", list(tags))
        entry.created_at = entry.updated_at = dt.datetime(2026, 11, 1, 9) + dt.timedelta(days=i)
    session.commit()

    def ask(question: str, chat: bool) -> str:
        return _ask(client, question, **({} if chat else {"notes_only": True, "answer_from": "notes"}))["text"]

    return ask


MODES = pytest.mark.parametrize("chat", [False, True], ids=["ask", "chat"])

#: (question, what the answer holds, what it never says)
SAID = [
    #: The note says no, or gives the figures.
    ("is raku in scope for the kiln room?", ["No.", "out of scope"], ["Yes"]),
    ("is it safe to eat raw mushrooms?", ["No.", "never eat raw mushrooms"], ["stay on this computer"]),
    ("how much is left in the choir tour budget", ["€2,750 left", "€1,250 of €4,000"], ["310"]),
    ("what's left of the choir tour budget?", ["€2,750 left"], []),
    ("how much did the concert programmes cost?", ["£36 (3 x £12)"], []),
    ("how much did I spend on grandad?", ["£36"], ["3 x", "bought,."]),
    ("is broadband more than 30", ["Yes", "£34"], ["couldn't find"]),
    ("is broadband less than £30?", ["No", "£34"], []),
    ("which is cheaper, the gym pass or the pool pass?", ["pool pass", "£19", "£28"], []),
    ("is the gym pass cheaper than the pool pass?", ["No", "£19", "£28"], []),
    ("is my resting pulse going down?", ["Yes", "66", "58"], []),
    ("is my resting pulse going up?", ["No", "66", "58"], []),
    #: The note about the thing asked for.
    ("who is Nadia?", ["violin"], []),
    ("who is the loft architect", ["Bell & Moor"], ["Velora:"]),
    ("who owns the allotment", ["Wren Okoro"], ["Ivo:"]),
    ("who is on the bursary panel", ["Dana, Omar and Wren"], ["comes up once"]),
    ("how many does the dal serve", ["6"], []),
    ("what is the budget for the trip", ["cabin 640"], ["rail pass"]),
    ("why did we pick Ghost for the newsletter?", ["Cheaper per reader"], ["flooring", "do not say why"]),
    ("why was the last candle batch lumpy", ["poured too cold"], ["do not say why"]),
    ("what went well", ["bake stall sold out"], ["card reader"]),
    ("what didn't go well", ["card reader failed twice"], ["bake stall"]),
    ("what did not go well at the spring fair", ["card reader failed twice"], ["bake stall"]),
    ("what's on the allotment to-do list", ["Order seed potatoes"], ["Clear the bed"]),
    ("what have I finished on the allotment", ["Clear the bed", "Fix the tap"], ["seed potatoes"]),
    ("how often should I turn the compost?", ["every two weeks"], ["titled or tagged"]),
    #: Found, so never denied, refused or called general knowledge.
    ("how do I stop leaf scorch on the fig tree", ["water deeply"], ["Nothing in these notes"]),
    ("what does the ledger export give dates in", ["day first"], ["general knowledge"]),
    ("how do I match postcodes with a regex", ["```python", "re.compile"], ["doesn't seem", "general knowledge"]),
    ("what does the parcel route look like", ["```mermaid", "Depot"], ["general knowledge"]),
    ("what goes on the compost heap in autumn?", ["dry leaves"], ["couldn't find"]),
]


@MODES
@pytest.mark.parametrize("question,holds,never", SAID, ids=[s[0][:40] for s in SAID])
def test_the_note_that_answers_is_said(go, question, holds, never, chat):
    said = go(question, chat)
    assert all(h in said for h in holds) and not any(n in said for n in never), said


@MODES
@pytest.mark.parametrize("question", ["is the shed door finished?", "is the loft conversion ready"])
def test_a_yes_or_no_the_note_does_not_settle_is_said_to_be_open(go, question, chat):
    said = go(question, chat)
    assert "do not settle that with a yes or a no" in said or said.startswith("Nothing here says it outright"), said


@MODES
@pytest.mark.parametrize("question", [
    "which is cheaper, the gym pass or the climbing pass?",  # no price for the second
    "is broadband more than the mortgage",  # no figure to compare with
    "is my weight going down",  # no readings
    "is the ferry safe",
])
def test_no_verdict_without_the_figures(go, question, chat):
    said = go(question, chat)
    assert not said.startswith(("Yes", "No.", "No,", "The gym", "Gym")), said


@MODES
def test_another_things_figures_are_not_taken_off_a_budget(go, chat):
    said = go("how much is left in the Norway budget", chat)
    assert "2,750" not in said and "310.40" not in said, said


@MODES
def test_a_role_no_line_gives_is_not_filled_with_a_name(go, chat):
    said = go("who is the loft plumber", chat)
    assert not said.startswith(("Velora", "Bell")), said


@MODES
def test_a_warning_on_another_thing_is_no_verdict(go, chat):
    said = go("is it safe to eat raw figs", chat)
    assert not said.startswith("No."), said


@MODES
@pytest.mark.parametrize("question,holds", [
    ("what's the capital of Peru", "general knowledge"),
    ("who won the 1994 world cup", "general knowledge"),
    ("is it safe to keep my notes here", "on this computer"),
    ("are my notes private", "on this computer"),
])
def test_what_was_right_stays(go, question, holds, chat):
    assert holds in go(question, chat).lower()  # the label opens the credit line now, so with a capital


@MODES
def test_a_search_by_meaning_alone_says_no_note_holds_the_word(client, session, monkeypatch, chat):
    pin_clock(monkeypatch, NOW)
    for text in ("Rent is £900 a month", "Trip budget: ferry 210, cabin 640"):
        manager.create_entry(session, text, "Personal")
    session.commit()
    body = {} if chat else {"notes_only": True, "answer_from": "notes"}
    said = _ask(client, "do I have any notes on tax?", **body)["text"]
    assert "about “tax”" not in said or "no notes" in said.lower(), said


#: A verdict the note only looks to support: (the notes, the question, what the answer never opens with, what it holds).
LEANING = [
    (["Morning run: 30 minutes round the lake"], "is my morning run longer than 5 km", ("Yes", "No,"), []),
    (["Morning run: 6 km round the lake"], "is my morning run longer than 5 km", (), ["Yes, it is 6"]),
    (["# Budgets\n\nAster: spent £500 of £1,000.\n\nBryony: spent £700 of £2,000."], "how much is left in the Bryony budget", ("£500",), ["£1,300 left"]),
    (["Of £2,000 for the Clover budget, £700 is spent."], "how much is left in the Clover budget", ("-",), ["£1,300 left"]),
    (["Clover budget: spent £2,100 of £2,000."], "how much is left in the Clover budget", (), ["£100 over"]),
    (["Dana can't swim yet, lessons on Tuesdays."], "is it safe to swim", ("No.",), []),
    (["Carrots are fine to eat raw, never the kidney beans."], "is it ok to eat raw carrots", ("No.",), []),
    (["# Cat\n\nThe cat is brushed daily. Feed her tuna."], "how often should I feed the cat", ("“The cat is brushed",), []),
    (["# Weigh-ins\n\nWeight: in July it was 80, in August it was 90, in October it was 78."], "is my weight going up", ("Yes",), []),
    (["# Weigh-ins\n\nWeight: in July it was 80, in August it was 90, in October it was 78."], "is my weight going down", (), ["Yes, from 80 to 78"]),
    (["Shopping: 3 lemons, 9 limes"], "which is cheaper, lemons or limes", ("Lemons",), []),
    (["Tide pass £12 a month", "Moor pass £90"], "which is cheaper, the tide pass or the moor pass", ("The tide pass", "Tide pass"), []),
    (["The bread was flat because the yeast was dead. Maybe try a new oven."], "why was the bread flat", ("“Maybe",), ["yeast was dead"]),
    (["# Ingrid Sol\n\nStage manager on Lantern. Lives by the canal."], "is Lantern on track", ("No", "Yes"), []),
    (["Lantern rehearsal on Monday at 7."], "is the Lantern rehearsal on the pier", ("No", "Yes"), []),
    (["Milo sleeps in the crate."], "is Milo in the garden", ("Yes",), []),
    (["Orchard budget check: spent €31,200 of €84,000 so far", "Weekend away: hotel 640, food 120"], "is the Orchard budget more than 90,000", ("Yes", "Two"), ["No, it is €84,000"]),
    (["Orchard budget check: spent €31,200 of €84,000 so far", "Weekend away: hotel 640, food 120"], "is the Orchard budget more than 50,000", ("No",), ["Yes, it is €84,000"]),
    (["Bergen budget: ferry 210, cabin 640, food 300"], "what's the total cost of the Bergen trip", ("That's general",), ["cabin 640"]),
    (["# Catch-up with Ivo\n\nCalled about the lease. Ivo to send the plan."], "what is my optician called", (), ["nothing in your notes about “optician”"]),
    (["# Plane\n\nSeat 12A."], "is it safe to fly while pregnant", ("Your notes stay",), []),
]


@pytest.mark.parametrize("notes,question,never,holds", LEANING, ids=[f"{i}-{row[1][:30]}" for i, row in enumerate(LEANING)])
def test_a_verdict_is_given_only_when_the_note_supports_it(client, session, monkeypatch, notes, question, never, holds):
    pin_clock(monkeypatch, NOW)
    for text in notes:
        manager.create_entry(session, text, "Personal")
    session.commit()
    said = _ask(client, question)["text"]
    assert not (never and said.startswith(never)) and all(h in said for h in holds), said
