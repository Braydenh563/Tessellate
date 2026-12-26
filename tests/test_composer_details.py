"""Writing that holds every detail the ask gave: who, how old, how long, when, how much and on what terms."""

import datetime
import re

import pytest

from tessellate.ai import composer_general

TODAY = datetime.date(2026, 12, 26)


def said(ask: str) -> str:
    made = composer_general.answer(ask, TODAY, "t")
    assert made is not None, ask
    return made.text


@pytest.mark.parametrize("ask,held", [
    ("write me an invitation for a bbq at our place saturday 14th from 3pm, bring your own drinks", ["bbq", "our place", "Saturday 14th", "3pm", "bring your own drinks"]),
    ("can you do an invite for a party at my house on friday 3rd at 7pm, no presents please", ["party", "my house", "Friday 3rd", "7pm", "no presents"]),
    ("invitation to a housewarming at our flat sunday from 2pm, bring a plate", ["housewarming", "our flat", "Sunday", "2pm", "bring a plate"]),
    ("need a birthday message for my grandad who's turning 80, warm but not soppy", ["Grandad", "80"]),
    ("write a birthday card message for my friend Jo who is turning 30", ["Jo", "30"]),
    ("something to write in my auntie's 60th birthday card", ["Auntie", "60"]),
    ("I have to give a two minute toast at my sister Priya's wedding, can you write it", ["Priya", "sister", "wedding"]),
    ("write a speech for my brother Tom's wedding", ["Tom", "brother"]),
    ("write a eulogy opening for my nan, she made the best scones", ["nan", "best scones"]),
    ("help me start a eulogy for my grandpa who taught me to fish", ["grandpa", "taught me to fish"]),
    ("speech to say goodbye to a coworker whos retiring after 30 years", ["30 years", "retire"]),
    ("write a retirement speech for Denise, who has been with us 22 years", ["Denise", "22 years"]),
    ("a polite email chasing an invoice thats 3 weeks overdue", ["invoice", "3 weeks overdue"]),
    ("email to a client about invoice 204 for £450 which is 10 days late", ["204", "£450", "10 days"]),
    ("ask my dentist by email to move my cleaning to the following week, keep it short", ["cleaning", "following week"]),
    ("email the vet to move our check-up to next friday", ["check-up", "next Friday"]),
    ("rsvp no to a colleagues bbq but warmly", ["bbq", "can't"]),
    ("decline Sam's dinner invite on saturday nicely", ["Sam", "dinner", "Saturday"]),
    ("wedding rsvp card wording for guests to fill in", ["Name", "attend", "Dietary", "reply by"]),
    ("draft a for sale post for an old sofa, 3 seater grey, 60 quid, collect only", ["sofa", "3 seater", "grey", "£60", "ollect"]),
    ("write an ad to sell my kids bike, red, £25, cash only", ["bike", "red", "£25", "ash only"]),
    ("write me a selling ad for my old desk, oak, £40, pick up only", ["desk", "oak", "£40", "pick up only"]),
    ("a reference for a lodger whos been lovely, two years, always paid on time", ["lodger", "two years", "paid on time", "lovely"]),
    ("write a reference for my babysitter Ella, 3 years, always reliable", ["Ella", "3 years", "reliable"]),
])
def test_every_detail_is_in(ask, held):
    text = said(ask)
    for piece in held:
        assert piece.lower() in text.lower(), (piece, text)


def test_toast_is_about_two_minutes():
    assert 200 <= len(said("I have to give a two minute toast at my sister Priya's wedding, can you write it").split("\n\n*")[0].split()) <= 320


@pytest.mark.parametrize("ask,word", [
    ("Help me come up with a slogan for a small bakery called Crumb & Co.", "Crumb"),
    ("taglines for my coffee cart called Bean There", "Bean There"),
    ("slogan ideas for a flower shop named Petal Post", "Petal Post"),
    ("name ideas for a small dog walking business", "Paw"),
    ("what could I call my window cleaning company", "Window"),
    ("suggest names for a mobile bike repair business", "Bike"),
])
def test_business_words_are_its_own(ask, word):
    text = said(ask)
    assert word in text and len(re.findall(r"(?m)^\d+\. ", text)) >= 5


@pytest.mark.parametrize("ask,n", [
    ("give me 10 ideas for team building that arent cringe", 10),
    ("Give me 5 ideas for a team building afternoon that shy people won't hate.", 5),
    ("six team building activities please, nothing embarrassing", 6),
    ("ideas for a team away day, 4 of them", 4),
    ("can you list 3 team bonding ideas for introverts", 3),
])
def test_team_ideas_by_number(ask, n):
    assert len(re.findall(r"(?m)^\d+\. ", said(ask))) == n


@pytest.mark.parametrize("ask", ["4 line poem about the sea at night", "a four line poem on the ocean after dark"])
def test_sea_at_night(ask):
    text = said(ask)
    lines = [x for x in text.split("\n") if x.strip() and not x.startswith("#")]
    assert len(lines) == 4 and re.search(r"(?i)night|moon|dark|star", text) and re.search(r"(?i)sea|tide|wave|shore", text)


@pytest.mark.parametrize("ask,held", [
    ("talk like a pirate and tell me to drink more water", "water"),
    ("in pirate speak, remind everyone to wash their hands", "wash"),
    ("say get some sleep like a pirate", "sleep"),
])
def test_pirate(ask, held):
    text = said(ask)
    assert re.search(r"(?i)arr|matey|ahoy|ye\b", text) and held in text


@pytest.mark.parametrize("ask", ["make up a word and tell me what it means", "invent a new word for me", "can you coin a word and define it"])
def test_made_up_word(ask):
    assert re.search(r"(?i)\*\*\w+\*\*.*\n?.*", said(ask)) and re.search(r"(?i)made[- ]up|I made|mean", said(ask))


@pytest.mark.parametrize("ask,n", [
    ("Give me three flashcards about the French Revolution.", 3),
    ("make me 3 flash cards on photosynthesis", 3),
    ("2 flashcards about the Roman Empire please", 2),
])
def test_flashcards(ask, n):
    text = said(ask)
    assert len(re.findall(r"\*\*Q:?\*\*", text)) == n and len(re.findall(r"\*\*A:?\*\*", text)) == n


@pytest.mark.parametrize("ask,where", [
    ("Can you quiz me on the capitals of Europe? One question at a time.", "Europe"),
    ("quiz me on African capitals, one at a time", "Africa"),
    ("test me on capital cities in asia one by one", "Asia"),
])
def test_capital_quiz_asks_one(ask, where):
    text = said(ask)
    assert text.count("capital of") == 1 and "Answer:" in text


@pytest.mark.parametrize("ask", [
    "rewrite my note about the garden", "what did I write about the bbq", "who is coming to the bbq", "quiz me on my notes", "make flashcards from my notes",
    "when is my dentist appointment", "say sorry I forgot my friend's birthday in a message", "write a birthday poem for my nan", "thank you message for the birthday wishes", "did I send the invoice", "what did I say about the team building day", "find the reference I wrote for the lodger",
])
def test_the_notebooks_own_is_not_taken(ask):
    from tessellate.ai import composer_pieces

    assert composer_pieces.answer(composer_general.read(ask, "t"), TODAY) is None
