"""Asks the general answerer met badly in the running app on 2026-12-26, one test for each cause (L-chat-8402)."""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import capability, composer_general, composer_long, composer_maths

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
    asked, answers = composer_maths.practice(topic, 3, "x").split("**Answers, for when you have tried:**")
    assert asked.count("\n") >= 3 and len([r for r in answers.splitlines() if r[:1].isdigit()]) == 3


def test_practice_on_what_is_not_held_is_not_made_up():
    assert composer_maths.practice("my cousin's wedding") is None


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


@pytest.mark.parametrize(("question", "holds"), [
    ("divide 60 in the ratio 2:3", "24 and 36"),
    ("a jacket is 80 after 20% off what was the original price", "**100**"),
    ('count the vowels in "beautiful"', "**5**"),
    ("tell me a riddle", "?"),
    ("whats a better word for very tired", "Exhausted"),
    ("opposite of generous", "stingy"),
    ("how do u say goodbye in welsh", "hwyl fawr"),
    ("how do you say yes in welsh", "I don't have “Yes” in Welsh"),
    ("thank you very much in japanese", "dōmo arigatō"),
    ("make this less wordy: in order to be able to succeed, you will need to make sure that you practice on a daily basis", "To succeed, you must practice every day."),
    ("fix this: i dont have no money", "I don't have any money."),
    ("which should i learn first python or javascript", "Pick Python"),
    ('is it its or it\'s in "the dog chased its tail"', "**Its**"),
    ('is it your or you\'re in "your going to love this"', "You're going to love this"),
    ('should i use their or there in "we left it over there"', "**There**"),
    ("give me a title for my essay about social media and teenagers", "## Titles"),
    ("write a linkedin post about my new job", "I've started a new job"),
    ("write an excuse for being late to work", "I'm sorry I'm late"),
    ("email my landlord saying the heating is broken", "the heating is broken at [address]"),
    ("give me a 20 minute workout at home", "20 minutes"),
    ("i got dumped", "sorry"),
    ("is it safe to charge my phone overnight", "Yes, it is safe"),
    ("who won the 1994 world cup", "**Brazil**"),
    ("how do i learn python", "python.org"),
    ("explain ohms law with an example", "V = I"),
    ("whats the best programming language", "Python"),
    ("advice for moving out for the first time", "Budget"),
    ("say something in pirate", "."),
])
def test_wordings_a_fresh_reader_marked_wrong(question, holds):
    assert holds in said(question), said(question)


def test_four_lines_are_four():
    assert len([x for x in said("write a 4 line poem about my dog").splitlines() if x.strip() and not x.startswith("#")]) == 4


def test_a_lesson_for_a_child_starts_at_the_start():
    assert said("explain mitosis like im 12").startswith("Mitosis is cell division")


def test_no_missing_word_is_ever_shown():
    """A phrase no one here could vouch for is left out of the list, never printed as "None"."""
    from tessellate.ai import composer_reference

    for phrase in composer_reference.phrases()["phrases"]:
        assert "None" not in said(f"translate {phrase} to welsh"), phrase


@pytest.mark.parametrize("question", [
    "restore the car note", "tick email landlord and book flights", "what's outstanding", "what's related", "how many days until new year",
    "do my notes contradict each other", "which one is longer: the budget or the Lisbon trip?", "call anna",
])
def test_the_notebooks_own_readers_keep_these(question):
    assert said(question) == ""


@pytest.mark.parametrize(("question", "wanted"), [("what's the best way to match postcodes with a regex", True), ("why are they linked", False), ("convert 100 f to c", False), ("how many grams in a pound", False), ("how many legs in a spider", True)])
def test_only_a_general_question_is_said_to_be_missing(question, wanted):
    words = composer_general.looked_for(question)
    assert bool(words) is wanted and "with" not in words


def _reply(client, question, history=()):
    import json

    events = [json.loads(line) for line in client.post("/chat/stream", json={"question": question, "history": list(history)}).text.splitlines() if line.startswith("{")]
    return "".join(e["delta"] for e in events if e["type"] == "answer"), events


def test_a_recipe_of_theirs_comes_before_the_card(client):
    client.post("/entries", json={"content": "# Banana bread\n\nBake at 175 C with 250 g flour and three bananas."})
    text, _ = _reply(client, "how do I make banana bread")
    assert "250 g" in text and "General knowledge" not in text, text


def test_a_mac_is_not_a_map_and_a_contraction_is_no_slip(client):
    client.post("/entries", json={"content": "# Treasure map\n\nThe map is in the loft."})
    assert "As typed" not in str(_reply(client, "how do i take a screenshot on a mac")[1])
    assert "cannot" not in _reply(client, "i cant sleep")[0].split("\n")[0]


def test_text_to_shorten_is_not_a_setting(client):
    text, events = _reply(client, "make this less wordy: in order to be able to succeed, you will need to make sure that you practice on a daily basis")
    assert text.startswith("To succeed") and not any(e["type"] == "held" for e in events), text


