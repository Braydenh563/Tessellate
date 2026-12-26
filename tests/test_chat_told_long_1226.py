"""Asks told at length with no model: the sentence that holds the ask, the facts round it, and the background."""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import composer_general

TODAY = datetime.date(2026, 12, 26)

#: (what is asked, patterns the answer holds, patterns it must not)
LONG = [
    ("I think my friends have a group chat without me. Saw photos from saturday, nobody mentioned it", ["hurt", "ask"], ["your notes"]),
    ('make this sound less rude: "You still haven\'t sent the report. I need it now."', ["report", r"\btoday\b|\bby\b"], ["you still"]),
    ('Can you shorten this to one sentence? "I am writing to you today in order to let you know that, due to the fact that the hall has been double booked, we will unfortunately not be able to hold the meeting on Thursday as was previously planned."', [r"double booked", "Thursday"], ["writing to you", "previously", "unfortunately not be able"]),
    ('proofread: "Their going to announce the winners on friday, so keep you\'re fingers crossed, its been a long weight."', [r"They're", "your fingers", "long wait\\b", "Friday"], []),
    ('Rewrite this so a 9 year old would get it: "Photosynthesis is the process by which plants convert light energy into chemical energy, using carbon dioxide and water to produce glucose and oxygen."', ["sugar", "sunlight"], ["radiant", "process by which"]),
    ("write something for a card, my colleague Sam is retiring after 31 years in the accounts office and they love their allotment", ["Sam", "31 years", "accounts", "allotment"], ["I am not sure"]),
    ("short poem for my nan's 80th, she likes gardening, strong tea and beating everyone at scrabble", ["80", "garden", "tea", "(?i)scrabble"], ["For Mum"]),
    ("insta caption for a photo of my first ever sourdough, it came out a bit flat lol", ["sourdough", "(?i)flat"], ["Proof that we left the house", r"first sourdough, it came out a bit flat lol, please"]),
    ("planning a party for a 7 year old, 12 kids, 2 hours, at home, its january so probably indoors", ["cake", "0:00"], []),
    ("i want to go from couch to running 5k by easter, never really run before", ["Weeks", "doctor|GP"], []),
    ("How do I ask for a pay rise without it being awkward? Been here two years and taken on loads of extra stuff.", ["meeting", "figure"], ["Ask your notes"]),
    ("what does 'gaslighting' actually mean, people use it for everything now", ["(?i)doubt", "memory"], ["web search"]),
    ("air fryer or slow cooker? i work late and hate washing up", ["(?i)slow cooker"], ["Toss a coin"]),
    ("Phone contract at £32 a month for 24 months, or buy the phone for £450 and get a sim only deal at £10 a month?", ["£768", "£690", "£78"], []),
    ("is it better to pay off my credit card at 22% or put the money in savings at 4.5%", ["(?i)pay off the card", "22%", "emergency"], ["Price both"]),
    ("names for a black and white rescue cat, something a bit silly", ["Domino|Oreo|Humbug"], ["for a black cat"]),
    ("I've got a small north facing balcony and keep killing plants. What would actually survive out there?", ["(?i)fern", "drain"], ["notes mention"]),
    ("lets play 20 questions, ive thought of something", [r"\?", "(?i)alive|animal"], ["riddle|What am I"]),
    ("i didnt get the job. third interview this month. starting to think theres something wrong with me", ["(?i)sorry", "(?i)not"], ["your notes"]),
    ("first day at new job tomorrow and i feel sick with nerves", ["(?i)nerv"], ["your notes"]),
    ("I lost my temper with my 6 year old tonight and shouted. she cried. I feel like the worst parent", ["(?i)sorry", "(?i)repair|apolog"], ["journal"]),
    ('fix the grammar pls: "me and him was going to the shops but we seen that it were closed so we come back home"', ["we saw", "we came back"], ["seen that", "we come"]),
    ("turn this into bullet points: we need milk and eggs, someone has to ring the plumber about the leak, bins go out tuesday now not wednesday and dont forget grandads birthday card", ["- .*[Mm]ilk", "- .*plumber", "- .*[Tt]uesday", "- .*birthday card"], ["Happy birthday"]),
    ('i wrote this for my cv and it sounds flat: "I did the rota and helped new staff and sorted complaints."', ["rota", "new staff", "complaints", "- "], ["I did the rota"]),
    ("text to my landlord saying the boiler's been broken since monday, no hot water, we've got a baby, need someone today or tomorrow", ["(?i)monday", "hot water", "baby", "today or tomorrow"], []),
    ("best man toast, about 1 minute. groom is Danny, bride Priya, known him since we were 7, he once got lost on a school trip in a castle and was found eating crisps in the gift shop", ["Danny", "Priya", "crisps", "7|seven", "(?i)glass"], ["\\[partner"]),
    ("email to my boss asking to work from home on fridays. i get more done and my commute is 90 mins each way", ["Subject", "(?i)fridays", "3 hours|three hours", "month"], ["Could you please work from home"]),
    ("Invitation wording for a surprise 40th for my brother Leo, Saturday 13th March, 7pm, at The Crown, upstairs room. Please tell people not to mention it to him!", ["(?i)surprise", "Leo", "13th March", "7pm", "upstairs", "(?i)secret|don't mention|not a word"], ["Hi Leo", r"\[event\]"]),
    ("ive got 5 exams in 2 weeks and havent started. help me make a timetable, i can do about 6 hours a day", ["Exam 5", "6 hours"], []),
    ("cheap day out ideas for a rainy sunday with a teenager who thinks everything is boring", ["(?i)museum|bowling|cinema", "(?i)choose|pick"], []),
    ("should i get a cat or a dog, i live in a small flat and im out 9 hours a day", ["(?i)\\bcat\\b", "(?i)alone|hours"], ["travel"]),
    ("laptop for uni: mac or windows? doing civil engineering", ["Windows", "(?i)revit|cad"], []),
    ("gift ideas for my dad who says he doesnt want anything, under £30", ["- |1\\.", "£30"], []),
    ("what can i make with eggs, a tin of chickpeas, half an onion, spinach and some feta", ["(?i)chickpea", "(?i)shakshuka|frittata", "feta"], ["(?i)fried rice|spaghetti"]),
    ("pub quiz team names, christmas themed", ["(?i)quiz|sleigh|claus"], []),
    ("new years resolutions that arent about weight or the gym", ["- |1\\."], ["(?i)\\bgym\\b|lose weight"]),
]


@pytest.mark.parametrize(("ask", "holds", "lacks"), LONG, ids=[a[:40] for a, _, _ in LONG])
def test_asks_told_at_length(ask: str, holds: list[str], lacks: list[str]) -> None:
    made = composer_general.answer(ask, TODAY)
    assert made is not None
    for pattern in holds:
        assert re.search(pattern, made.text), f"{pattern!r} not in: {made.text}"
    for pattern in lacks:
        assert not re.search(pattern, made.text), f"{pattern!r} in: {made.text}"


@pytest.mark.parametrize("ask", [
    "what is dad's blood pressure", "what do I know about golf holes", "when did tom sprain his ankle",
    "had a good walk with the dog this morning", "planted the beans in the back bed",
])
def test_their_own_stays_theirs(ask: str) -> None:
    made = composer_general.answer(ask, TODAY)
    assert made is None or made.kind == "near", made.text
