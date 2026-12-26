"""Everyday figure questions, in the many ways they are said, answered with no model.

Each row is (ask, what the bold answer must hold, ...what else the reply must say). The figures were worked by hand or
with plain arithmetic, never read back from the reader under test."""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import composer_figures_said, composer_general, utilities
from tessellate.ai.composer_request import read

#: A Saturday in winter, so London is on GMT and New York five hours behind it.
TODAY = datetime.date(2026, 12, 26)

ASKS = [
    # up and down by a percentage
    ("my rent is 850 and its going up by 4%", "884"),
    ("rent goes up 5 percent from 1200 whats the new amount", "1,260"),
    ("my salary of 32000 gets a 3% raise", "32,960"),
    ("the price was £45 and it dropped by 20%", "£36"),
    ("increase 250 by 12%", "280"),
    ("reduce 640 by 15 percent please", "544"),
    ("my gym fee is 30 a month and it goes up by 10%", "33"),
    ("80 up 25 percent", "100"),
    ("so if 1500 falls by 8% what is it", "1,380"),
    # the percentage, from before and after
    ("was 80 now 60 what percent off", "25%"),
    ("a jacket was £120 and is now £90 what percentage discount is that", "25%"),
    ("price went from 40 to 46 whats the percent increase", "15%"),
    ("it used to be 200 and now its 150, what percentage decrease", "25%"),
    ("what percentage off is it if it was 75 and i paid 60", "20%"),
    # one discount and then another
    ("40% off 80 then another 10% off", "43.20"),
    ("a coat is 150, 20% off and then a further 25% off at the till", "90"),
    ("£60 with 30% off plus an extra 10% off", "£37.80"),
    # tips and splitting
    ("bill is 84 pounds, 10% tip, split 4 ways", "23.10"),
    ("we are 3 people and the meal was 72 with a 15% tip how much each", "27.60"),
    ("split 120 between 5 with a 12.5% tip", "27"),
    ("18% tip on a 55 dollar bill split two ways", "32.45"),
    # vat
    ("add vat to 200", "240", "20%"),
    ("add 15% vat to 340", "391"),
    ("85 plus vat at 20 percent", "102"),
    ("whats 49.99 with 20% vat added", "59.99"),
    # rates
    ("i drove 300 miles on 30 litres whats my miles per litre", "10"),
    ("i drove 350 miles and used 40 litres what is my mpg", "39.8", "UK"),
    ("price per 100g if 750g costs 3", "0.40"),
    ("£2.40 for 600 grams how much is that per 100 grams", "£0.40"),
    ("i earn 15 an hour and work 37.5 hours a week whats that a year", "29,250"),
    ("salary 30000 a year what is that per hour at 40 hours a week", "14.42"),
    ("26000 a year is how much a week", "500"),
    ("£12.50 an hour 20 hours a week how much a month", "£1,083.33"),
    ("45000 a year how much per month", "3,750"),
    # two packs
    ("which is better value 500g for £2 or 750g for £2.70", "750 g", "£0.40", "£0.36"),
    ("6 cans for 3.60 or 10 cans for 5.50 which is cheaper per can", "10 cans", "0.60", "0.55"),
    ("2 litres of milk for 1.60 or 1 litre for 90p which is the better deal", "2 litres", "0.80", "0.90"),
    ("is 1kg for 4 a better deal than 400g for 1.80", "1 kg", "0.40", "0.45"),
    # averages
    ("average of twelve, fifteen and twenty one", "16"),
    ("whats the mean of seven nine and eleven", "9"),
    ("the average of five ten fifteen twenty", "12.5"),
    ("my scores were 70, 80 and 95 what is the average", "81.67"),
    # speed, time, distance
    ("If I drive 210 km in 2 hours 30 minutes, what was my average speed?", "84 km/h"),
    ("i drove 150 miles in 2 hrs 30 mins whats my speed", "60 mph"),
    ("drove 90 km in 1 hour and 15 minutes, average speed", "72 km/h"),
    ("there at 60 mph and back at 40 mph whats the average speed", "48 mph"),
    ("i cycled to work at 30 km/h and came home at 20 km/h average speed for the round trip", "24 km/h"),
    ("how long to drive 180 miles at 60 mph", "3 hours"),
    ("how far will i go in 2 hours 45 minutes at 80 km/h", "220 km"),
    ("what speed do i need to cover 100 miles in 1 hour 40 minutes", "60 mph"),
    ("at 5 km/h how long does 12 km take", "2 hours 24 minutes"),
    ("i ran 10 km in 50 minutes whats my average speed", "12 km/h"),
    # two numbers
    ("two numbers add to 30 and differ by 4", "17 and 13"),
    ("two numbers have a sum of 15 and a product of 56", "8 and 7"),
    ("find two numbers whose sum is 100 and difference is 37", "68.5 and 31.5"),
    ("what two numbers multiply to 24 and add to 11", "8 and 3"),
    # triangles
    ("angles of a triangle are x, 2x and 3x what is x", "x = 30", "60", "90"),
    ("a triangle has angles x x and 2x find the angles", "x = 45", "90"),
    ("the angles in a triangle are 2x 3x and 4x", "x = 20", "40", "60", "80"),
    ("two angles of a triangle are 50 and 60 whats the third", "70"),
    # sums to n and chains
    ("sum of 1 to 100", "5,050"),
    ("whats all the numbers from 1 to 50 added up", "1,275"),
    ("add up the numbers 1 through 20", "210"),
    ("1000 minus 387 and then halve it", "306.5"),
    ("take 45, double it, then add 10", "100"),
    ("start with 200 subtract 50 then divide by 3", "50"),
    ("12 times 12 then take away 44", "100"),
    # interest
    ("simple interest on 2000 at 5% for 3 years", "300"),
    ("compound interest on 1000 at 4% over 2.5 years", "1,103.02"),
    ("£500 at 3 percent compound interest for 4 years", "£562.75"),
    ("whats the simple interest on 5000 at 6% over 2.5 years", "750"),
    # recipes
    ("halve 1 1/3 cups of flour", "2/3 cup"),
    ("double 3/4 cup of sugar", "1 1/2 cups"),
    ("a recipe for 4 needs 200g rice how much for 6", "300g of rice"),
    ("i need it for 6 instead of 4: 1 1/3 cups flour, 2 eggs and 1/2 tsp salt", "2 cups flour", "3 eggs", "3/4 tsp salt"),
    ("halve a recipe with 250g butter, 1 1/2 cups milk and 3 eggs", "125 g butter", "3/4 cup milk", "1 1/2 eggs"),
    ("triple 2 tbsp oil and 1 tsp salt", "6 tbsp oil", "3 tsp salt"),
    # clocks and dates
    ("how long is it from 9:15 to 17:45", "8 hours 30 minutes"),
    ("how many hours between 10pm and 6:30am", "8 hours 30 minutes"),
    ("whats 3:40pm plus 2 hours 35 minutes", "6:15pm"),
    ("what time is it 95 minutes after 22:50", "00:25", "next day"),
    ("a film starts at 7:45pm and lasts 2 hours 20 minutes when does it end", "10:05pm"),
    ("how many days between 3 march and 18 april", "46 days"),
    ("how many weeks between 1 january and 26 february", "8 weeks"),
    ("what day of the week is 14 february", "Sunday", "2027"),
    ("what day is 4 july 2030", "Thursday"),
    # how long at a rate
    ("at 30 pages an hour how long will 240 pages take", "8 hours"),
    ("i read 40 pages a day how many days for a 520 page book", "13 days"),
    ("how long to fill a 200 litre tank at 8 litres a minute", "25 minutes"),
    # ages
    ("tom is 12 and his dad is 3 times as old how old is his dad", "36"),
    ("anna is 5 years older than ben who is 17 how old is anna", "22"),
    ("if i was born in 1990 how old will i be in 2040", "50"),
    ("a is twice as old as b and their ages add to 36", "24 and 12"),
    ("in 5 years sam will be 30 how old is sam now", "25"),
    # units
    ("72 f in c", "22.22"),
    ("how many feet in 2.5 miles", "13,200"),
    ("70 kg in stone and pounds", "11 st 0.3 lb"),
    ("whats 90kg in stones", "14 st 2.4 lb"),
    ("5 foot 11 in cm", "180.34"),
    ("180 cm in feet and inches", "5 ft 10.9 in"),
    ("100 km/h in mph?", "62.14"),
    ("how many mb in 3 gb", "3,000", "1,024"),
    ("12 stone 4 pounds in kg", "78.02"),
    ("10 km in miles", "6.21"),
    ("2000 kcal in kj", "8,368"),
    ("whats 25 celsius in fahrenheit", "77"),
    ("gas mark 4 in celsius", "180", "350"),
    ("what gas mark is 220c", "gas mark 7"),
    ("gas mark 6 to fahrenheit", "400"),
    ("350 f as a gas mark", "gas mark 4"),
    ("2 cups in ml", "473", "500"),
    ("how many ml is 3 tbsp", "44", "45"),
    ("whats 500 ml in cups", "2.11", "2 metric cups"),
    # another city's clock
    ("if its 3pm in london what time is it in new york", "10am"),
    ("its 9am in new york what time is that in london", "2pm"),
    ("3pm london time in tokyo", "00:00", "next day"),
    ("when its 8:30pm in sydney what time is it in london", "9:30am"),
]

