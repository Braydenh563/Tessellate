"""Rewording text the person gives: person, voice, spelling, tone, reading level, notes, a tweet, confused words."""

import datetime
import re

import pytest

from tessellate.ai import composer_general

TODAY = datetime.date(2026, 12, 26)


def said(ask: str) -> str:
    made = composer_general.answer(ask, TODAY, "t")
    assert made is not None, ask
    return made.text


GARDEN = "I love my garden and I water it every evening"


@pytest.mark.parametrize("ask", ["rewrite in third person: ", "put this into the third person: ", "change to third person: ", "can you make this third person: "])
def test_third_person(ask):
    text = said(ask + GARDEN)
    assert "They love their garden and they water it every evening." in text
    assert "he" in text and "she" in text  # offered


@pytest.mark.parametrize("ask,given,want", [
    ("rewrite in third person using she: ", "I am tired but I have finished my work.", "She is tired but she has finished her work."),
    ("make this third person with he: ", "I was late because I missed my bus.", "He was late because he missed his bus."),
    ("rewrite in second person: ", "I am sure my plan works.", "You are sure your plan works."),
    ("rewrite in first person: ", "She walks her dog before she has breakfast.", "I walk my dog before I have breakfast."),
    ("change to the future tense: ", "I walk to work.", "I will walk to work."),
    ("rewrite in the present tense: ", "I walked to the shop and bought bread.", "I walk to the shop and buy bread."),
    ("make this passive: ", "The dog chased the cat.", "The cat was chased by the dog."),
    ("change to passive voice: ", "Sam writes the report.", "The report is written by Sam."),
    ("rewrite in the active voice: ", "The window was broken by the boys.", "The boys broke the window."),
])
def test_person_tense_voice(ask, given, want):
    assert want in said(ask + given)


@pytest.mark.parametrize("ask,given,want", [
    ("change to british english: ", "my favorite color is gray", "My favourite colour is grey."),
    ("convert to UK spelling: ", "We organized the theater program at the center.", "We organised the theatre programme at the centre."),
    ("make this american english: ", "I realised the neighbour's colour was grey.", "I realized the neighbor's color was gray."),
    ("use US spelling: ", "The jewellery catalogue is in the travelling case.", "The jewelry catalog is in the traveling case."),
])
def test_spelling_variants(ask, given, want):
    assert want in said(ask + given)


@pytest.mark.parametrize("ask", ["make this sound excited: ", "make it more enthusiastic: ", "rewrite this to sound thrilled: ", "can you make this more upbeat: "])
def test_excited(ask):
    text = said(ask + "the new cafe opens monday")
    assert "!" in text and "new cafe" in text and "Monday" in text


@pytest.mark.parametrize("ask,given,want", [
    ("make this sound more confident: ", "I think maybe I could possibly be a good fit for this job, if you want.", "I would be a good fit for this job."),
    ("make it sound more assertive: ", "I just feel like we should probably hire Ana.", "We should hire Ana."),
    ("less hesitant please: ", "Sorry, but I was wondering if you could possibly send the file?", "Please send the file."),
])
def test_confident(ask, given, want):
    assert want in said(ask + given)


PHOTO = "Photosynthesis is the process by which chlorophyll-containing organisms convert light energy into chemical energy."


@pytest.mark.parametrize("ask", ["simplify for a child of 8: ", "explain this to a 7 year old: ", "make this easy for a 10 year old: ", "put this in words a kid would understand: "])
def test_for_a_child(ask):
    text = said(ask + PHOTO).split("\n\n")[0]
    assert "convert" not in text and "organisms" not in text and "process" not in text
    assert "living things" in text and "change" in text
    assert len(re.findall(r"[.]", text)) >= 2  # split


@pytest.mark.parametrize("ask", ["Turn these notes into a proper paragraph: ", "write these notes up as a paragraph: ", "make a paragraph out of these: ", "turn this into prose: "])
def test_notes_to_paragraph(ask):
    text = said(ask + "moved flat in may / new area quieter / commute longer / garden is great").split("\n\n")[0]
    for piece in ("oved flat in May", "quieter", "commute", "garden is great"):
        assert piece in text
    assert "/" not in text and "\n-" not in text and text.count(".") >= 3


LONG = ("We are so happy to announce that after many months of hard work our little bakery is finally opening its doors this Saturday at 9am, "
        "and we would love to see every single one of you there for free samples, coffee and a chat with the team who made it happen. Please bring your friends and family along too. "
        "We have been baking since dawn for weeks and weeks to get everything exactly right for you all.")


@pytest.mark.parametrize("ask", ["can you turn this into a tweet, under 280: ", "make this a tweet: ", "shorten this to fit in a tweet: ", "cut this down to under 200 characters: "])
def test_tweet_uses_the_text(ask):
    text = said(ask + LONG)
    tweet = text.split("\n\n")[0]
    limit = 200 if "200" in ask else 280
    assert len(tweet) <= limit and "bakery" in tweet and "[your topic]" not in text


@pytest.mark.parametrize("ask", ["proofread: ", "fix the grammar: ", "check this for mistakes: ", "correct the spelling: "])
def test_confused_words(ask):
    text = said(ask + "your going to loose you keys if you leave them over their untill then, its to late and I would of effected it more then you")
    assert "You're going to lose your keys if you leave them over there until then, it's too late and I would have affected it more than you." in text
    for word in ("lose", "there", "until", "too", "affected", "than"):
        assert f"“{word}”" in text


@pytest.mark.parametrize("given,want", [
    ("The medicine had a strange affect on me.", "a strange effect on me"),
    ("Your welcome to come if its not to far.", "You're welcome to come if it's not too far."),
    ("I want too go their tomorrow.", "I want to go there tomorrow."),
    ("The dog wagged it's tail.", "wagged its tail"),
    ("We paid are bill before are meal.", "paid our bill before our meal"),
])
def test_more_confusions(given, want):
    assert want in said("proofread: " + given)


@pytest.mark.parametrize("given", ["Their house is bigger than ours.", "The effect was huge.", "I would like to go to the shop.", "The knot came loose.", "It's too late."])
def test_right_words_are_left(given):
    assert "What changed" not in said("proofread: " + given)


@pytest.mark.parametrize("ask", ["rewrite my note about the garden", "what did I write about the bbq", "who is coming to the bbq", "make my note about the cafe sound excited", "what tense is my essay note in"])
def test_the_notebooks_own_is_not_taken(ask):
    made = composer_general.answer(ask, TODAY, "t")
    assert made is None or made.kind not in ("reword", "draft")
