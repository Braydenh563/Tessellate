"""A request told in passing, with its facts around it, is answered with those facts in it (L-chat-8402).

Asks are written here, not taken from the fixture sets. What is a journal entry or a question about the notes stays so.
"""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import composer_general, composer_reference

TODAY = datetime.date(2026, 12, 26)


def said(ask: str) -> str:
    made = composer_general.answer(ask, TODAY, "x")
    return made.text if made else ""


WRITTEN = [
    ("complaint email to my broadband company, they charged me twice in november", ["complaint", "charged me twice"], ["[the problem"]),
    ("im selling a mountain bike, 26 inch, blue, small dent, £85. write me the listing", ["£85", "26 inch", "dent"], ["[price"]),
    ("message the group chat that practice has moved to 6pm tuesday and bring your boots", ["6pm Tuesday", "Please bring your boots"], ["[what you need"]),
    ("how do i say sorry to a friend i forgot to ring on her birthday without it sounding rubbish. draft it", ["forgot to ring"], ["rubbish"]),
    ("something to write in a sympathy card, my neighbour lost her husband", ["sorry"], []),
    ("i need a toast for my sisters 40th, she once drove a van into a pond", ["pond"], []),
    ("write an email to my landlord, the boiler broke on friday and he hasnt replied to two messages", ["Subject:** The boiler broke on Friday", "you haven't replied"], ["[subject]"]),
    ("write a birthday message for my nan, she loves gardening", ["plenty of gardening"], ["[their"]),
    ("write a wedding speech for my brother, he once ate a whole wheel of cheese", ["wheel of cheese"], ["[A short true story"]),
    ("what do i get a dad who says he doesnt want anything, budget about 25", ["25"], []),
]


@pytest.mark.parametrize("ask,holds,lacks", WRITTEN, ids=[a[0][:30] for a in WRITTEN])
def test_the_facts_told_are_in_the_piece(ask, holds, lacks):
    text = said(ask)
    assert text
    assert not [h for h in holds if h.lower() not in text.lower()], text
    assert not [x for x in lacks if x.lower() in text.lower()], text


REWORDED = [
    ("put this in a table: monday judo 4pm, tuesday nothing, wednesday choir 5.30", ["| Monday | Judo | 4pm |", "| Tuesday | Nothing |  |"]),
    ("put this in a table: rent £900, food £250, bus £80", ["| Item | Cost |", "| Food | £250 |"]),
    ("turn this into bullet points: for the picnic we need rolls and crisps, also a rug, and dont forget the bin bags", ["**Picnic**", "- Rolls\n- Crisps\n- Rug\n- Bin bags"]),
    ("turn this into bullet points: we need soap, rice and salt, then call the vet, and book the van", ["- Rice\n- Salt\n- Call the vet\n- Book the van"]),
    ("shorten this: I am not going to be able to make it to the meeting that is scheduled for tomorrow morning.", ["I can't make tomorrow morning's meeting."]),
    ("fix the spelling: i recieved it on wensday in febuary", ["received", "Wednesday", "February"]),
    ("is this right - 'me and her has went to the park' how should it be", ["She and I went to the park."]),
    ("make this sound less rude: 'you still havent paid me. pay me today.'", ["Could you please pay me today?"]),
    ("put these in alphabetical order and number them: rice, oats, beans", ["1. beans\n2. oats\n3. rice"]),
    ("can you make this more professional: chuffed to bits i passed my first aid course, been a mad few weeks", ["delighted to say that I passed", "It has been a busy few weeks"]),
]


@pytest.mark.parametrize("ask,holds", REWORDED, ids=[a[0][:40] for a in REWORDED])
def test_a_given_text_is_set_out_as_asked(ask, holds):
    text = said(ask)
    assert not [h for h in holds if h.lower() not in text.lower()], text
    assert "already plain" not in text


def test_a_choice_is_weighed_on_the_reason_given():
    assert said("should i learn italian or german first, we go to italy every summer").startswith("Italian.")
    assert said("should i learn spanish or french if i mostly travel to south america").startswith("Spanish.")
    hours = said("help me decide, stay in my flat with the rent going up or move out and commute 30 mins more each way")
    assert "60 minutes a day" in hours and "5 hours a week" in hours
    assert "| Dogs | Cats |" in said("should i get a dog or a cat, i live in a flat")


