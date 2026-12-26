"""Multiple choice and true or false quizzes from notes, and "make it multiple choice" as a follow-up
(L-chat-3672). No model; fixed clock."""

from __future__ import annotations

import re

import pytest

from tessellate.ai import composer_decks, study
from tessellate.ai import composer_quiz_set as quiz_set
from tests.test_chat_quiz_route_l283 import _chat

NOTE = ("Kyoto ideas\nThe Fushimi shrine is a row of red gates on a hill. A ryokan is a traditional inn with mats. "
        "Gion is the district known for tea houses. The bamboo grove is in Arashiyama. Kinkaku-ji is the golden pavilion.")


@pytest.fixture
def say(client):
    client.post("/entries", json={"content": NOTE})
    history: list[dict] = []

    def ask(question):
        reply = _chat(client, question, history)
        history.append({"question": question, "answer": reply["text"]})
        return reply["text"], [a for e in reply.get("offer", []) for a in e["offer"].get("asks", [])]

    #: The same place answered another way: nothing is added to the history.
    ask.again = lambda question: _chat(client, question, history)["text"]
    return ask


@pytest.mark.parametrize(("ask", "style"), [
    ("make me a multiple choice quiz on Kyoto ideas", "choice"),
    ("quiz me on Kyoto ideas, multiple choice", "choice"),
    ("test me on Kyoto ideas with true or false questions", "truefalse"),
    ("true/false quiz on Kyoto ideas", "truefalse"),
])
def test_a_style_is_read_out_of_the_ask(ask, style):
    rest, got = quiz_set.style_of(ask)
    assert got == style and not re.search(r"choice|true|false", rest, re.I), rest


@pytest.mark.parametrize(("ask", "style"), [("make it multiple choice", "choice"), ("can you make it true or false instead", "truefalse"), ("no multiple choice", "plain")])
def test_a_style_follow_on_is_understood(ask, style):
    assert quiz_set.parse(ask).style == style


def _options(text):
    return re.findall(r"^\d\. (.+)$", text, re.M)


def test_multiple_choice_gives_options_and_grades_the_number(say):
    text, chips = say("make me a multiple choice quiz on the Kyoto ideas note")
    assert "set choice" in text and len(_options(text)) >= 2, text
    assert chips == ["1", "2", "3", "Skip"], chips
    after, _ = say("1")
    assert "question 2 of" in after and len(_options(after)) >= 2, after


@pytest.mark.parametrize(("spec", "reply", "verdict"), [("choice", "1", None), ("truefalse", "true", None), ("truefalse", "Gion", None), ("", "1", None)])
def test_only_a_pick_in_the_runs_style_is_graded_as_a_pick(spec, reply, verdict):
    cards = [study.Card("What is Gion?", "The tea district", "define"), study.Card("What is a ryokan?", "A traditional inn", "define")]
    got = composer_decks._picked(reply, cards[0], cards, spec)
    if spec and reply in ("1", "true"):
        first = composer_decks._choices_of(cards[0], cards)[0] if spec == "choice" else composer_decks._claim(cards[0], cards)
        assert got == ("right" if first == cards[0].a else "wrong")
    else:
        assert got is verdict


def test_make_it_true_or_false_keeps_the_place_and_grades_true(say):
    first, _ = say("quiz me on the Kyoto ideas note")
    say("skip")
    text, chips = say("make it true or false")
    assert text.startswith("Switched to true or false.") and "question 2 of" in text and "True or false: the answer is" in text, text
    assert chips == ["True", "False", "Skip", "Stop the quiz"]
    after, _ = say("true")
    assert "question 3 of" in after and "True or false" in after, after
    back, chips = say("no true or false")
    assert "question 3 of" in back, back


def test_a_finished_quiz_made_multiple_choice_starts_again_with_options(say):
    say("quiz me on the Kyoto ideas note")
    say("stop")
    text, _ = say("make it multiple choice")
    assert "question 1 of" in text and len(_options(text)) >= 2, text


@pytest.mark.parametrize("style", ["multiple choice", "true or false"])
def test_a_right_pick_on_the_last_question_is_not_offered_for_retry(say, style):
    """The last pick was graded again as typed words, so a right "2" or "false" still counted as a miss."""
    text, _ = say(f"quiz me on the Kyoto ideas note, {style}")
    total = int(re.search(r"question 1 of (\d+)", text).group(1))
    for _n in range(total - 1):
        text, _ = say("skip")
    #: One of the picks on offer is right: try each, from the same place.
    picks = ["1", "2", "3"] if style == "multiple choice" else ["true", "false"]
    ends = [say.again(pick) for pick in picks]
    right = [end for end in ends if f"you got 1 of {total}" in end]
    assert right, ends
    assert f"retry the {total - 1} you missed" in right[0], right[0]