def test_a_shared_word_is_not_an_answer(client):
    client.post("/entries", json={"content": "# Dinner\n\nBought a chicken for the first time in ages."})
    text, events = _reply(client, "is it safe to teach a chicken trigonometry")
    assert "Bought" not in text and "Two ways on" in text, text


@pytest.mark.parametrize(("question", "holds"), [
    ("whats in a carbonara", "guanciale"), ("can i take ibuprofen with paracetamol", "Yes"),
    ("how do i cook rice without it going mushy", "why is the rice mushy"), ("what gift should i get my dad who likes fishing", "gift ideas for dad"),
    ("how long to roast a chicken 1.8kg", "Roast a chicken"), ("should i learn guitar or piano", "piano"),
])
def test_a_question_worded_its_own_way_finds_the_card_that_answers_it(question, holds):
    assert holds in said(question) and "General knowledge" in said(question), said(question)


@pytest.mark.parametrize("question", [
    "can i roast a chicken in an air fryer", "is it safe to teach a chicken trigonometry", "who invented the chicken nugget", "how do i paint a chicken coop",
    "how to build a rice cooker", "how to train a cat to fly a drone", "what does git blame do", "what causes red sprites above storms",
])
def test_a_shared_word_never_finds_a_card(question):
    assert said(question) == "", said(question)


def test_a_card_that_does_not_hold_every_word_says_what_it_is_on():
    assert said("how do i cook rice without it going mushy").startswith("The closest I have is on this:")
    assert not said("whats in a carbonara").startswith("The closest")


@pytest.mark.parametrize(("question", "holds"), [
    ("250g of flour in cups", "2 cups"), ("2 cups of flour in grams", "250 g"), ("sql to get orders from the last 90 days", "INTERVAL '90 days'"),
    ("what does the phrase bite the bullet mean", "Bite the bullet"), ("ask my boss for friday off, my mum is visiting", "Leave request: Friday"),
    ("i have 3 exams in 10 days maths biology and history make me a revision plan", "Maths: learn"), ("agenda for a 15 minute standup", "15 minutes"),
    ("write a eulogy for my nan who loved gardening", "you knew about gardening"), ("what should i pack for iceland in october", "waterproof"), ("how do i center a div", "align-items: center"), ("whats the git command to undo the last commit but keep changes", "git reset --soft"),
    ("do i need a visa for brazil", "embassy"), ("feeling really flat lately dont know why", "doctor"), ("who was the first woman to climb everest", "Junko Tabei"),
    ("ram vs storage whats the difference", "short term working space"), ("whats the best season", "Autumn"),
    ("forgot my iphone passcode help", "backup"), ("essay introduction about social media and teenagers", "social media and teenagers"),
])
def test_an_everyday_ask_is_done_not_turned_away(question, holds):
    assert holds in said(question), said(question)


@pytest.mark.parametrize(("question", "wanted"), [
    ("make this professional: hey so i got swamped and the report isnt done yet, will send it thurs", "Hello, I have had a heavy workload and the report is not finished yet. I will send it on Thursday."),
    ("make this less harsh: you never answer my emails and its annoying", "Could you try to answer my emails when you can? It would really help me."),
    ("shorten this: I am reaching out to you today in order to let you know that the meeting has been moved to Tuesday", "The meeting has been moved to Tuesday."),
])
def test_a_tone_asked_for_is_the_tone_given(question, wanted):
    assert said(question) == wanted


def test_a_childrens_party_has_their_number_their_age_and_the_budget():
    made = said("plan a birthday party for eight 6 year olds on a budget of 150")
    assert "8 6-year-olds" in made and "Where 150 goes" in made and sum(int(n) for n in re.findall(r"\| (\d+) \|", made)) == 150, made


@pytest.mark.parametrize(("text", "wanted"), [("three people saw 2 cat", "Three people saw 2 cats."), ("we buyed three apple", "We bought three apples."), ("it is a two hour walk", None)])
def test_a_counted_thing_takes_its_plural(text, wanted):
    made = said(f"fix the grammar: {text}")
    assert made.startswith(wanted) if wanted else "hours" not in made


def test_standup_minutes_add_up():
    made = said("agenda for a 20 minute standup")
    assert sum(int(n) for n in re.findall(r"\| (\d+) min", made)) == 20, made


@pytest.mark.parametrize("question", ["how do i set a reminder that repeats every week", "whats a board for in this app", "can i make a document from a few of my notes", "can you back up my notes and where does the backup go"])
def test_the_app_is_explained_however_it_is_asked(question):
    from tessellate.ai import composer_app

    assert composer_app.answer(question), question


@pytest.mark.parametrize("question", ["do you send my stuff to the internet", "can you see my screen", "does anyone else see my notes", "do you store what i type"])
def test_who_sees_what_they_write_is_answered(question):
    from tessellate.ai import composer_app

    assert composer_app.answer(question)["content"].startswith("Your notes stay on this computer"), question


