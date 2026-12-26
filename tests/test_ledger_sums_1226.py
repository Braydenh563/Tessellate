"""Everyday sums and conversions told as a story, messily typed, answered with no model. A wrong sum is far worse than
none, so the second table holds asks that must be left alone. Fixed clock."""

from __future__ import annotations

import datetime
import re

import pytest

from tessellate.ai import composer_general

DAY = datetime.date(2026, 12, 26)


def said(question: str) -> str:
    made = composer_general.answer(question, DAY)
    return made.text if made and made.kind == "maths" else ""


# (ask, patterns that must all be in the answer's first line or working)
SUMS = [
    # change from what was handed over
    ("got 4 coffees at £3.20 each and paid with a twenty, what change do i get", [r"£7\.20"]),
    ("bought two sandwiches for £4.50 each and a drink for 1.80, gave them a twenty. change?", [r"£9\.20"]),
    ("3 paperbacks at 8.99 each, i handed over 30 quid how much change", [r"£?3\.03"]),
    ("tickets were 6 adults at £12 and i paid with a hundred pound note, whats my change", [r"£28\b"]),
    ("paid for a £17.35 shop with a fifty, what should i get back", [r"£32\.65"]),
    ("two pints at £5.60 each and a packet of crisps for £1.25, i gave a twenty, whats the change", [r"£7\.55"]),
    ("lunch was 13.40, i gave a tenner and a fiver, change?", [r"1\.60"]),
    ("half a dozen rolls at 45p each, paid with a fiver, what change", [r"£2\.30"]),
    # what is left
    ("i had 200 in the account, spent 45 on petrol and 60 on food, whats left", [r"\b95\b"]),
    ("got paid 980, rent took 525 and the car insurance was 62, how much have i got left", [r"\b393\b"]),
    ("nan gave me 50 quid and i spent 12.99 on a game and 7 on sweets, how much is left", [r"£30\.01"]),
    ("started with a hundred, gave my brother 25 and bought a hat for 18, what do i have left", [r"\b57\b"]),
    ("budget for the party is 150, cake is 35 and balloons are 12, drinks came to 40. whats left over", [r"\b63\b"]),
    ("i earned 420 this week but owe mum 75 and dad 30, whats left for me", [r"\b315\b"]),
    # each one's share
    ("five of us had a meal, came to £112.50, whats each", [r"£22\.50"]),
    ("me and 2 mates got a taxi for 27 quid, how much each", [r"£9\b"]),
    ("me and my 3 flatmates split the £148 electric bill, what do we each pay", [r"£37\b"]),
    ("dinner was 96 and we want to add a £12 tip, split between 4 of us, whats each", [r"\b27\b"]),
    ("bill came to 80 quid plus 10% tip, 4 people, how much each", [r"\b22\b"]),
    ("three of us are going halves on a £75 voucher, what do i owe", [r"£25\b"]),
    ("six of us rented a boat for 210, what does everyone owe", [r"\b35\b"]),
    ("me and 4 others chipped in equally for a leaving present costing £62.50, how much do i send", [r"£12\.50"]),
    # totals
    ("i did 12 hours at £11.50 an hour plus £20 tips, how much did i make", [r"£158\b"]),
    ("3 tins of paint at £18 each and a roller for £7.50, whats the total", [r"£61\.50"]),
    ("four tyres at 72 each plus 25 for fitting, what will that cost me altogether", [r"\b313\b"]),
    ("the car wash is £8 and i go twice a week, how much is that a year", [r"£832\b"]),
    ("gym is 32 a month, what is that a year", [r"\b384\b"]),
    ("my phone contract is £23.50 a month, how much per year", [r"£282\b"]),
    ("childcare is 45 a day, 3 days a week, whats that a week", [r"\b135\b"]),
    ("i pay 1200 a year for insurance, what is that a month", [r"\b100\b"]),
    ("5 nights at £64 a night, what does it come to", [r"£320\b"]),
    ("bought a dozen roses at £1.50 each, how much altogether", [r"£18\b"]),
    ("a quote of £240 plus 20% vat, whats the total", [r"£288\b"]),
    ("the sofa was 600 with 25% off, what do i pay", [r"\b450\b"]),
    ("meal was £54 and i want to tip 15%, whats the total", [r"£62\.10"]),
    ("builder says 800 before vat, vat is 20 percent, whats the total and split between me and my partner whats each", [r"\b960\b", r"\b480\b"]),
    # counting things
    ("i baked 4 trays of 12 cupcakes and sold 31, how many have i got left", [r"\b17\b"]),
    ("there were 6 packs of 8 cans, we drank 19, how many are left", [r"\b29\b"]),
    ("3 boxes of a dozen mince pies plus 7 loose ones, how many altogether", [r"\b43\b"]),
    # shares of a quantity
    ("a 1.5 litre bottle between 6 people, how many ml each", [r"\b250 ?ml"]),
    ("2kg of rice split into 8 bags, how many grams in each", [r"\b250 ?g"]),
    # conversions
    ("im 6 foot 2 and need it in cm for the form", [r"\b18[78]"]),
    ("recipe says 200 degrees but my oven is in farenheit", [r"39[02]"]),
    ("my thermostat says 68 farenheit, what is that in celcius", [r"\b20\b"]),
    ("how far is a half marathon in kilometers, the 13.1 miles one", [r"21\.1"]),
    ("500g of mince in pounds pls", [r"1\.1"]),
    ("the parcel weighs 4 kg and the site wants pounds", [r"8\.8"]),
    ("i drove 120 miles, whats that in km", [r"19[23]"]),
    ("the bag is 10 stone 4, what is that in kg", [r"65(\.\d)?"]),
    ("ive got a 2 litre jug, how many pints is that", [r"3\.5"]),
    ("the film is 2 hours 47 minutes, how many minutes is that", [r"\b167\b"]),
    ("podcast is 95 mins, would it fit on a 90 minute tape", [r"\bno\b|not", r"\b5 minutes"]),
    ("the drive is 3 hours 40, how many minutes is that", [r"\b220\b"]),
    # clock and calendar
    ("i put the roast in at 4:15pm and it takes 2 hours 20 minutes, when is it done", [r"6:35 ?pm"]),
    ("shift starts at 21:30 and lasts 9 and a half hours, what time do i finish", [r"0?7:00"]),
    ("45 days from 10th january 2027 is what date ?", [r"24 February 2027"]),
    ("the trial is 30 days from 15th march 2027 when does it end", [r"14 April 2027"]),
    ("its 9am in london, what time is it for my friend in tokyo", [r"6(:00)? ?pm"]),
    ("meeting is half past 2 in the afternoon in new york, what time is that in london", [r"7:30 ?pm"]),
    ("i had 50, spent 20, then got 10 from dad, whats left", [r"\b40\b"]),
    ("i had £20, sold my old lamp for £15 and spent £8, whats left", [r"£27"]),
    ("if its noon in paris whats the time in sydney", [r"10(:00)? ?pm"]),
    # a second set, written after the reader and scored before any fix (17 of 30, none answered wrongly)
    ('ordered 3 pizzas at £9.99 each and paid with two twenties, whats my change', [r'10\.03']),
    ('my taxi was £14.50 and i gave the driver a twenty, what change should he give me', [r'£5\.50']),
    ('4 of us went bowling, lanes were £32 and shoes £10, how much each', [r'10\.50']),
    ('me and dave split a £45 takeaway, whats my half', [r'22\.50']),
    ('had £500 saved, paid 120 for the bike and 35 for a helmet, what remains', [r'£345']),
    ('the shopping came to 43.20 and i had a £5 voucher off, what do i pay', [r'38\.20']),
    ('2 adults at £15 and 3 kids at £8, how much altogether', [r'£54']),
    ('i worked 7 hours at £10 an hour on saturday and 5 hours at £12 an hour on sunday, what did i earn', [r'£130']),
    ('swimming is £4.20 a go and i go 3 times a week, what does that cost a month', [r'54\.60']),
    ('netflix is £10.99 a month whats that over a year', [r'131\.88']),
    ('we need 5 tables of 8 chairs, how many chairs altogether', [r'\b40\b']),
    ('a box of 24 chocolates shared between 6 of us, how many each', [r'\b4\b']),
    ('3 litres of squash for 12 kids how many ml each', [r'250']),
    ("the hotel is £85 a night and we're staying 3 nights, whats the total", [r'£255']),
    ('train is £23.40 return, i go 4 days a week, what is that a week', [r'93\.60']),
    ('bill is £72 add 12.5% service and split 3 ways, how much each', [r'£27']),
    ('how tall is 172 cm in feet and inches', [r"5 ?(ft|feet|foot|')\s*(7|8)"]),
    ('she says shes 5ft 4, what is that in centimetres?', [r'162|163']),
    ('recipe wants 8 oz of flour, what is that in grams', [r'22[67]']),
    ('my car says 100 kmh in miles per hour please', [r'62']),
    ('its 30 degrees celcius there, what is that in farenheit', [r'86']),
    ('the flight is 7 hours 50 minutes and takes off at 11:15pm, when does it land', [r'7:05 ?am']),
    ('i leave at 8:45 and the drive takes 50 minutes, what time do i get there', [r'9:35']),
    ('its 8pm in london what time is it in los angeles', [r'12(:00)? ?pm|noon']),
    ('3 weeks from 20th december 2026 is what date', [r'10 January 2027']),
    ('i spent 3 hours 10 on the essay and 2 hours on the slides, how many minutes is that', [r'\b310\b']),
]

