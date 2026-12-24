"""Make concise with no model (owner, 2026-12-22: "does the improve writing
function in the note capture tab work without a model using the composer??").

The pass cuts words that say nothing and swaps a wordy phrase for its short
form. It never changes what a sentence says, nor a name, number, quote, link
or code, so more than half of these are sentences it must hand back untouched.
"""

from __future__ import annotations

import pytest

from tests._clock import cpu_now

from tessellate.ai import composer_concise as concise

SHORTENED = [
    ("I went to the shop in order to buy milk.", "I went to the shop to buy milk."),
    ("In order to start, we basically need to take into account the budget.", "To start, we need to consider the budget."),
    ("Due to the fact that it rained, the match was off.", "Because it rained, the match was off."),
    ("We left early in spite of the fact that the show was good.", "We left early although the show was good."),
    ("At this point in time we have 3 rooms free.", "Now we have 3 rooms free."),
    ("Call me in the event that the train is late.", "Call me if the train is late."),
    ("The majority of the plants survived the frost.", "Most of the plants survived the frost."),
    ("The majority of plants survived the frost.", "Most plants survived the frost."),
    ("A large number of these were broken.", "Many of these were broken."),
    ("A large number of people came.", "Many people came."),
    ("A small number of seats are left.", "A few seats are left."),
    ("Everyone came with the exception of Tom.", "Everyone came except for Tom."),
    ("With the exception of Tom, everyone came.", "Except for Tom, everyone came."),
    ("She waters the garden on a daily basis.", "She waters the garden daily."),
    ("They meet on a weekly basis and review on a monthly basis.", "They meet weekly and review monthly."),
    ("We are in the process of moving house.", "We are moving house."),
    ("I'm in the process of writing it up.", "I'm writing it up."),
    ("He made a decision to leave in May.", "He decided to leave in May."),
    ("We need to make a decision on the venue.", "We need to decide on the venue."),
    ("They came to the conclusion that the pump had failed.", "They concluded that the pump had failed."),
    ("The new version makes use of two threads.", "The new version uses two threads."),
    ("Taking into account the weather, we should wait.", "Considering the weather, we should wait."),
    ("The boiler is in need of a service.", "The boiler needs a service."),
    ("Both cars are in need of new tyres.", "Both cars need new tyres."),
    ("The dog has a tendency to bark at night.", "The dog tends to bark at night."),
    ("Dogs have a tendency to bark at night.", "Dogs tend to bark at night."),
    ("It is important to note that the shop shuts at 5.", "The shop shuts at 5."),
    ("We agreed, but it should be noted that Ana did not vote.", "We agreed, but Ana did not vote."),
    ("Needless to say, the cake was gone by noon.", "The cake was gone by noon."),
    ("To be honest, I preferred the first draft.", "I preferred the first draft."),
    ("Actually, the meeting is on Thursday.", "The meeting is on Thursday."),
    ("The key was actually in my coat.", "The key was in my coat."),
    ("I just wanted to say thanks for the lift.", "I wanted to say thanks for the lift."),
    ("I went to the the shop.", "I went to the shop."),
    ("The the lid is loose.", "The lid is loose."),
    ("It was really really cold.", "It was really cold."),
    ("Each and every one of them passed.", "Every one of them passed."),
    ("The end result was a draw.", "The result was a draw."),
    ("Lunch was an added bonus.", "Lunch was a bonus."),
    ("It was an unexpected surprise.", "It was a surprise."),
    ("It is a new innovation in glass.", "It is an innovation in glass."),
    ("The end results were mixed.", "The results were mixed."),
    ("Please return back the form by 12 June.", "Please return the form by 12 June."),
    ("The door is red in colour.", "The door is red."),
    ("The door is red in color.", "The door is red."),
    ("The trial ran for a period of 6 weeks.", "The trial ran for 6 weeks."),
    ("Um, the parcel is in the hall.", "The parcel is in the hall."),
    ("I ate all of the biscuits.", "I ate all the biscuits."),
    ("Wait until such time as the paint is dry.", "Wait until the paint is dry."),
    ("This is the way in which we file them.", "This is how we file them."),
    ("The hall, um, is open.", "The hall is open."),
    ("In addition, the roof leaks.", "Also, the roof leaks."),
    ("- in order to win, train daily", "- to win, train daily"),
    ("- [ ] make a decision about the paint", "- [ ] decide about the paint"),
    ("**In order to** win, see [[In order to]].", "**To** win, see [[In order to]]."),
    ("  indented in order to line up  ", "  indented to line up  "),
]