def test_a_dish_uses_what_there_is_and_needs_nothing_missing():
    assert said("ive got eggs, half a cabbage, some old potatoes and cheese. what can i make").startswith("Bubble and squeak uses all of it.")
    pasta = said("what can i make with carrots, onions, pasta and a tin of tomatoes")
    assert pasta.startswith("Minestrone") and "beef" not in pasta.lower()


@pytest.mark.parametrize("ask,holds", [
    ("honestly had the worst day, got shouted at by my boss. not asking for advice", "sorry|horrible"),
    ("guess what, i finally cleared out the shed", "well done|brilliant"),
    ("do you ever get tired of people asking you stuff", "never|no, and"),
    ("rainy sunday with a 4 and a 7 year old, ideas that dont involve screens", "den"),
])
def test_what_is_told_is_met_as_a_person_would(ask, holds):
    assert any(h in said(ask).lower() for h in holds.split("|")), said(ask)


@pytest.mark.parametrize("ask", [
    "when was my worst day", "did i have a bad week in october", "what did i write about the group chat",
    "went to the gym today, they charged me twice", "sold the bike for £30 on saturday", "what ideas did i have on saturday",
])
def test_the_notebooks_own_stay_the_notebooks(ask):
    made = composer_general.answer(ask, TODAY, "x")
    assert made is None or made.kind not in ("draft", "feeling"), made.text


def test_a_citys_days_are_filled_with_its_own_sights():
    york = said("2 days in york in february, what should we do")
    assert "York Minster" in york and "Travel in" not in york and "dark early" in york
    assert "Belem" in said("things to do in lisbon")
    assert "Topic 6" in said("ive got an exam in 3 weeks and 6 topics, make me a revision plan")


def test_a_two_line_note_is_enough_to_quiz_on():
    from tessellate.ai import study

    deck = study.cards("# Biology\n\nPhotosynthesis happens in the chloroplast. Light reactions make ATP and NADPH.", facts=True)
    assert [c.a for c in deck] == ["chloroplast", "NADPH"]
    #: A decimal is one value: "1.2 bar" was blanked as "____.2 bar".
    assert "1.2" in [c.a for c in study.cards("# Boiler\n\nServiced on 3 March 2026 by Raj. Pressure should sit at 1.2 bar.", facts=True)]
    assert study.cards("# Day\n\nFelt good today. Walked in the park. Went home by the river.", facts=True) == []


def test_where_a_word_comes_from_is_the_words_history():
    assert "sal, salt" in said("where does the word salary come from, something about salt?")
    assert "Earl of Sandwich" in said("why is it called a sandwich")
    assert "don't hold the history of “blorptastic”" in said("where does the word blorptastic come from")
    assert "seabirds" in said("where do penguins come from")


def test_a_plan_is_filled_with_what_is_known_of_the_thing():
    surprise = said("plan a surprise for our 10th anniversary that doesnt cost loads")
    assert "first date" in surprise and "Write one sentence" not in surprise and "Our 10th" not in surprise
    assert "chords" in said("plan to learn guitar") and "timer" in said("make me a plan to declutter the garage")
    #: Painting a shed is not keeping the tools in it.
    assert "oil" not in said("make a plan to paint the shed")


def test_a_trouble_with_two_halves_gets_both():
    sink = said("sink is draining really slowly and it smells a bit, i dont have a plunger. and should i avoid mixing anything")
    assert "U-bend" in sink and "bleach with vinegar" in sink
    assert "class" in said("feeling a bit lonely since moving here, havent really made any friends yet and its been like 4 months")


def test_git_is_no_slip_for_gift(session):
    from tessellate.api import typed_line

    asked = "write me a git command to undo changes to one file"
    assert typed_line.read(asked, session).line == asked
    assert typed_line.read("3/4 cup to ml", session).line == "3/4 cup to ml"


def test_a_hello_with_a_question_gets_both(session):
    from tessellate.ai import composer_smalltalk

    for asked, hello in (("morning! how are you", "Morning. "), ("hey, how are you", "Hey. "), ("good evening, how are you?", "Good evening. ")):
        assert composer_smalltalk.social(asked).startswith(hello)


def test_the_days_of_their_week_are_theirs():
    from tessellate.ai import composer_general

    assert composer_general.answer("help me plan my week", TODAY, "") is None and "Sunday" in said("how do i plan my week")


