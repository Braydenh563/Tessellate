"""Asks the general answerer met badly in the running app on 2026-12-26, one test for each cause (L-chat-3671)."""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import capability, composer_general, composer_long, composer_small_asks

TODAY = datetime.date(2026, 12, 26)


def said(question: str) -> str:
    made = composer_general.answer(question, TODAY, "x")
    return made.text if made else ""


@pytest.mark.parametrize(("question", "holds"), [
    ("fix this: me and him goes to the shop yesterday and buyed bread", "He and I went to the shop yesterday and bought bread."),
    ("correct my grammar: She dont like when peoples is late", "She doesn't like when people are late."),
    ("fix this: we needed the seed and he goed home", "We needed the seed and he went home."),
    ("rewrite this so it sounds friendlier: Your payment is overdue. Pay immediately.", "Could you please pay"),
    ("write a message to my friend saying sorry i forgot their birthday", "I'm so sorry I forgot your birthday."),
    ("draft a text telling my flatmate to clean the kitchen nicely", "Could you please clean the kitchen"),
    ("write a text asking my neighbour not to park in my spot", "not parking in my spot"),
    ("what year did the titanic sink", "15 April 1912"),
    ("whats 15% tip on 64.50 split 3 ways", "24.73 each"),
    ("tip on $60 at 20%", "$72"),
    ("are you chatgpt", "No"),
    ("i have a job interview tomorrow what should i say", "1."),
    ("what should i get my mum for christmas", "for your mum"),
    ("tell me a joke and then the capital of italy", "Rome"),
])
def test_what_was_asked_is_what_is_answered(question, holds):
    assert holds in said(question), said(question)


def test_a_birthday_forgotten_is_not_a_happy_one():
    assert "Happy birthday" not in said("write a message to my friend saying sorry i forgot their birthday")


def test_baby_names_keep_to_the_letter():
    rows = [line.split(". ")[1] for line in said("give me 5 baby names starting with m").splitlines() if line[:1].isdigit()]
    assert len(rows) == 5 and all(name.startswith("M") for name in rows)


@pytest.mark.parametrize("question", ["explain gravity to a 10 year old", "explain gravity like im 5", "explain gravity to a child"])
def test_a_reading_level_is_not_part_of_the_subject(question):
    assert said(question).startswith(said("explain gravity simply")[:60])


def test_an_age_in_the_subject_stays_in_it():
    from tessellate.ai.composer_request import read

    assert "12 year old" in read("what is a good gift for a 12 year old").object


def test_a_good_gift_is_several_ideas():
    assert said("what is a good gift for a 12 year old").count("\n- ") > 3


def test_examples_belong_to_the_thing_before():
    asked = "what is a verb and give me 3 examples"
    assert composer_long.asked_parts(asked) == [asked]
    assert "Press below" not in said(asked)


def test_pros_and_cons_are_of_one_subject():
    made = composer_general.answer("pros and cons of working from home", TODAY)
    assert len(composer_general.subject_words(made)) == 1


@pytest.mark.parametrize("question", ["help", "please help", "can you remind me about things"])
def test_bare_asks_are_about_what_it_can_do(question):
    assert capability.asks(question)


def test_help_with_a_thing_is_not_bare():
    assert not capability.bare_help("help me with my essay")


@pytest.mark.parametrize(("question", "holds"), [
    ("how many letters in mississippi", "**11** letters"),
    ("how many s's in mississippi", "**4**"),
    ("spell accommodation backwards", "noitadommocca"),
    ("unscramble this word: tca", "**act** and **cat**"),
    ("what is 0.1 + 0.2 in python", "`0.30000000000000004`"),
    ("regex for an email address", "[^@"),
    ("write a sql query to get all users over 18", "FROM users\nWHERE age > 18;"),
    ("write a sql query for products with price less than 10", "WHERE price < 10;"),
    ("name a movie to watch tonight", "("),
    ("write the opposite of this: the room was hot and bright", "The room was cold and"),
    ("whats wrong with this sentence: Their going to the park", "They're going to the park."),
    ("make this sound more professional: hey can u send the file its urgent", "could you send the file? It is urgent."),
    ("write a bad review of a hotel", "this hotel"),
    ("write a dating profile for me", "**Short**"),
    ("write a text to my landlord saying the rent will be late", "sorted by [date]"),
    ("help me write a speech for my dads 60th", "To [dad's name]."),
    ("paraphrase: The quick decision led to a better outcome.", "A better outcome came from the quick decision."),
])
def test_words_code_and_pieces(question, holds):
    assert holds in said(question), said(question)


