"""What several notes and one note come to with no model (audit 1222): an overview is one list with the asked-for facts
first, a thing is said once, a label is not made into a sentence, and a summary holds what is open. Fixed clock."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.ai import composer_account, composer_digest_tense, composer_happened, composer_said_twice
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

NOW = dt.datetime(2026, 12, 20, 12, 0)


@pytest.fixture
def ask(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)

    def go(notes: list[tuple[str, int]], question: str, history: list | None = None) -> str:
        for text, ago in notes:
            manager.create_entry(session, text, "Notes").created_at = NOW - dt.timedelta(days=ago)
        session.commit()
        return _chat(client, question, history=history or [])["text"]

    return go


PORTUGAL = [
    ("Portugal trip: two weeks in September, Lisbon then Porto by train", 40),
    ("Portugal flights booked, seats 14A and 14B, out 9 January", 30),
    ("Portugal budget: flights 312, apartment 940, food 400", 28),
    ("Portugal: apartment in Alfama booked, 8 nights", 26),
    ("Book the Alfa Pendular from Lisbon to Porto, 60 days ahead. Portugal rail site.", 24),
    ("Hire a car in Porto for the Douro valley, Portugal, two days", 18),
    ("Portugal food to try: bacalhau, pastel de nata, vinho verde", 15),
    ("Portugal reading: The Book of Disquiet by Pessoa", 10),
]


def test_an_overview_is_one_list_not_a_run_of_you_wrote(ask):
    said = ask(PORTUGAL, "what do I know about Portugal?")
    assert said.count("You wrote “") == 0, said
    assert "They include" not in said, said
    items = [line for line in said.splitlines() if line.startswith("- ")]
    assert len(items) >= 7, said
    assert "9 January" in items[0], said
    assert ".." not in said and "to Book" not in said, said


def test_a_note_is_told_by_what_it_says_not_by_its_filing_words(ask):
    said = ask(PORTUGAL, "what do I know about Portugal?")
    assert "Alfa Pendular" in said and "“Portugal rail site”" not in said, said


def test_a_short_overview_keeps_its_paragraphs():
    lines = ["You wrote “Kyoto for four nights”.", "Your Japan budget has flights 900."]
    assert composer_account.told(lines, [], lambda _line: False) == lines


def test_the_asked_facts_lead_and_the_rows_follow_their_lines():
    lines = ["You wrote “a book to read”.", "You wrote “food to try”.", "You wrote “out 9 January”.", "You wrote “hotel booked”."]
    rows = [{"sentence": line.rstrip("."), "note_id": n} for n, line in enumerate(lines)]
    told = composer_account.told(lines, rows, lambda line: "January" in line)
    assert told == ["- “out 9 January”.", "- “hotel booked”.", "- “a book to read”.", "- “food to try”."]
    assert all(any(row["sentence"] in line for line in told) for row in rows)


@pytest.mark.parametrize(("notes", "question", "words"), [
    ([("Gate code is 4471", 3), ("The gate code is 4471.", 13)], "gate code", "4471"),
    ([("Boiler serviced on 3 October, next one due in a year", 40), ("Boiler: serviced on 3 October, next one due in a year", 39)],
     "what do I know about the boiler", "serviced on 3 October"),
    ([("Router password is blue-kite, on the sticker underneath", 3), ("Wifi: router password is blue-kite, on the sticker underneath", 40),
      ("Router: password is blue-kite", 9)], "what about the router", "blue-kite"),
])
def test_what_two_notes_both_say_is_said_once(ask, notes, question, words):
    said = ask(notes, question)
    assert said.count(words) == 1, said


def test_a_line_that_differs_is_not_a_repeat():
    lines = ["The gate code is not 4471.", "The gate code is 4471.", "Sam paid Priya.", "Priya paid Sam.", "On 3 May, ran 5 km.", "On 9 May, ran 5 km."]
    kept = list(lines)
    composer_said_twice.once([kept], [])
    assert kept == lines


def test_the_note_behind_a_dropped_line_is_still_cited():
    lines = ["You have two notes about gate code.", "You mentioned that the gate code is 4471.", "You wrote that gate code is 4471."]
    rows = [{"sentence": lines[1].rstrip("."), "note_id": 1}, {"sentence": lines[2].rstrip("."), "note_id": 2}]
    composer_said_twice.once([lines], rows)
    assert len(lines) == 2 and {r["note_id"] for r in rows if r["sentence"] in lines[1]} == {1, 2}


@pytest.mark.parametrize(("note", "question", "never"), [
    ("Notes for the trip: see [[Japan trip]] and [[Project Orion]]. Pack light.", "what do I know about the trip", "At the"),
    ("Bees: worth rereading", "tell me about bees", "has worth"),
    ("# Training log\n\nran 5 km easy, knee sore on the hill", "what is in my training log", "At the training log"),
    ("The weird note: snake case names", "what does the weird note say", "your the weird note note"),
])
def test_a_label_is_not_made_into_a_sentence(ask, note, question, never):
    assert never.lower() not in ask([(note, 3)], question).lower()


def test_a_wiki_link_in_a_quote_is_said_by_its_name(ask):
    said = ask([("# Japan trip\n\nKyoto for four nights, then Osaka.", 10), ("Japan plans: see [[Japan trip]] and [[Orion|the Orion plan]].", 8)], "what do I know about Japan?")
    assert "[[" not in said and "]]" not in said and "the Orion plan" in said, said


@pytest.mark.parametrize(("note", "question", "shown"), [
    ("Accountant: Jo Miller, jo@example.com, 020 7946 0018", "accountant email", "jo@example.com"),
    ("Accountant: Jo Miller, jo@example.com, 020 7946 0018", "accountant phone number", "020 7946 0018"),
    ("Vet: Rosa, 01632 960 983", "vet phone number", "01632 960 983"),
    ("Compound interest: A = P(1 + r/n)^(nt)", "what's the compound interest formula", "P(1 + r/n)"),
])
def test_a_value_shown_is_not_then_called_missing(ask, note, question, shown):
    said = ask([(note, 6)], question)
    assert shown in said, said
    assert not any(tail in said.lower() for tail in ("no note mentions", "nothing in these notes", "say nothing about", "none of these notes", "do not mention")), said


LAUNCH = """# Harbor launch plan