LEFT_ALONE = [
    "i spent 40 quid on shoes today",
    "ran 5k in 28 minutes",
    "how much did i spend on food",
    "how much is left in my budget",
    "when is my dentist",
    "paid the gas bill, 62 pounds",
    "we had 3 coffees at £3 each this morning",
    "me and 3 mates went to the cinema",
    "how much do i owe sam",
    "how many days until my holiday",
    "what did i write about the 90 day plan",
    "got 4 coffees at £3.20 each, paid with a twenty, and sam gave me 2 back, what change do i get",
    "dinner was 80 for 4 of us but one of us only had a 6 pound starter, whats each",
    "3 bags at £14 each and 2 pots, paid with 50, whats my change",
    "i had 200, spent 45 and lent 2 friends some money, whats left",
    "got paid 900 and spend about a third on rent, whats left",
    "tickets are £12 each, how many can i get",
    "remind me to pay the 40 pounds on friday",
    "the meeting is at 3 and i have 2 kids, can you help",
    "i need to lose 10 pounds before june",
    # each of these was once answered, and wrongly
    "we had 4 coffees at £3 each but i only paid for mine, how much do i owe",
    "me and 3 mates each paid £12, whats the total",
    "i had 3 pints at £5 each and my mate had 2, whats the total",
    "rent is 900 a month split between 3 of us, what do i pay a year",
    "i had £100, bought shoes for £40 and returned a £15 top, whats left",
    "2 nights at £80 a night plus £30 breakfast each day, total?",
    'i bought a coat for £80 last week and its lovely',
    'how much have i spent on the car this year',
]