NOT_OURS = [
    "how much did i spend on groceries",
    "how long until my exam",
    "how much is my rent",
    "what was my average speed on my run last week",
    "when is my dentist appointment",
    "how old is my mum",
    "how many days until my birthday",
    "what time is my meeting",
    "how much have i saved so far",
    "average of my expenses this month",
    "my rent went up, what did i write about it",
    "how much did the rent go up by",
    "how long did my run take yesterday",
    "what did i pay for 500g of coffee",
    "how many miles did i drive last week",
    "i drove 200 miles last week how much did i spend on petrol",
    "rent is 850 up 4% from 1 may with a 20 admin fee",
    "split 84 between 4 with 10% tip and 5 off",
    "whats the average speed for 200 km",
    "halve the recipe",
    "what time is it in new york",
    "if its 3pm in london what time is it in narnia",
    "how long to drive to london",
    "two numbers add to 10 and multiply to 100",
    "my sister is 3 years older than me",
    "what is 15% of 80",
    "how much did my rent go up if it was 800 before",
    "add 3 eggs to my shopping list",
    "remind me to leave at 3pm plus 20 minutes",
    "angles of a triangle are x, 2x and 90 and 100",
    "Turn these notes into a proper paragraph: moved flat in may / new area quieter / commute longer / garden is great",
]


