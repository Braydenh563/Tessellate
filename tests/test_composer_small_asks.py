"""The small things people ask of any assistant with no model (L-chat-3671): sums told as a story, lists, rhymes, sizes,
the forms of a word, a line of code that will not run, and questions about the app itself."""

import datetime

import pytest

from tessellate.ai import composer_app, composer_general, composer_request, composer_reword, composer_small_asks, composer_story_sums, composer_word_forms

DAY = datetime.date(2026, 12, 26)


def said(question: str) -> str:
    made = composer_general.answer(question, DAY)
    return made.text if made else ""


@pytest.mark.parametrize("question, want", [
    ("if i have 12 apples and give away 5 how many are left", "**7**"),
    ("tom had 20 sweets, ate 6 and bought 10 more. how many does he have", "**24**"),
    ("a shirt costs 40 and is 25% off what do i pay", "**30**"),
    ("whats $80 plus 10% gst", "**$88**"),
    ("i drive 150 km at 60 km/h how long does it take", "**2 hours 30 minutes**"),
    ("how far do i go at 80 km/h for 2.5 hours", "**200 km**"),
    ("sam has 3 boxes with 8 pens each how many pens", "**24**"),
    ("split a bill of $127.50 between 5 people", "**$25.50 each**"),
    ("if a train leaves at 2:15 and takes 3 hours 50 minutes when does it arrive", "**6:05**"),
    ("a film starts at 11:40pm and lasts 2 hours what time does it finish", "**1:40am**, the next day"),
    ("how long from 9:40am to 5:15pm", "**7 hours 35 minutes**"),
    ("i earn 25 an hour and work 38 hours how much is that", "**950**"),
    ("round 2.675 to 2 decimal places", "**2.68**"),
    ("round 4567 to the nearest hundred", "**4,600**"),
    ("a recipe for 4 needs 300g of flour how much for 6", "**450g of flour**"),
])
def test_a_sum_told_as_a_story_is_worked(question, want):
    assert want in said(question)


@pytest.mark.parametrize("question", [
    "how much did i spend on 3 flights", "what did i do on 3 march", "remind me at 5pm to call 2 people", "how many notes did i write in 2025", "what is in my 2 lists", "there are 3 buses with 40 seats",
])
def test_words_that_do_not_hold_the_whole_sum_are_left(question):
    assert composer_story_sums.answer(composer_request.read(question)) is None


def test_a_list_has_as_many_as_were_asked_for():
    assert said("name 3 planets").count("\n") == 2
    assert len(said("give me 5 baby names").rstrip(".").split(", ")) == 5
    assert "The 50 US states:" in said("list all the us states")


@pytest.mark.parametrize("question", ["list my tags", "show me my notes", "what are my hobbies", "give me the notes on birds"])
def test_a_list_of_ones_own_things_is_the_notebooks(question):
    assert composer_small_asks.listed(composer_request.read(question)) is None


def test_the_larger_of_two_is_named_with_its_figures():
    assert said("which is bigger the sun or the moon").startswith("**The Sun**")
    assert said("which country has more people, india or china").startswith("**India**")
    assert said("is spain bigger than france").startswith("**No.** France")


def test_a_word_with_no_rhyme_is_said_to_have_none():
    assert "Nothing in common English rhymes" in said("what rhymes with orange")
    assert "**cat**: bat" in said("what rhymes with cat")
    assert composer_small_asks.rhymed(composer_request.read("what rhymes with xylophonist")) is None


@pytest.mark.parametrize("question, want", [
    ("whats the plural of child", "**children**"), ("plural of box", "**boxes**"), ("past tense of swim", "**swam**"), ("past tense of stop", "**stopped**"),
    ("is it whos or whose", "**Whose** asks who owns it"), ("is it could of or could have", "**could have**"), ("how do you pronounce quinoa", "KEEN-wah"),
])
def test_the_forms_of_a_word(question, want):
    assert want in said(question)


def test_a_pronunciation_it_does_not_hold_is_not_guessed():
    assert "no sound guide" in composer_word_forms.answer(composer_request.read("how do you pronounce serendipity"))


def test_code_with_a_missing_colon_is_mended_and_never_run():
    made = said("debug this: for i in range(10) print(i)")
    assert "for i in range(10):\n    print(i)" in made
    assert "no syntax error" in said("debug this: print(1)")
    assert "comma after the last item" in said('whats wrong with this: {"a": 1,}')


@pytest.mark.parametrize("text, want", [
    ("you are coming on Friday", "Are you coming on Friday?"), ("she likes tea", "Does she like tea?"), ("they went home", "Did they go home?"), ("The shop is open", "Is the shop open?"),
])
def test_a_statement_becomes_a_question(text, want):
    assert composer_reword.to_question(text) == want


def test_shorter_drops_the_throat_clearing():
    made = said("make this shorter: I am writing to let you know that due to the fact that it is raining we have made the decision to cancel the picnic")
    assert made == "Because it is raining we have decided to cancel the picnic."


def test_professional_spells_out_what_was_typed_short():
    made = said("make this sound professional: hey mate cant make it tmrw soz")
    assert made == "Hello, I cannot make it tomorrow. I am sorry for the short notice."


def test_a_summary_keeps_the_dispute_or_the_date():
    made = said("summarise this: The council met on Tuesday about the bike lane. It would be green. Shop owners were worried about parking. The council voted 7 to 4 for a trial. It will be reviewed in October.")
    assert "voted 7 to 4" in made and "October" in made


@pytest.mark.parametrize("question, want", [
    ("how do i change to dark mode", "theme"), ("how do i delete a note", "delete"), ("can i use this offline", "offline"), ("how do i export my notes", "export"), ("what is the whiteboard for", "board"), ("how do i backup", "backup"),
])
def test_a_question_about_the_app_is_answered_from_the_guide(question, want):
    assert want in composer_app.answer(question)["content"].lower()


@pytest.mark.parametrize("question", ["how do i tie a tie", "how do i search for a job", "how do i start a conversation", "how do i save money", "where is lisbon", "how do i draw a cat", "how do i record a song"])
def test_a_question_about_the_world_is_not_the_apps(question):
    assert composer_app.answer(question) is None


@pytest.mark.parametrize("question", ["tell me more", "make it better", "fix this"])
def test_with_nothing_to_go_on_it_asks_what(question):
    assert composer_general.answer(question, DAY).kind == "vague"


def test_half_an_example_is_never_shown():
    assert "state of ine" not in said("define entropy")