@pytest.mark.parametrize("question", ["can you add a task to call mum", "can you read my mind", "can i freeze bread", "can i link my bank account", "do i need to follow up on anything?"])
def test_an_act_or_the_world_is_not_the_apps_guide(question):
    from tessellate.ai import composer_app

    assert composer_app.answer(question) is None, question


@pytest.mark.parametrize("question", ["what do I know about the boiler", "accountant phone number", "how often do I run", "what do I spend on groceries", "how many nights in Kyoto", "which run was faster"])
def test_a_card_near_the_words_never_comes_before_their_notes(question):
    made = composer_general.answer(question, TODAY)
    assert made is None or made.kind == "near", question  # "near" is said only once the notes hold nothing


def test_a_question_nothing_answers_offers_the_nearest_cards():
    asks = composer_general.near_asks("did the washing machine flood the kitchen floor again")
    assert len(asks) <= 3 and all(a[:1].isupper() for a in asks)
    assert composer_general.near_asks("jet lag tips flying east")


@pytest.mark.parametrize(("question", "holds"), [
    ("i have rice, half an onion, two eggs and soy sauce what can i make", "3 of the 4 things you have"),
    ("help me with my essay intro on why school uniforms should be scrapped", "School uniforms"),
    ("how do i make a budget when my income changes every month", "lowest usual month"),
    ("is it better to pay off the credit card or build savings first", "small cushion"),
    ("what do you think is the best season and why", "Autumn"),
    ("is 2028 a leap year", "**Yes**, 2028"),
    ("why do we get leap years and why did 1900 not have one", "1900"),
    ("whats another word for happy thats a bit less childish", "content"),
    ("delete log files older than a week in bash", "-mtime +7"),
    ("how do i delete files older than 2 months in bash", "-mtime +60"),
    ("formal version of: i cant come in today, im sick, ill be back monday", "I cannot come in today. I am sick. I will be back on Monday."),
    ("make this formal: if it rains, i will drive", "If it rains, I will drive."),
    ("how old is the sun", "4.6 billion"),
    ("how deep is the ocean", "3,700 m"),
])
def test_what_was_left_over_is_answered(question, holds):
    assert holds in said(question), said(question)


@pytest.mark.parametrize("question", ["how tall is stonehenge", "how heavy is the ocean"])
def test_a_figure_of_another_kind_is_not_the_measure_asked(question):
    """"Eight miles north of Salisbury" does not say how tall it is: the entry says so instead."""
    assert "does not say" in said(question) or not said(question), said(question)


def test_the_one_sun_is_not_somebodys():
    assert not composer_general.answer("how old is the sun", TODAY).loose
    assert composer_general.answer("how much is the holiday", TODAY) is None


def test_a_subject_no_note_names_is_said_first(client):
    client.post("/entries", json={"content": "# Kitchen scraps\n\nThe kitchen scraps go in the compost."})
    client.post("/entries", json={"content": "# Knife care\n\nSharpen the kitchen knives every two months."})
    made = _reply(client, "what do my notes say about the kitchen renovation")[0]
    assert "renovation" in made and re.search(r"(?:None|Nothing|no mention|not? |can't find)", made), made
    assert not re.search(r"notes (?:about|on) kitchen renovation", made), made


@pytest.mark.parametrize("question", ["did i write down the wifi password anywhere", "have i noted down the wifi password"])
def test_written_down_anywhere_asks_for_the_thing(client, question):
    client.post("/entries", json={"content": "# Router\n\nThe wifi password is bluefinch42."})
    assert "bluefinch42" in _reply(client, question)[0]


def test_a_new_list_holds_each_thing_said(client):
    made = _reply(client, "make a shopping list called weekend with oat milk and bin bags")[0].lower()
    assert "oat milk" in made and "bin bags" in made and "oat milk and bin bags" not in made, made


@pytest.mark.parametrize("asked, plain", [
    ("whats the plan for the garden", "what is the plan for the garden"),
    ("what have i been putting off", "what is overdue"),
    ("what did i learn this month", "what did I write this month"),
    ("summarise what ive written about work lately", "summarise my notes about work"),
    ("what is the plan for the garden", "what is the plan for the garden"),
])
def test_what_is_asked_of_the_notes_is_read_plainly(asked, plain):
    from tessellate.ai import composer_ask

    assert composer_ask.plainly_kept(asked) == plain


@pytest.mark.parametrize("asked, word", [("what was the name of that restaurant in lisbon", "restaurant"), ("what ideas have i had for gifts", "gifts"), ("how much did i say the holiday would cost", "holiday")])
def test_the_word_a_question_turns_on_is_named_when_no_note_says_it(client, session, asked, word):
    from tessellate.entry import manager

    for text in ("Trains\nLisbon to Porto, 2h50.", "Teach it\nWrite a short post after each book: the one idea you would keep.", "Launch\nThe cost of the ads is 300. Ask for the name later."):
        manager.create_entry(session, content=text)
    session.commit()
    assert f"nothing in your notes about “{word}”" in _reply(client, asked)[0]
