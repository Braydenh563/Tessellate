"""Code asked about with no "write me", and everyday troubles told as statements, answered with no model."""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import composer_general

TODAY = datetime.date(2026, 12, 26)

CODE = [
    ("python how do i flatten a list of lists", r"for .* in .* for .* in|chain"),
    ("in js i need to remove duplicates from an array", r"new Set"),
    ("sql find duplicate emails in a users table", r"(?is)group by\s+email.*having\s+count"),
    ("bash, how much space is each folder using", r"\bdu\b"),
    ("excel remove extra spaces from a cell", r"TRIM\("),
    ("regex for a uk phone number", r"\\d|\[0-9\]"),
    ("git how do i see what changed in the last commit", r"git (show|diff HEAD~1|log -p)"),
    ("css i can't get this div to sit in the middle of the page", r"(?s)flex|grid|margin: ?0 auto"),
    ("python check if a file exists before i open it", r"exists|is_file|FileNotFoundError"),
    ("javascript how to wait 2 seconds before running something", r"setTimeout[\s\S]*2000"),
    ("sql second highest salary in the employees table", r"(?i)limit 1 offset 1|max\("),
    ("linux kill whatever is using port 8080", r"8080"),
    ("vlookup is returning the wrong row", r"FALSE|0\)"),
    ("python dictionary sort by value highest first", r"sorted\([\s\S]*reverse=True"),
    ("why do i get TypeError: 'NoneType' object is not subscriptable", r"None"),
    ("git says you are in detached HEAD state what does that mean", r"git (switch|checkout)"),
    ("my excel formula shows #REF! all of a sudden", r"(?i)delet"),
    ("browser console says blocked by CORS policy, help", r"Access-Control-Allow-Origin"),
    ("i have a merge conflict in git, how do i sort it", r"<<<<<<<"),
    ("python read a json file into a dictionary", r"json\.load"),
    ("js fetch some json from an api and log it", r"(?s)fetch\(.*\.json\(\)"),
    ("need to rename all the .jpeg files to .jpg in bash", r"(?s)\.jpeg.*\.jpg|jpeg.*jpg"),
    ("excel how do i make a drop down list in a cell", r"(?i)data validation"),
    ("sql update the price of one product in the products table", r"(?is)update\s+products\s+set.*where"),
    ("python why does my list change when i copy it", r"\.copy\(\)|list\(|\[:\]"),
    ("how do i get rid of a file i accidentally committed to git but keep it on my computer", r"git rm --cached"),
    ("css how to make text cut off with three dots", r"text-overflow: ellipsis"),
    ("js sum all the numbers in an array", r"reduce"),
    ("bash search every file in this folder for the word invoice", r"grep -r[\s\S]*invoice"),
    ("google sheets count how many times each name appears in column A", r"COUNTIF"),
]

KNOW = [
    ("my washing machine is full of water and wont drain", r"(?i)filter|drain hose"),
    ("kettle is covered in limescale, how do i get it off", r"(?i)vinegar|citric"),
    ("the toilet keeps running after i flush it", r"(?i)cistern|float|flapper"),
    ("boiler pressure has dropped to zero and no hot water", r"(?i)filling loop|top up|pressure"),
    ("theres condensation all over the inside of my windows every morning", r"(?i)ventilat|extractor"),
    ("my laptop is really slow lately, anything i can do", r"(?i)start ?up|space|restart"),
    ("my phone got wet and now it wont charge", r"(?i)switch it off|dry"),
    ("i keep waking up at 3am and cant get back to sleep", r"(?i)get up|same time|screen|caffeine"),
    ("ive got a nosebleed that wont stop", r"(?i)pinch"),
    ("my child has a temperature of 39", r"(?i)111|doctor|fluids"),
    ("twisted my ankle on the stairs and its swelling up", r"(?i)ice|rest"),
    ("been stung by a wasp and its really swollen", r"(?i)999|cold|antihistamine"),
    ("car tyre pressure light has come on", r"(?i)pressure"),
    ("the engine temperature gauge is going into the red", r"(?i)pull over|stop|coolant"),
    ("battery light came on while i was driving", r"(?i)alternator|charging"),
    ("my sauce has split, can i rescue it", r"(?i)whisk|water|egg yolk"),
    ("cake sank in the middle, what went wrong", r"(?i)underbaked|oven door|too much|raising"),
    ("rice always comes out mushy", r"(?i)water"),
    ("my bread dough is not rising", r"(?i)yeast"),
    ("how long does cooked chicken keep in the fridge", r"(?i)3|4|days"),
    ("why do we get hiccups", r"(?i)diaphragm"),
    ("why is the sea salty", r"(?i)rock|river"),
    ("how does a vaccine actually work", r"(?i)immune|antibod"),
    ("why does the moon change shape", r"(?i)sunlit|sun"),
    ("what is the difference between a debit card and a credit card", r"(?i)borrow"),
    ("my energy bills are really high this winter, any ideas", r"(?i)thermostat|draught|insulat"),
    ("moths keep eating my jumpers", r"(?i)freez|wash"),
    ("the smoke alarm keeps chirping every minute", r"(?i)battery"),
    ("my door is sticking and hard to close", r"(?i)plane|hinge|sand"),
    ("someone has used my bank card without me knowing", r"(?i)bank|freeze"),
]

#: What only their notes can say, or another subject altogether: never a card, never code.
NOT_MINE = [
    "when did raj last do the boiler", "what did i write about the car", "my friend cheated at chess",
    "did i note how much the boiler service cost", "what did sam say about the wifi", "where did i put the car keys note",
    "what was the python idea i wrote down", "show me my notes on sql", "when did we last bleed the radiators",
    "i told mum i would fix the leaking tap", "what is on my list for the garden", "tom burnt the dinner again and we laughed",
    "my sister has a new car and i am jealous", "we had rice and curry at jo's last night", "add clean the oven to my tasks",
    "remind me to descale the kettle on friday", "how much did i pay for the washing machine", "who did i lend the drill to",
    "what did the doctor say about my ankle", "i wrote something about moths, find it", "when is my mot due",
    "did the plumber come about the toilet", "our trip to the sea was lovely", "my boss keeps changing the deadline",
    "i saw a wasp in the garden today", "the meeting about the git migration went well", "i am reading a book about vaccines",
    "what was the name of the excel course i booked", "list everything about my phone", "how did the cake i made last week turn out",
]


def _said(ask: str) -> str:
    made = composer_general.answer(ask, TODAY)
    return "" if made is None or made.kind == "near" else made.text


@pytest.mark.parametrize("ask,must", CODE)
def test_code(ask, must):
    assert re.search(must, _said(ask)), _said(ask)[:300]


@pytest.mark.parametrize("ask,must", KNOW)
def test_knowledge(ask, must):
    assert re.search(must, _said(ask)), _said(ask)[:300]


@pytest.mark.parametrize("ask", NOT_MINE)
def test_their_own_is_left_alone(ask):
    made = composer_general.answer(ask, TODAY)
    assert made is None or made.kind in ("near", "cannot", "feeling", "social"), made.text[:200]