Ship the mobile app to the public on the 14th of next month. Three gates before then: crash free over 99.5, the pricing page done, and support staffed. Priya owns the pricing page.

- [x] Beta sign-off
- [x] Store listing
- [ ] Pricing page
- [ ] Support rota"""


def test_a_summary_of_one_note_holds_its_date_and_what_is_open(ask):
    said = ask([(LAUNCH, 37)], "summarise the Harbor launch plan")
    assert "14 December" in said and "next month" not in said, said
    assert "Three gates" in said, said
    assert "Still open: Pricing page and Support rota." in said and "Done: Beta sign-off and Store listing." in said, said


def test_a_name_cut_short_is_not_the_whole_note(ask):
    said = ask([("Onboarding: cut sign-up from nine fields to four", 5)], "summarise the onboarding note")
    assert "nine fields to four" in said, said


def test_a_job_to_do_is_not_what_the_month_held():
    notes = [{"content": text, "created_at": f"2026-11-{day}"} for text, day in (
        ("Book the Alfa Pendular from Lisbon to Porto, 60 days ahead", 26), ("Useful phrases for the Portugal trip: Uma bica is an espresso in Lisbon", 25),
        ("Dana agreed to move the launch to 15 January", 24), ("Flights cost $900 return", 23))]
    #: Two things that happened: one line alone is no account of a period (b16bfe44cf, audit 1222 a2).
    assert composer_happened.happened(notes, [], "in November") == "In November: Dana agreed to move the launch to 15 January; flights cost $900 return."


def test_a_one_line_job_is_quoted_not_named(ask):
    said = ask([("Water the ferns every three days", 9), ("Ferns: brown tips mean dry air", 7), ("Moved the ferns to the bathroom", 5), ("Ferns bought from the market, 12 pounds", 20)],
               "what do I know about ferns")
    assert "“Water the ferns every three days”" in said and "every three days note" not in said, said


def test_two_sentences_too_long_for_one_quote_have_one_each():
    said = composer_digest_tense._wrote("Flying out on 14 November 2026 and back on 21 November. Flights cost $420 return", 0)
    assert "“Flying out on 14 November 2026 and back on 21 November” and “Flights cost $420 return”" in said, said
    assert composer_digest_tense._wrote("Dentist, second floor. Ring twice", 0).count("“") == 1


def test_an_amount_is_asked_for_whether_or_not_a_word_names_it():
    lines = ["You wrote “a book to read”.", "You wrote “food to try”.", "You wrote “the car, €210 for two days”."]
    assert "€210" in composer_account.told(lines, [], lambda _line: False)[0]