@pytest.mark.parametrize("ask,patterns", SUMS)
def test_a_story_sum_is_worked(ask, patterns):
    made = said(ask)
    for pattern in patterns:
        assert re.search(pattern, made, re.I), (ask, made)


@pytest.mark.parametrize("ask", LEFT_ALONE)
def test_a_statement_or_an_unsure_sum_is_left_alone(ask):
    made = said(ask)
    assert not made, (ask, made)


#: Units, areas, ages, fuel and choices told with facts (the second set of unseen asks).
MORE = [
    ("How many tablespoons are there in 3/4 of a cup?", r"\b12\b"),
    ("How many seconds are there in a week?", r"604,800"),
    ("how many minutes are there in a day", r"1,440"),
    ("how many ml in a pint of beer in the uk", r"568"),
    ("How many miles is a 10k run?", r"6\.21"),
    ("recipe says 250ml of milk and i only have a cup measure, how many cups is that", r"1\.06 US cups"),
    ("How many square feet are in a room of 4 m by 3.5 m?", r"150\.7"),
    ("someone born on 12 August 1987, how old are they on 1 May 2025?", r"\*\*37\*\*"),
    ("A car uses 6.5 litres per 100km. How many litres for a 340 km trip, and what does it cost at 1.80 per litre?", r"22\.1 litres, costing 39\.78"),
    ("trip is 420 miles, car gets 35 mpg, how many gallons", r"\*\*12 UK gallons"),
    ("petrol is 1.50 a litre and i need 40 litres, whats that", r"\*\*60\.00\*\*"),
    ("job A pays 38000 with a 1 hour commute each way, job B pays 35000 and is a 10 min walk. help me choose", r"Take B"),
    ("a pizza is cut into 8 slices and 3 people eat 2 each, how many are left", r"\*\*2 left\*\*"),
    ("how much is 3/4 cup of butter in grams", r"170\.25"),
    ("how many tablespoons in a stick of butter", r"\*\*8 tablespoons"),
    ("Which is the smallest planet in our solar system, and which is the biggest?", r"Mercury.*Jupiter"),
    ("Should I rent or buy if I'll only be in this city for two years?", r"^\*\*Rent\."),
    ("Should I repair or replace my washing machine? it's 9 years old and the repair is £180", r"^\*\*I'd replace it"),
    ("should i lease or buy a car, i only drive 4000 miles a year and keep cars for ten years", r"^\*\*Buy\."),
    ("laptop or desktop for a student who has to carry it to lectures every day", r"^\*\*Get a laptop"),
    ("gas or induction hob? i have a toddler", r"^\*\*Go for induction"),
    ("train or drive to Edinburgh, i want to get work done on the way", r"^\*\*Take the train"),
    ("did my team win last night", r"match results"),
]


@pytest.mark.parametrize("ask,want", MORE, ids=[ask for ask, _ in MORE])
def test_a_part_read_from_anywhere_in_the_ask(ask: str, want: str) -> None:
    made = composer_general.answer(ask, DAY)
    assert made is not None and re.search(want, made.text, re.S), made and made.text


@pytest.mark.parametrize("ask", [
    "job A pays 38000 and job B pays 35000, help me choose",  # no journey said
    "my car does 45 mpg, how much for 180 miles with 2 stops",  # a figure with no place
    "gas or induction hob?",  # no fact of theirs
    "born 3 march 1990, how old was my dad then at 60",
])
def test_no_pick_and_no_number_without_the_parts(ask: str) -> None:
    made = composer_general.answer(ask, DAY)
    assert made is None or not re.search(r"^\*\*(?:Take|Go|Get|Rent|Buy)|UK gallons|^\*\*\d+\*\* on", made.text), made.text
