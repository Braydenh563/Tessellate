"""Maths by code (L-chat-3671): right answers with steps, every lesson's figures recomputed, and nothing read that is not maths."""

from __future__ import annotations

import json
import random
import re
from fractions import Fraction
from pathlib import Path

import pytest

from tessellate.ai import composer_algebra as algebra, composer_maths, composer_maths_figures
from tessellate.ai.composer_request import read


def _said(question: str) -> str:
    request = read(question)
    return composer_maths.answer(request) or composer_maths_figures.answer(request) or ""


@pytest.mark.parametrize(("question", "answer"), [
    ("solve x^2-5x+6=0", "**x = 2 or x = 3**"),
    ("solve 3x + 7 = 22", "**x = 5**"),
    ("solv 4x - 9 = 2x + 5 pls", "**x = 7**"),
    ("solve for x: 3(x+1) = 2(x-4)", "**x = −11**"),
    ("solve 2x+3y=12 and x-y=1", "**x = 3, y = 2**"),
    ("solve x^2 - 4x + 1 = 0", "**x = 2 ± √3**"),
    ("solve x² + 4 = 0", "No real solutions"),
    ("solve x^3-6x^2+11x-6=0", "**x = 1 or x = 2 or x = 3**"),
    ("solve x + 1 = x + 2", "No value works"),
    ("differentiate x^3 + 2x^2 - 5x", "**3x² + 4x − 5**"),
    ("derivative of sin(x)", "**cos(x)**"),
    ("integrate 6x^2", "**2x³ + C**"),
    ("integrate x^2 from 0 to 3", "**9**"),
    ("factorise x^2 + 7x + 12", "**(x + 4)(x + 3)**"),
    ("expand (x+3)(x-2)", "**x² + x − 6**"),
    ("mean of 4, 8, 15, 16, 23, 42", "**18**"),
    ("whats the median of 3 9 4 1 7", "**4**"),
    ("standard deviation of 2,4,4,4,5,5,7,9", "**2**"),
    ("area of a circle with radius 5", "78.5398"),
    ("area of a room 4m by 3m", "**12 m²**"),
    ("volume of a cylinder radius 3cm height 10cm", "282.7433 cm³"),
    ("area of a circle with diameter 10", "78.5398"),
    ("hypotenuse of a right triangle with sides 3 and 4", "**5**"),
    ("what is 3/4 + 2/5", "**23/20"),
    ("2/3 divided by 4/5", "**5/6"),
    ("simplify 18/24", "**3/4**"),
    ("convert 0.375 to a fraction", "**3/8**"),
    ("is 97 prime", "**97 is prime**"),
    ("is 91 prime", "7 × 13"),
    ("lcm of 12 and 18", "**36**"),
    ("gcd 48 and 36", "**12**"),
    ("log base 2 of 32", "**5**"),
    ("2^10", "**1,024**"),
    ("compound interest on $12,500 at 5% for 3 years", "**$14,470.31**"),
    ("probability of rolling two sixes", "1/36"),
    ("price went from 80 to 92 what percent increase", "**increase of 15%**"),
    ("gradient between (1,2) and (3,8)", "**3**"),
    ("what comes next 1 4 9 16 25", "**36**"),
    ("share 60 in the ratio 2:3", "**24 : 36**"),
    ("long division 743 divided by 6", "**123 remainder 5"),
    ("2024 in roman numerals", "MMXXIV"),
    ("sin 30", "**0.5**"),
])
def test_the_answer_is_right(question, answer):
    assert answer in _said(question)


def test_random_quadratics_solve_to_the_roots_they_were_built_from():
    rng = random.Random(1226)
    for _ in range(200):
        p, q = rng.randint(-12, 12), rng.randint(-12, 12)
        text = f"solve x^2 {-(p + q):+d}x {p * q:+d} = 0"
        said = _said(text).split("**")[1].replace("−", "-")
        assert {int(n) for n in re.findall(r"x = (-?\d+)", said)} == {p, q}, text


def test_random_linear_equations_check_out():
    rng = random.Random(7)
    for _ in range(200):
        a, b, c, d = (rng.choice([n for n in range(-9, 10) if n]) for _ in range(4))
        if a == c:
            continue
        said = _said(f"solve {a}x {b:+d} = {c}x {d:+d}").split("**")[1].replace("−", "-")
        assert Fraction(re.search(r"x = (-?\d+(?:/\d+)?)", said)[1]) == Fraction(d - b, a - c)


@pytest.mark.parametrize("question", [
    "what's the range of my notes from 2024", "what did i write about the area of town", "remind me at 10:30", "notes from the median strip project",
    "what do i need to buy", "call Sam 555 1234", "meeting 12/05 with Priya", "what is the plan for x", "average day at work", "9**9**9**9 = x", "((((((((((x" + "(" * 90,
    "integrate the new login page", "expand on my idea for the garden", "simplify my morning routine", "factor in the cost of paint", "find my notes on chapter 2",
])
def test_words_that_are_not_maths_are_left_alone(question):
    assert _said(question) == ""


CARDS = json.loads((Path(composer_maths.__file__).parent / "data" / "general_maths.json").read_text(encoding="utf-8"))["cards"]


@pytest.mark.parametrize("card", CARDS, ids=lambda c: c["ask"][0])
def test_a_lesson_has_keys_and_an_example_and_house_copy(card):
    assert card["ask"] and all(k == k.lower() for k in card["ask"])
    assert re.search(r"\d", card["answer"]) and "\u2014" not in card["answer"] and "!" not in re.sub(r"\d!", "", card["answer"])


def test_every_equation_a_lesson_works_out_is_true():
    """Each "sum = number" in a lesson is computed again, whichever sums the plain calculator can read."""
    checked = 0
    for card in CARDS:
        for left, right in re.findall(r"(?<![\w²³ⁿ)/.]) ?((?:\d[\d,.]*|[()+×÷−]| )+?) = \**(\d[\d,.]*\d|\d)\b(?![/\d^]| ?[×÷+−/])", card["answer"].replace("**", "")):
            left = re.sub(r"^\d\. ", "", left.strip()).strip(" .").replace(",", "")
            if not re.search(r"\d ?[+×÷−] ?", left) or left[0] in "+×÷−)" or left.count("(") != left.count(")"):
                continue
            value = algebra.polynomial(left.replace("÷", "/")).__getitem__(0).get(0, Fraction(0))
            assert abs(float(value) - float(right.replace(",", ""))) < 0.006, (card["ask"], left, right)
            checked += 1
    assert checked >= 25
