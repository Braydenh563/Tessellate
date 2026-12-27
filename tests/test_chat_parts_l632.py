"""L-chat-632: one message of several asks is answered ask by ask, in order.

The owner, 2026-12-13: "can it also do multiple things like if I ask what are
my notebook statistics and can you show me the last 12 notes I wrote??".
Before: four of six two-part messages on the 1212 notebook were answered on
one part only. The split is `composer_long.asked_parts`; the route runs each
part as its own turn (`api/chat_service_parts.py`)."""

from __future__ import annotations

import pytest

from tessellate.ai.composer_long import MAX_PARTS, asked_parts
from tests import _seed_composer_1212 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

#: (message, its asks in order)
SPLIT = [
    ("what are my notebook statistics and can you show me the last 12 notes I wrote",
     ["what are my notebook statistics", "can you show me the last 12 notes I wrote"]),
    ("how many notes do I have and what did I write about Jonas", ["how many notes do I have", "what did I write about Jonas"]),
    ("show my reminders and list my goals", ["show my reminders", "list my goals"]),
    ("what is my deadlift PR? when is the cloud exam?", ["what is my deadlift PR?", "when is the cloud exam?"]),
    ("what are my notebook statistics? also show me my last 5 notes", ["what are my notebook statistics?", "show me my last 5 notes"]),
    ("when is the dentist, what is my rent and what are my goals", ["when is the dentist", "what is my rent", "what are my goals"]),
    ("when is the dentist and what is my rent", ["when is the dentist", "what is my rent"]),
    ("what are my goals, also what is in the todo", ["what are my goals", "what is in the todo"]),
    ("what is my rent then when is the dentist", ["what is my rent", "when is the dentist"]),
    ("what is my rent and then when is the dentist", ["what is my rent", "when is the dentist"]),
    ("list my goals plus show my reminders", ["list my goals", "show my reminders"]),
    ("who is Jonas and where does he climb", ["who is Jonas", "where does he climb"]),
    ("what did Raj say and what did Dana want", ["what did Raj say", "what did Dana want"]),
    ("how far did I run on 15 November and how long did it take on 28 October",
     ["how far did I run on 15 November", "how long did it take on 28 October"]),
    ("what is in my chickpea curry and how long does it simmer", ["what is in my chickpea curry", "how long does it simmer"]),
    ("tell me about Kyoto and tell me about Osaka", ["tell me about Kyoto", "tell me about Osaka"]),
    ("find my notes about sleep and count my running notes", ["find my notes about sleep", "count my running notes"]),
    ("summarise my cloud notes and list my books", ["summarise my cloud notes", "list my books"]),
    ("what database did we pick; when does the launch move to", ["what database did we pick", "when does the launch move to"]),
    ("Is the dentist on Friday? Is rent going up?", ["Is the dentist on Friday?", "Is rent going up?"]),
    ("what did I eat out in October? and what about groceries in November?",
     ["what did I eat out in October?", "what about groceries in November?"]),
    ("give me my stats and show the last 3 notes", ["give me my stats", "show the last 3 notes"]),
    ("which books do I want to read and what does Deep Work say", ["which books do I want to read", "what does Deep Work say"]),
    ("what are my voice memo ideas, what is serverless and when is the exam",
     ["what are my voice memo ideas", "what is serverless", "when is the exam"]),
    ("how many notes are tagged gym and how many are tagged running",
     ["how many notes are tagged gym", "how many are tagged running"]),
    ("where am I staying in Japan and when are the flights", ["where am I staying in Japan", "when are the flights"]),
    ("what's my rent and what's my eating out budget", ["what's my rent", "what's my eating out budget"]),
    ("do I have notes about Berlin and are there any about Tokyo", ["do I have notes about Berlin", "are there any about Tokyo"]),
    ("I want to know my rent and I want to know my goals", ["I want to know my rent", "I want to know my goals"]),
    ("what is IaaS? what is PaaS? what is SaaS?", ["what is IaaS?", "what is PaaS?", "what is SaaS?"]),
    ("show my tags and list my categories", ["show my tags", "list my categories"]),
    ("what did I decide about the database and who has to fix the login bug",
     ["what did I decide about the database", "who has to fix the login bug"]),
]

#: One ask each, "and" and all.
WHOLE = [
    "salt and pepper",
    "what are the pros and cons of serverless",
    "compare the October and November budgets",
    "what did Raj and Dana say",
    "show and tell",
    "find notes tagged gym and running",
    "how do I add and remove tags",
    "what's the difference between IaaS and PaaS",
    "tell me about rock and roll",
    "list my notes and their tags",
    "when is the dentist and how?",
    "how long do I bake the focaccia and how hot",
    "when did I plant the garlic and how deep?",
    "what is my rent and what was it before",
    "notes about cats and dogs",
    "what did I write about Tokyo and Kyoto",
    "Raj and Dana",
    "show me notes about work and travel",
    "what are my squat and bench maxes",
    "groceries and eating out in November",
    "how many notes about books and habits",
    "Atomic Habits and Deep Work",
    "what is in the onion and garlic step",
    "compare rent in October and what it is in January",
    "how many notes do I have",
    "show me the last 12 notes I wrote",
    #: A piece with no ask word of its own says how to answer the one before (L-chat-629: the run table's columns).
    "what runs have I done? date distance and time",
]


