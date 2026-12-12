"""CodeQL 1889, 1890, 1894 and the personal.py rstrip: the patterns that read a
typed question must be linear on a long run of one character.

Each public pass takes 50,000 characters of the run that made the old pattern
backtrack polynomially, inside a bound the old patterns took far longer to meet;
a second case pins that the readings did not change.
"""

from __future__ import annotations


from tests._clock import cpu_seconds
import pytest

from tessellate.ai import composer_money, personal, question_noise
from tessellate.ai import composer_digest_lines

N = 50_000
BOUND_S = 2.0

ADVERSARIAL = {
    "spaces after total time": "total time" + " " * N + "x",
    "spaces then bang": "total time" + " " * N + "!",
    "as": "A" * N,
    "as then digit": "A" * N + "1",
    "bangs": "x" + "!" * N + "x",
    "bangs only": "!" * N,
    "dots after word": "hmmm" + "." * N + "a",
    "gerund run": "a " * (N // 2) + "x",
}


@pytest.mark.parametrize("name", ADVERSARIAL)
def test_each_reader_is_linear_on_a_long_run(name):
    text = ADVERSARIAL[name]
    for label, fn in (
        ("drop_filler", question_noise.drop_filler),
        ("_totalled", composer_money._totalled),
        ("_clean", personal._clean),
    ):
        started = cpu_seconds()
        fn(text)
        assert cpu_seconds() - started < BOUND_S, label


def test_a_bare_total_still_reads_with_its_tail_and_trailing_marks():
    assert composer_money._totalled("what") == "what"
    assert composer_money._totalled("Total time?") == "what is my total time"
    assert composer_money._totalled("my total distance this month!!") == "what is my total distance this month"
    assert composer_money._totalled("how much time in total?") == "what is my total time"
    assert composer_money._totalled("total time? and more") == "total time? and more"


def test_filler_goes_and_words_stay():
    assert question_noise.drop_filler("errrmmm. hi test test") == "hi test test"
    assert question_noise.drop_filler("hmm") == "hmm"
    assert question_noise.drop_filler("hum along, um, now") == "hum along, now"


def test_a_fragment_rides_on_the_sentence_before():
    assert composer_digest_lines._is_fragment("slicing everything but it was fun")
    assert composer_digest_lines._is_fragment("straighter this time")
    assert not composer_digest_lines._is_fragment("you did it again")
    assert not composer_digest_lines._is_fragment("one two three four")


def test_the_rival_price_reader_is_linear_on_a_long_run():
    for text in ("A" * N, "A " * (N // 2) + "is $5 and", "A is $5 and the " + "B" * N):
        started = cpu_seconds()
        composer_digest_lines._price_gap(text)  # noqa: SLF001
        assert cpu_seconds() - started < BOUND_S


def test_two_priced_rivals_have_a_gap_and_a_budget_still_does():
    gap = composer_digest_lines._price_gap  # noqa: SLF001
    assert "$30" in gap("The Logitech G Pro X is about $230 and the Razer Viper V3 is $200.")
    assert gap("Rent is $1,200 a month and groceries are $80 a week.") == ""
    assert gap("Rent is $1,200 and food is $80.") == ""