def test_a_part_of_a_measure_is_converted():
    for asked, held in (("what is 3/4 cup in ml", "177"), ("how many ml in 3/4 cup", "177"), ("half a cup in ml", "118"), ("1 1/2 cups in ml", "355"), ("what's half a mile in metres", "804.67"),
                        ("how many grams in half a pound", "226"), ("three quarters of an hour in minutes", "45")):
        assert held in said(asked).replace("354.88", "355"), asked


def test_how_someone_was_treated_is_heard_for_what_it_was():
    assert "horrible way" in said("my boss shouted at me in front of everyone") and "thanks" not in said("my boss blamed me for the late report")
    assert "someone else got the thanks" in said("my manager took credit for my work")
    assert "bad week" in said("i want to quit my job") and "tomorrow" in said("should i text my ex")
    assert "don't lend money" in said("how do i say no to a friend who wants to borrow money")


def test_the_second_question_is_on_what_the_first_was():
    from tessellate.ai import composer_general

    assert composer_general.with_its_place("why did it spread so fast", "what actually caused the great fire of london") == "why did the great fire of london spread so fast"
    assert composer_general.with_its_place("when is it", "what is my dentist appointment") == "when is it"


def test_their_and_there_at_the_start():
    assert said("fix the grammar: there house is bigger then ours and its got more room").startswith("Their house is bigger than ours and it's got more room")


def test_cards_on_a_country_come_from_what_is_built_in():
    from tessellate.ai import composer_maths

    assert "Portugal" in composer_maths.practice("portugal", 3)


@pytest.mark.parametrize("asked", ["what is dad's blood pressure", "what was mums blood pressure", "whats grandma's blood type", "what do I know about golf holes",
                                   "that thing about sleeping better", "what should I study for the stats exam and how many days do I have left"])
def test_what_only_their_record_holds_is_the_notebooks(asked):
    assert composer_general.answer(asked, datetime.date(2026, 12, 26)) is None


@pytest.mark.parametrize("word", ["ford", "cook", "table", "plot", "journey", "hall", "period", "league", "thumb"])
def test_an_everyday_word_is_not_a_famous_surname(word):
    said = composer_general.answer(f"what is a {word}", datetime.date(2026, 12, 26))
    assert said is None or not re.search(r"Gerald|James Cook|Round Table|Gunpowder|Royal Albert|Tudor|Rugby league|Tom Thumb", said.text), said.text


@pytest.mark.parametrize("name", ["newton", "dickens", "tesla", "curie"])
def test_a_person_is_still_known_by_a_surname(name):
    assert "Wikipedia" in composer_general.answer(f"who was {name}", datetime.date(2026, 12, 26)).text


@pytest.mark.parametrize("name", ["iron", "association football", "innuendo", "handball", "lord of mann", "notebook", "bowing"])
def test_an_article_opens_on_its_subject(name):
    said = composer_reference.article(name).text
    assert not re.match(r"\W*(?:This |For |Not to|If you|You may|.{0,30}redirects)", said), said[:120]


def test_an_opening_that_starts_with_for_is_kept():
    assert composer_reference.article("defence against predators").text.startswith("For most animals")


@pytest.mark.parametrize("question", ["is it illegal to park on the pavement", "is it legal to take a photo of a stranger"])
def test_a_law_question_is_never_guessed(question):
    from tessellate.ai import capability

    assert not capability.asks(question) and not capability.asks("is it legal to record a phone call")
    assert "won't guess" in composer_general.answer(question, datetime.date(2026, 12, 26)).text


def test_a_dose_is_left_to_the_leaflet():
    said = composer_general.answer("how much paracetamol can I take", datetime.date(2026, 12, 26)).text
    assert "leaflet" in said and "pharmacist" in said and " mg" not in said


@pytest.mark.parametrize("question", ["how many days in a row did I write a note", "how many times have I made a list"])
def test_a_question_about_writing_is_no_ask_to_write(question):
    from tessellate.ai import composer_told

    assert composer_told.recast(question) == question


def test_a_recipe_of_theirs_comes_before_anyones(client, session):
    from tessellate.entry import manager
    from tests.test_meaning_first_719 import _ask

    manager.create_entry(session, "Banana bread\n\nMash 3 bananas. Bake at 175 degrees for 50 minutes.")
    session.commit()
    said = "".join(a.get("delta", "") for a in _ask(client, "how hot should the oven be for banana bread").get("answer", []))
    assert "175" in said and "170C" not in said