@pytest.mark.parametrize("ask,bold,also", [(a, b, rest) for a, b, *rest in ASKS], ids=[a for a, *_ in ASKS])
def test_figure_question_is_answered(ask: str, bold: str, also: list[str]) -> None:
    made = composer_general.answer(ask, TODAY)
    if made is None:  # the calculator's own: it reads these whole, and says how
        rows = utilities.answer(ask, datetime.datetime.combine(TODAY, datetime.time(12)))
        text = "".join(str(row[1]) for row in rows or [])
        assert composer_figures_said.calculators(ask) and all(part in text for part in (bold, *also)), text
        return
    assert made.kind == "maths", made
    found = re.search(r"\*\*(.+?)\*\*", made.text)
    assert found and bold in found[1], made.text
    for said in also:
        assert said in made.text, made.text
    assert "\u2014" not in made.text and "!" not in made.text


@pytest.mark.parametrize("ask", NOT_OURS)
def test_left_to_others(ask: str) -> None:
    assert composer_figures_said.answer(read(ask), TODAY) is None
    made = composer_general.answer(ask, TODAY)
    assert made is None or made.kind != "maths" or ask == "what is 15% of 80", made.text


def test_a_pasted_text_is_never_answered_with_a_formula() -> None:
    made = composer_general.answer(NOT_OURS[-1], TODAY)
    assert made is None or "A = " not in made.text and "formula" not in made.text.lower(), made.text


@pytest.mark.parametrize(
    ("question", "figure"),
    [
        ("how long does it take to run 10km at 6 min per km", "1 hour"),
        ("how long to run 5 km at 5:30 per km", "27 minutes 30 seconds"),
        ("how long will a 10 mile run take at 9 minutes a mile", "1 hour 30"),
        ("convert 10km to miles and tell me how long it takes at 6 min per km", "1 hour"),
    ],
)
def test_a_pace_gives_the_time_of_a_run(question, figure):
    made = composer_general.answer(question, datetime.date(2026, 12, 26))
    assert made and figure in made.text, made