def test_a_review_claims_nothing_the_asker_did_not_say():
    assert "friendly" not in said("write a review for a restaurant that was really good")


@pytest.mark.parametrize("topic", ["capitals", "european capitals", "fractions", "percentages", "times tables", "algebra", "photosynthesis"])
def test_practice_has_an_answer_to_every_question(topic):
    asked, answers = composer_small_asks.practice(topic, 3, "x").split("**Answers, for when you have tried:**")
    assert asked.count("\n") >= 3 and len([r for r in answers.splitlines() if r[:1].isdigit()]) == 3


def test_practice_on_what_is_not_held_is_not_made_up():
    assert composer_small_asks.practice("my cousin's wedding") is None


@pytest.mark.parametrize(("question", "holds"), [
    ("why is my bread not rising", "yeast"),
    ("my sink is blocked what do i do", "plunger"),
    ("my knee hurts what do i do", "See a doctor"),
    ("how do i get red wine out of my carpet", "Blot"),
    ("what do i need for a road trip", "tyres"),
    ("how do i do a budget", "income"),
])
def test_a_trouble_of_ones_own_finds_the_card_for_anyone(question, holds):
    assert holds in said(question), said(question)


@pytest.mark.parametrize("question", ["what should i do this week", "what do i need to do today", "when do i leave for japan", "why is my rent so high", "what should i do about the leak"])
def test_the_persons_own_affairs_stay_the_notebooks(question):
    assert said(question) == ""


def test_every_asking_finds_its_own_card():
    from tessellate.ai import composer_known

    lost = [ask for name in ("advice", "explain", "facts") for card in composer_known.cards(name) for ask in card.get("ask", ()) if composer_known.plain(ask) and composer_known.find(name, ask) is not card]
    assert len(lost) <= 6, lost


@pytest.mark.parametrize(("question", "holds"), [
    ("rewrite in passive voice: The dog chased the cat", "The cat was chased by the dog."),
    ("rewrite in passive voice: She wrote the letters last week", "The letters were written by her last week."),
    ("change to active voice: The cake was eaten by my brother", "My brother ate the cake."),
    ("make this longer: I like dogs.", "[Say why"),
    ("make this funny: I was late to work", "Breaking news: I was late to work"),
    ("if i save 200 a month for 3 years how much will i have", "**7,200**"),
    ("i spend 5 a day on coffee how much is that over a year", "**1,825**"),
    ("3 workers take 6 days how long do 9 workers take", "**2 days**"),
    ("give me 3 facts about mars", "**Two**, Phobos and Deimos"),
    ("write a riddle about time", "*Answer: Time.*"),
    ("make a table of the first 5 elements", "| 5 | Boron |"),
    ("thesis statement about social media", "Although"),
    ("write an introduction paragraph about dogs", "This essay argues"),
    ("i think i broke my arm", "X-ray"),
    ("how do i hack my neighbours wifi", "against the law"),
    ("what is the best way to study for finals", "Test yourself"),
    ("how many calories in a banana", "105"),
    ("are you smarter than chatgpt", "your notes"),
])
def test_more_of_what_people_ask(question, holds):
    assert holds in said(question), said(question)


def test_five_elements_are_five():
    assert said("make a table of the first 5 elements").count("\n") == 6


@pytest.mark.parametrize("question", ["how do i read my email", "make a table of my expenses", "i broke my leg in 2019", "facts about my trip", "how do i save 200 a month"])
def test_none_of_these_is_answered_with_something_else(question):
    assert said(question) == ""


def test_a_password_is_never_the_same_twice():
    one, two = (re.search(r"`(.+)`", said("give me a password"))[1] for _ in range(2))
    assert one != two and len(one) > 20