@pytest.mark.parametrize(("message", "parts"), SPLIT, ids=[m for m, _ in SPLIT])
def test_a_message_of_several_asks_is_split_in_order(message, parts):
    assert asked_parts(message) == parts


@pytest.mark.parametrize("message", WHOLE)
def test_one_ask_with_and_stays_whole(message):
    assert asked_parts(message) == [message]


def test_more_asks_than_answered_are_bounded():
    assert MAX_PARTS == 5
    assert len(asked_parts("what is IaaS? what is PaaS? what is SaaS? when is the exam? who is Jonas? what is my rent?")) == 6


@pytest.fixture
def ask(client, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    base.seed_reminders(session)
    return lambda q: _chat(client, q)


def _in_order(text: str, *wanted: str) -> None:
    at = -1
    for word in wanted:
        found = text.find(word, at + 1)
        assert found > at, (word, text)
        at = found


def test_the_owners_example_answers_both_parts_in_order(ask):
    said = ask("what are my notebook statistics and can you show me the last 12 notes I wrote")
    text = said["text"]
    _in_order(text, "**What are my notebook statistics?**", "You have 36 notes", "**Can you show me the last 12 notes I wrote?**", "Your twelve newest notes")
    assert text.count("#/notes/") >= 12, text
    # One reply: one done. The first part's sources stream at once (L-chat-634),
    # so the last meta is the merged one and holds every note the first did.
    assert len(said["done"]) == 1 and len(said["meta"]) == 2
    first, merged = ({r.get("id") for r in m.get("raw_results") or []} for m in said["meta"])
    assert first <= merged, (first, merged)


@pytest.mark.parametrize(("message", "wanted"), [
    ("how many notes do I have and what did I write about Jonas", ["You have 36 notes", "Northside gym"]),
    ("when is the dentist and what is my rent", ["18 December", "$1,800"]),
    ("what is my deadlift PR? when is the cloud exam?", ["110kg", "24 November"]),
    ("show my reminders and list my goals", ["Book car service", "Goals for this year"]),
    ("what are my goals, also what is in the todo", ["Goals for this year", "Renew passport"]),
    ("what is my rent then when is the dentist", ["$1,800", "18 December"]),
])
def test_each_part_is_answered_as_if_asked_alone(ask, message, wanted):
    text = ask(message)["text"]
    _in_order(text, *wanted)
    assert text.count("**") >= 4, text


def test_each_part_says_what_it_says_alone(ask):
    alone = [ask(q)["text"].strip() for q in ("how many notes do I have", "what did I write about Jonas")]
    both = ask("how many notes do I have and what did I write about Jonas")["text"]
    for text in alone:
        assert text in both, (text, both)


def test_a_multi_part_reply_stays_in_chat_and_cites_every_part(ask):
    said = ask("what did I write about Jonas and what is my rent")
    assert "navigate" not in said
    cited = {row["note_id"] for e in said.get("grounding", []) for row in e["sentences"]}
    assert len(said.get("grounding", [])) == 1 and len(cited) >= 2, cited
    assert said["why"][0]["lines"][0]["text"] == "Read the message as 2 asks, answered one by one."


@pytest.mark.parametrize("message", ["what did Raj and Dana say", "compare the October and November budgets", "salt and pepper"])
def test_one_ask_is_one_answer(ask, message):
    assert "**" + message[:1].upper() + message[1:] + "?**" not in ask(message)["text"]


def test_a_rent_rise_still_to_come_is_named_after_the_rent_that_holds_today(ask):
    """The clock stands on 12 December: January's figure is not the rent yet."""
    said = ask("what is my rent")
    _in_order(said["text"], "**$1,800 a month**", "From January it is **$1,950**")
    cited = {row["note_id"] for event in said["grounding"] for row in event["sentences"]}
    assert len(cited) == 2, cited


@pytest.mark.parametrize("question", ["what will my rent be in January", "what is my new rent"])
def test_a_question_about_the_coming_rent_leads_with_it(ask, question):
    text = ask(question)["text"]
    assert text.index("$1,950") < (text.find("$1,800") if "$1,800" in text else len(text)), text


def test_once_the_month_comes_the_new_rent_leads(ask, monkeypatch):
    pin_clock(monkeypatch, base.NOW.replace(year=2027, month=1))
    _in_order(ask("what is my rent")["text"], "**$1,950**", "Rent is $1,800")
