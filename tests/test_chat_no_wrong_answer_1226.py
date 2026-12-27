"""Notes the new readers must not read a wrong figure, day or yes out of (the second reading of L-chat-8401's changes).

Each case is a note and a question that gave a wrong answer: a wrong yes is worse than none."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_digest, composer_extra, drafting
from tessellate.ai.composer_study import Ctx

NOW = datetime(2026, 12, 26, 9, 0)


def _rows(*texts: str) -> list[dict]:
    return [{"id": i, "content": text, "created_at": "2026-12-20"} for i, text in enumerate(texts, start=1)]


def _said(question: str, *texts: str) -> str:
    return str((composer_digest.answer(question, _rows(*texts), today=NOW.date()) or {}).get("text") or "")


@pytest.mark.parametrize(("question", "texts"), [
    ("does the holiday end before the course starts", ("Holiday: 2 April 2027 to 16 April 2027", "Course: starts 9 April")),
    ("is the lease ending before the holiday", ("Lease: signed 1 March 2025, ends 31 May 2027", "Holiday: 2 April 2027")),
    ("is the trip before the dentist", ("Trip: flights booked on 2 January, we fly out 20 March", "Dentist: 1 March")),
    ("is the party before the exam", ("Exam: 9 January", "Party: not on 3 January any more, now 12 January")),
    ("does the course end before the holiday", ("Course: starts 9 April", "Holiday: 20 April 2027")),
])
def test_a_thing_with_two_days_or_the_other_end_is_not_set_against_another(question, texts):
    assert composer_extra.worked(Ctx(question=question, notes=_rows(*texts), now=NOW)) is None
    assert not _said(question, *texts).startswith(("Yes", "No,"))


@pytest.mark.parametrize("tail", ["paid since 2019", "and I am 34", "walked 12, read 3", "renews on 14, password changed"])
def test_a_figure_after_a_price_is_not_a_price(tail):
    said = _said("how much do I spend on subscriptions a month?", f"Netflix is 10.99 a month{'' if tail.startswith('and') else ','} {tail}")
    assert "10.99" in said and "in all" not in said and said.count("a month") == 1, said


@pytest.mark.parametrize(("texts", "says", "never"), [
    (("Netflix is £10.99 a month", "Rent £900 a month", "Gran gives me £20 a month"), "£10.99", ("900", "20 a month", "in all")),
    (("Netflix is £10.99 a month", "Saving £200 a month for the holiday"), "£10.99", ("200", "in all")),
    (("Netflix is 10.99 a month, Spotify 11.99, cancelled Disney 7.99",), "22.98", ("7.99", "30.97")),
    (("Cancelled Netflix, it was £10.99 a month",), "", ("10.99",)),
    (("Netflix is 10.99 a month, Spotify 11.99, gym 32 a week",), "gym 32 a week", ("in all",)),
])
def test_only_what_is_paid_for_a_subscription_is_added_up(texts, says, never):
    said = _said("what subscriptions do I pay for", *texts)
    assert says in said, said
    assert not [n for n in never if n in said], said


@pytest.mark.parametrize("text", [
    "Run club: meet Tuesdays. Plan to go for a run on Sunday",
    "Running: need new shoes before I can run again",
    "Running shoes cost 90 pounds",
])
def test_a_plan_or_a_purchase_is_no_run(text):
    assert "Yes" not in _said("did I go for a run", text)


@pytest.mark.parametrize(("text", "starts"), [
    ("Never slept better than at the cottage", "Yes"),
    ("Slept badly on Monday. Slept really well last night", "Both"),
    ("Slept badly, skipped the run", "No"),
])
def test_how_it_went_is_what_the_note_says(text, starts):
    assert _said("did I sleep well this week", text).startswith(starts)


@pytest.mark.parametrize("asked", ["how have I been sleeping", "how did I sleep this week", "how am I sleeping lately?"])
def test_how_it_has_been_going_counts_every_note_that_says(asked):
    """It was "You slept badly and skipped the run", one note of three, with "Slept well" beside it unsaid."""
    said = _said(asked, "Slept badly, skipped the run", "Slept badly again, woke at 4", "Slept well after the long walk", "Oat milk")
    assert said.startswith("Mostly badly: two notes say so and one says well."), said
    assert all(line in said for line in ("skipped the run", "woke at 4", "after the long walk")) and "Oat milk" not in said, said


@pytest.mark.parametrize(("texts", "starts"), [
    (("Slept well", "Slept really well in the tent"), "Well, in both notes"),
    (("Slept badly", "Slept great"), "Mixed: one note says well and one badly."),
])
def test_the_count_says_which_way_it_went(texts, starts):
    assert _said("how have I been sleeping", *texts).startswith(starts), _said("how have I been sleeping", *texts)


def test_a_hope_is_not_how_it_went():
    assert not _said("did I sleep well", "I hope I sleep well tonight").startswith("Yes")


@pytest.mark.parametrize("question", [
    "write a message to mum and remind me to send it on friday",
    "write a text to Karen and tick off the call Karen task",
    "write to my shopping list that I need eggs",
    "write to my diary that I slept badly",
])
def test_a_draft_that_also_asks_for_something_done_keeps_its_tools(question):
    assert not drafting.is_only_written(question)


@pytest.mark.parametrize("question", ["help me write to the council about the bins", "write a toast for Sam and Jo", "write an email to Mr Osei about the shift"])
def test_a_letter_alone_needs_none(question):
    assert drafting.is_only_written(question)


def test_what_a_letter_is_for_is_not_whom_it_is_to():
    notes = _rows("Gym: Fitworks, member no 4411, 32 a month")
    assert not drafting.names_whom("write an email to cancel my gym membership")
    assert drafting.draft_notes("write an email to cancel my gym membership", notes) == notes


def test_a_dose_of_food_is_no_charge():
    assert "£2" not in _said("what do I spend on the dog", "Dog: feed her 2 pounds a time")


@pytest.mark.parametrize(("question", "text"), [
    ("did I go for a walk", "Walk with Priya on Saturday, 8 km, saw a kingfisher"),
    ("did I go for a swim", "Swim: 40 lengths, felt strong"),
    ("did I go for a run", "Running: 5k in 27:40 on Sunday, left knee sore after"),
])
def test_a_distance_under_its_name_is_one_done(question, text):
    assert _said(question, text).startswith("Yes")


def test_the_end_of_a_thing_is_said_as_its_end():
    said = _said("does the lease end before the wedding", "Lease ends 31 May 2027", "Wedding: 12 June 2027")
    assert said.startswith("Yes, the lease ends on 31 May 2027, 12 days before the wedding on 12 June 2027")


@pytest.mark.parametrize("question", ["whose birthday is next", "who has the next birthday"])
def test_the_next_birthday_is_the_nearest_with_no_model(client, question):
    from tests.test_parity_1110 import stream

    for text in ("Sam's birthday 3 March", "Jo's birthday 2 January"):
        client.post("/entries", json={"content": text})
    assert stream(client, question)["text"].startswith("Jo")


SUBSCRIPTIONS = "Subscriptions\nNetflix £10.99 a month\nSpotify £11.99 a month\nThe Economist £240 a year, cancelled in March"


def test_a_note_called_subscriptions_is_added_without_what_was_cancelled():
    """It said "nothing says that was paid yet" and priced the cancelled one; a model then listed all three."""
    said = _said("how much do I pay for subscriptions a month?", SUBSCRIPTIONS)
    assert "£22.98 a month in all" in said
    assert "240" not in said and "No note is called" not in said and "paid yet" not in said


@pytest.mark.parametrize(("line", "kept"), [
    ("Gym £30 a month, stopped it in May", False),
    ("Netflix £10.99 a month (cancelled)", False),
    ("Netflix £10.99 a month, cancelled the gym", True),
    ("Netflix £10.99 a month, a bargain", True),
])
def test_only_the_amount_that_was_given_up_is_left_out(line, kept):
    from tessellate.ai import composer_money

    assert bool(composer_money._rates_paid(line)) is kept