LEFT_ALONE = [
    "The meeting is at 3 pm in room 12.",
    "What kind of paint did you buy?",
    "She is just and fair.",
    "I just got home.",
    "There is just one left.",
    "He translated it literally.",
    "I took what she said literally.",
    "She answered honestly.",
    "They live simply in the hills.",
    "The work is basically finished.",
    "The two are essentially the same.",
    "Lock the doors at the end of the day.",
    "At the end of the day, lock the doors.",
    "It is not very warm.",
    "The soup was very hot.",
    "Do you really want to go?",
    "He was obviously upset.",
    "I was able to finish it.",
    "Differentiate y with respect to x.",
    "Find its position in relation to the sun.",
    "We go whether or not it rains.",
    "She had had enough.",
    "I know that that is wrong.",
    "What it is is a mess.",
    "Log in in the morning.",
    "We carried on on Monday.",
    "I gave her her book.",
    "Will will come at 8.",
    "We flew to Walla Walla.",
    "It was so so.",
    "They want to have the ability to vote.",
    "I need to make a decision that works for Ana.",
    "The band In Order To play on Friday.",
    "SHE DID IT IN ORDER TO WIN",
    "He said \"in order to win, basically, train\".",
    "He said “due to the fact that it rained”.",
    "She wrote 'in order to' twice.",
    "Run `in order to` first.",
    "See https://example.com/in-order-to/basically for more.",
    "See [in order to](https://example.com) for more.",
    "Read [[In order to win]] and #basically.",
    "Mail in.order.to@example.com today.",
    "# In order to win",
    "> In order to win, train.",
    "| in order to | basically |",
    "The gap is 5 um wide.",
    "Version 2.0.1 costs $1,250.00 (about 10 10 kg bags).",
    "The gears are combined.",
    "Such a large number of people came.",
    "The end results in a draw.",
    "In the end results matter.",
    "There were 3 in addition.",
    "He took vitamin A a day early.",
    "Around, or in the vicinity of 500 people came.",
    "She spoke quickly, basically, and well.",
    "May possibly 12 of you come?",
    "All of the above are true.",
    "Il est venu en voiture avec sa soeur.",
    "Sort of blue is not the album; Kind of Blue is.",
]


def test_there_are_enough_sentences_and_none_twice():
    every = [a for a, _ in SHORTENED] + LEFT_ALONE
    assert len(every) >= 100 and len(set(every)) == len(every)


@pytest.mark.parametrize(("typed", "made"), SHORTENED)
def test_wordy_sentences_are_shortened(typed, made):
    assert concise.concise(typed) == made


@pytest.mark.parametrize("typed", LEFT_ALONE)
def test_a_sentence_with_nothing_to_cut_is_left_alone(typed):
    assert concise.concise(typed) == typed


@pytest.mark.parametrize(("_typed", "made"), SHORTENED)
def test_a_second_pass_changes_nothing_more(_typed, made):
    assert concise.concise(made) == made


def test_lines_code_and_blank_lines_stay_where_they_are():
    text = "# Plan\n\nIn order to win:\n\n```\nin order to\n```\n\n1. basically train\n2. rest\n"
    assert concise.concise(text) == "# Plan\n\nTo win:\n\n```\nin order to\n```\n\n1. train\n2. rest\n"


def test_it_says_how_many_words_went():
    assert concise.said("I went in order to win.", "I went to win.").startswith("Atlas cut 2 words")
    assert "one word" in concise.said("the the cat", "the cat")
    assert "nothing to cut" in concise.said("A cat.", "A cat.")


def test_a_long_note_is_read_in_linear_time():
    text = ("In order to win we train, \"" + "a " * 40 + "\n") * 2000 + "'" * 20000 + "[" * 20000
    began = cpu_now()
    concise.concise(text)
    assert cpu_now() - began < 3.0


def test_a_pass_that_changes_nothing_does_not_say_it_did():
    from tessellate.ai import composer_edit

    formal = "The committee will meet on Tuesday. The report is ready."
    got = composer_edit.improved_by_rule(formal, "more formal")
    assert got["improved"] == formal
    assert got["said"] == composer_edit.NOTHING_TO_CHANGE
    changed = composer_edit.improved_by_rule("We can't meet on Tuesday.", "more formal")
    assert changed["improved"] != "We can't meet on Tuesday." and changed["said"] != composer_edit.NOTHING_TO_CHANGE
