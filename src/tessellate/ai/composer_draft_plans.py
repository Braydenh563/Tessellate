"""Packing lists, plans, timetables, essay outlines and blank tables with no model (L-chat-8402).

Each is a starting frame built from the counts, dates and names in the ask; dates are worked out from today.
"""

from __future__ import annotations

import datetime
import functools
import json
import re
from pathlib import Path

from tessellate.ai.composer_draft_letters import Ask, proper, upper_first
from tessellate.ai.composer_draft_verse import shuffled
from tessellate.core.calendar_words import MONTHS_SHORT_LOWER, WEEKDAYS

_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
    "fourteen": 14,
}
_NUMBER = r"(\d{1,3}|" + "|".join(_NUMBER_WORDS) + r")"


def number(ask: Ask, unit: str, default: int, top: int = 60) -> int:
    """The count said before `unit` ("3 exams", "five-day trip"), within 1 and `top`."""
    found = re.search(rf"\b{_NUMBER}[- ](?:[a-z]+ )?{unit}", ask.low)
    if not found:
        return default
    return max(1, min(top, _NUMBER_WORDS.get(found[1]) or int(found[1])))


def _boxes(items) -> str:  # noqa: ANN001
    return "\n".join(f"- [ ] {item}" for item in items)


def _sections(title: str, groups, offer: str = "") -> str:  # noqa: ANN001
    parts = [f"## {title}"] + [f"**{name}**\n\n{_boxes(items)}" for name, items in groups if items]
    return "\n\n".join(parts + ([f"*{offer}*"] if offer else []))


def table(head, rows) -> str:  # noqa: ANN001
    lines = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows])


def _day(date: datetime.date) -> str:
    return f"{date.day} {date:%b}"


# -- packing ------------------------------------------------------------------

_BASICS = (
    ("Documents and money", ["ID or passport", "Wallet, cards and some cash", "Tickets and booking details", "Travel insurance details"]),
    ("Clothes", ["Underwear and socks", "Tops", "Trousers or shorts", "Sleepwear", "A warm layer", "Comfortable shoes"]),
    ("Toiletries and health", ["Toothbrush and toothpaste", "Deodorant", "Medication", "Small first aid kit"]),
    ("Electronics", ["Phone and charger", "Headphones", "Power bank"]),
)
_PACKING = {
    "beach": (
        r"beach|seaside|coast|island|tropical",
        ["Swimwear", "Sunscreen", "Sunglasses and hat", "Beach towel", "Thongs or sandals", "Water bottle", "A book", "After-sun lotion"],
    ),
    "city": (
        r"city|sightseeing|weekend away",
        ["Walking shoes you've already worn in", "Day bag", "One smarter outfit", "Umbrella", "Water bottle", "Transit card or app"],
    ),
    "hiking": (
        r"hik|trek|bushwalk|walking trip",
        [
            "Worn-in boots",
            "Rain jacket",
            "Map and offline directions",
            "Water (at least 2 litres)",
            "Snacks",
            "Sun protection",
            "Head torch",
            "Tell someone your route",
        ],
    ),
    "camping": (
        r"camp",
        [
            "Tent, pegs and mallet",
            "Sleeping bag and mat",
            "Torch or lantern",
            "Stove, fuel and lighter",
            "Cooking pot and utensils",
            "Water containers",
            "Insect repellent",
            "Rubbish bags",
        ],
    ),
    "winter": (
        r"winter|snow|ski|cold",
        ["Thermal top and bottoms", "Warm coat", "Gloves, scarf and beanie", "Waterproof boots", "Thick socks", "Lip balm and moisturiser"],
    ),
    "business": (
        r"business|work trip|conference",
        [
            "Laptop and charger",
            "Smart outfit for each day",
            "Smart shoes",
            "Meeting notes and agenda",
            "Business cards",
            "Iron-free shirt as a spare",
        ],
    ),
    "baby": (
        r"baby|infant|newborn|nappy|diaper",
        [
            "Nappies, two more a day than usual",
            "Wipes and nappy cream",
            "Change mat",
            "Bottles or feeding supplies",
            "Spare outfits",
            "Bibs and muslins",
            "Dummy and comforter",
            "Baby carrier or pram",
            "Infant pain relief and thermometer",
        ],
    ),
}


_COLD = r"\b(?:iceland|norway|finland|sweden|lapland|alaska|greenland|canada|russia|siberia|antarctica|patagonia|scotland|alps)\b"
_WARM = r"\b(?:bali|thailand|hawaii|maldives|fiji|caribbean|jamaica|cuba|barbados|dubai|egypt|goa|sri lanka|philippines|mauritius|seychelles|cancun|vietnam|indonesia|malaysia|singapore|ibiza|majorca|mallorca|tenerife|canary islands|florida)\b"


def proper_place(ask: Ask) -> str:
    found = re.search(f"{_COLD}|{_WARM}", ask.low)
    return found[0].title() if found else ""


def _climate(low: str) -> str:
    """What a place is packed for when nothing else was said: the cold ones all year but high summer, the hot ones for the beach."""
    if re.search(_COLD, low) and not re.search(r"\b(?:june|july|august)\b", low):
        return "winter"
    return "beach" if re.search(_WARM, low) else ""


def packing(ask: Ask, today: datetime.date) -> str:
    kinds = [k for k, (pattern, _) in _PACKING.items() if ask.has(pattern)]
    if not kinds and (climate := _climate(ask.low)):
        kinds = [climate]
    days = number(ask, "(?:day|night)", 0)
    groups = [
        (
            f"For the {k}"
            if k not in ("baby", "business", "winter")
            else {"baby": "For the baby", "business": "For work", "winter": "For the cold"}[k],
            _PACKING[k][1],
        )
        for k in kinds
    ]
    basics = [(name, [f"{i} x {min(days + 1, 10)}" if i == "Underwear and socks" and days else i for i in items]) for name, items in _BASICS]
    title = _packed_for(ask, kinds) + (f", {days} days" if days else "")
    return _sections(title, groups + basics, "Tell me how long you're away or what you'll be doing and I'll fit it closer.")


def _packed_for(ask: Ask, kinds: list[str]) -> str:
    place = ask.find(r"\bfor (?!a\b|an\b|the\b|my\b)((?-i:[A-Z])[\w']{1,20})\b") or proper_place(ask) or ask.find(r"\b(?:trip|holiday|going) to (?:the )?(?!beach\b)((?-i:[A-Z])[\w']{1,20}(?: (?-i:[A-Z])[\w']{1,20})?)")
    if place:
        return f"Packing list for {place}"
    trip = f"a {kinds[0]} trip" if kinds else "your trip"
    return f"Packing list for {'travelling with a baby' if trip == 'a baby trip' else trip}"


# -- trips, workouts, study ---------------------------------------------------


@functools.lru_cache(maxsize=1)
def _places() -> dict[str, dict]:
    return json.loads((Path(__file__).parent / "data" / "general_places.json").read_text(encoding="utf-8"))["places"]


def _sights(place: str) -> dict | None:
    return _places().get(place.lower().strip())


def things_to_do(place: str) -> str:
    """What there is to see in a city it knows, "" for any other."""
    seen = _sights(place)
    if not seen:
        return ""
    return (f"## Things to do in {proper_title(place)}\n\n" + "\n".join(f"- {s}" for s in seen["see"]) + f"\n\n**Eat:** {seen['eat']}.\n\n**Out of town:** {seen['out']}.\n\n"
            "*Say how many days you have and I'll lay them out. Check opening times before you go.*")


_TO_SEE = re.compile(r"\b(?:things|stuff|what|places|sights|somewhere)\b.*?\b(?:do|see|visit)\b.*? (?:in|around) (?P<place>[a-z][a-z ]{2,14}?)(?: (?:this|next|in|on|at|for|with|when|please)\b.*)?$", re.I)


_WEEKEND = re.compile(r"^(?:(?:plan|plan me|give me|help me plan) )?(?:a |the |my |our )?(?:long |short |city )?(?:weekend|break|trip) (?:away )?(?:in|to) (?P<place>[a-z][a-z ]{2,14}?)(?: (?:this|next|in|on|for|with|itinerary|please)\b.*)?$", re.I)


def to_see(ask: Ask) -> str:
    """"what is there to do in york": the city's sights, or "" when nothing here knows the place."""
    said = ask.low.strip(" ?.!")
    found = _TO_SEE.search(said) or _WEEKEND.match(said)
    if not found or ask.has(r"\b(?:my|notes?|did)\b") or not (seen := _sights(found["place"])):
        return ""
    if ask.has(r"\b(?:days?|weekend)\b"):
        return _city_days(found["place"], number(ask, "(?:day|night)", 2, 14), seen, ask)
    return things_to_do(found["place"])


def proper_title(place: str) -> str:
    return " ".join(upper_first(w) if w not in ("de", "of", "on", "the") else w for w in place.lower().split())


def _city_days(place: str, days: int, seen: dict, ask: Ask) -> str:
    """The city's own sights, two a day and the best first; a day out of town once there are four, and a last one short enough to leave on."""
    see, rows = list(seen["see"]), []
    away = min(4, days - 1) if days > 3 else 0
    evenings = (f"Dinner: try {seen['eat']}", "A walk past the lit-up middle of town, then dinner", "A show, live music or a quiet bar", "Dinner where you liked the look of it")
    for n in range(1, days + 1):
        if n == days > 3:
            rows.append((f"{n}, leave", see.pop(0) if see else "Back to the place you liked best", "Pack, and one last coffee", "Head home"))
            continue
        if n == away or not see:
            rows.append((n, seen["out"] if n == away else "Back to the place you liked best", "Out all day" if n == away else "Shops, a cafe and no plan", evenings[(n - 1) % 4]))
            continue
        rows.append((n, see.pop(0), see.pop(0) if see else "A slow lunch and a wander", evenings[(n - 1) % 4]))
    cold = ask.has(r"\b(?:december|january|february|november|winter)\b")
    left = f"\n\nIf it rains, or you have time over: {'; '.join(see[:3])}." if see else ""
    return (f"## {days} {'day' if days == 1 else 'days'} in {proper_title(place)}\n\n{table(('Day', 'Morning', 'Afternoon', 'Evening'), rows)}{left}"
            + ("\n\nIt gets dark early then, so do the outdoor half first and keep the indoor one for after lunch." if cold else "")
            + "\n\n*Tell me what you like and I'll swap days around; check opening times before you book.*")


def trip(ask: Ask, today: datetime.date) -> str:
    days = number(ask, "(?:day|night)", 7 if ask.has(r"\bweek\b") else 3, 14)
    place = ask.find(r"\b(?:to|in|around|of) (?!a |the |my )([A-Za-z][\w'-]{2,20}(?: (?-i:[A-Z])[\w'-]{1,20})?)") or ask.find(
        r"\b([A-Z][a-z]{2,20}) (?:trip|itinerary|holiday)\b"
    )
    if known := next((p for p in _places() if ask.has(rf"\b(?:to|in|around|of) {p}\b|\b{p} (?:trip|itinerary|holiday)\b")), ""):
        return _city_days(known, days, _places()[known], ask)
    place = upper_first(place) if place else "your destination"
    middle = [
        ("The big sight", "Start early at the one thing you most want to see", "Lunch nearby", "A neighbourhood walk and dinner"),
        ("Culture", "A museum or gallery", "A market or food hall", "Live music, a show or a quiet bar"),
        ("Outdoors", "A park, waterfront or lookout", "A long lunch", "Watch the sunset somewhere high"),
        ("Day trip", "Train or bus to a nearby town", "Explore on foot", "Back for a relaxed dinner"),
        ("Slow day", "Sleep in and find a good cafe", "Shopping or anywhere you skipped", "Try the dish the place is known for"),
    ]
    rows = [("1, arrive", "Travel in and drop your bags", "A first walk near where you're staying", "An easy dinner close by")]
    rows += [(f"{n}, {middle[(n - 2) % 5][0].lower()}", *middle[(n - 2) % 5][1:]) for n in range(2, days)]
    if days > 1:
        rows.append((f"{days}, leave", "Breakfast and pack", "One last short stop", "Head home"))
    return (
        f"## {days} days in {place}\n\n{table(('Day', 'Morning', 'Afternoon', 'Evening'), rows)}\n\n*Tell "
        f"me what you like and I'll swap days around; check opening times before you book.*"
    )


#: (move, how to do it), hard and easier by turns so one follows another without a rest.
_MOVES = (
    ("Marching or jogging on the spot", "knees up, arms swinging"), ("Squats", "sit back, chest up, heels down"), ("Push-ups", "on your knees or against a wall if you need to"), ("Glute bridges", "lie down, lift your hips, squeeze at the top"),
    ("Reverse lunges", "step back, one leg then the other"), ("Plank", "elbows under shoulders, hips level"), ("Star jumps", "or step side to side"), ("Dead bug", "on your back, opposite arm and leg out"), ("Mountain climbers", "slow is fine"), ("Side plank", "half the time each side"),
)


def _by_the_clock(ask: Ask) -> str:
    """One session to do now, in the minutes there are."""
    found = re.search(r"\b(\d{1,2})[- ]?(?:min|mins|minutes?)\b", ask.low)
    minutes = max(4, min(60, int(found[1]))) if found else 0
    if not minutes:
        return ""
    warm = 1 if minutes <= 12 else 3
    work = minutes - 2 * warm
    rounds = max(1, round(work / 8)) if work >= 8 else 1
    count = min(len(_MOVES), max(3, work // rounds))
    rows = [f"{i}. **{name}**: {how}" for i, (name, how) in enumerate(_MOVES[:count], 1)]
    return (f"## {minutes} minutes, no kit\n\n**Warm up, {warm} min:** march on the spot, circle your arms, a few slow squats.\n\n**Then {'once' if rounds == 1 else f'{rounds} times'} through:** 40 seconds on, 20 seconds off.\n\n" + "\n".join(rows)
            + f"\n\n**Cool down, {warm} min:** slow walk, then stretch your legs, hips and chest.\n\nYou should be able to say a sentence while you do it. Stop if anything hurts sharply.")


def workout(ask: Ask, today: datetime.date) -> str:
    if (made := _by_the_clock(ask)) and not ask.has(r"\b(?:week|days?|plan)\b"):
        return made
    days = number(ask, "(?:day|session|time)s?", 3, 6)
    if ask.has(r"\brun|5k|10k|marathon"):
        sessions = [
            ("Easy run", "25 to 30 minutes at talking pace"),
            ("Intervals", "5 min easy, 6 x 2 min fast with 2 min walk, 5 min easy"),
            ("Long run", "Add 5 minutes each week"),
            ("Recovery jog", "20 minutes, very gentle"),
            ("Tempo run", "20 minutes comfortably hard"),
            ("Cross-train", "Cycle or swim for 30 minutes"),
        ]
    else:
        sessions = [
            ("Full body A", "Squats, push-ups, rows, plank: 3 sets of 8 to 12"),
            ("Cardio", "30 minutes brisk walk, cycle or swim"),
            ("Full body B", "Lunges, shoulder press, glute bridge, dead bug: 3 sets of 8 to 12"),
            ("Upper body", "Push-ups, rows, presses, curls: 3 sets"),
            ("Lower body", "Squats, deadlifts, step-ups, calf raises: 3 sets"),
            ("Easy day", "Yoga or a long walk"),
        ]
    spread = {1: [0], 2: [0, 3], 3: [0, 2, 4], 4: [0, 1, 3, 4], 5: [0, 1, 2, 3, 4], 6: [0, 1, 2, 3, 4, 5]}[days]
    rows = []
    for i, name in enumerate(WEEKDAYS):
        rows.append((name, *sessions[spread.index(i)]) if i in spread else (name, "Rest", "Stretch or a gentle walk"))
    return (
        f"## Workout week, {days} days\n\n{table(('Day', 'Session', 'What to do'), rows)}\n\nWarm up for 5 minutes "
        f"first, and add a little weight or time each week.\n\n*Tell me your goal or equipment and I'll change it.*"
    )


#: Subjects people sit exams in, for "maths biology and history" typed with no commas.
_TAUGHT = ("maths", "math", "english", "biology", "chemistry", "physics", "history", "geography", "french", "spanish", "german", "latin", "economics", "business studies", "psychology", "sociology", "statistics", "computer science", "religious studies", "law", "accounting", "philosophy", "politics", "art", "music")


def _subjects(ask: Ask, count: int) -> list[str]:
    said = ask.find(r"\b(?:for|in|on|covering) ((?:[a-z ]{3,25}, ?){0,8}[a-z ]{3,25}(?:,? and [a-z ]{3,25}))")
    said = re.split(r"\s+(?:over|in|across|during)\b", said)[0]
    known = [s for s in _TAUGHT if re.search(rf"\b{s}\b", ask.low)]
    if known:
        return [upper_first(proper(s)) for s in sorted(known, key=ask.low.index)]
    if one := study_subject(ask.low):
        return [upper_first(one)]
    names = [upper_first(proper(s.strip())) for s in re.split(r",| and ", said) if s.strip() and not re.search(r"\d|exam|week|my |test", s)]
    return names if len(names) > 1 else [f"Exam {i}" for i in range(1, count + 1)]


_ONE_SUBJECT = re.compile(r"\b(?:timetable|plan|schedule|revise|study|revision) for (?:the |my )(?P<x>(?!(?:exams|tests|finals|week|weekend|next|coming)\b)[a-z][a-z' -]*?)(?: (?:exam|test|final))?(?= on \d|[ ?.!]*$)", re.I)
_ON = re.compile(r"\b(?P<d>\d{1,2})(?:st|nd|rd|th)? (?:of )?(?P<m>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*(?:,? (?P<y>20\d{2}))?\b", re.I)


def study_subject(low: str) -> str:
    """The one exam a study plan is for: "a study plan for the mid sem" is for the mid sem."""
    found = _ONE_SUBJECT.search(low)
    return found["x"] if found else ""


def day_named(text: str, today: datetime.date) -> datetime.date | None:
    """The first day still ahead that a text writes out: "exam on 12 January", this year's or the next."""
    for found in _ON.finditer(text):
        month = MONTHS_SHORT_LOWER.index(found["m"].lower()) + 1
        for year in [int(found["y"])] if found["y"] else [today.year, today.year + 1]:
            try:
                day = datetime.date(year, month, int(found["d"]))
            except ValueError:
                continue
            if day > today:
                return day
    return None


def _by_day(named: list[str], days: int, today: datetime.date) -> str:
    """Two blocks a day, each exam in turn: learn, then practise, then papers, with every seventh day free."""
    stages = ("Learn the topics you know least", "Test yourself, then fix the gaps", "Past paper under time")
    rows, block, working = [], 0, [d for d in range(days) if d % 7 != 6]
    for day in range(days):
        date = today + datetime.timedelta(days=1 + day)
        when = f"{date:%a} {_day(date)}"
        if day not in working:
            rows.append((when, "Rest", "Rest"))
            continue
        stage = stages[min(2, working.index(day) * 3 // len(working))]
        pair = [named[(block + i) % len(named)] for i in range(2)]
        block += 2
        rows.append((when, f"{pair[0]}: {stage.lower()}", f"{pair[-1]}: {stage.lower()}"))
    return (f"## Study timetable, {days} days\n\n{table(('Day', 'First block', 'Second block'), rows)}\n\nEach block is two lots of 50 minutes with a 10-minute break. Keep the last evening light, and sleep.\n\n"
            "*Tell me the topics and I'll put them in, hardest first.*")


_STUDY_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")


def _to_study(ask: Ask) -> list[str]:
    """The subjects named, or "Topic 1" to as many topics as they said there are."""
    named = _subjects(ask, number(ask, "(?:exam|subject|test|paper)", 3, 12))
    topics = number(ask, "(?:topic|chapter|module|unit)s?", 0, 12) if re.search(r"\b(?:topic|chapter|module|unit)s?\b", ask.low) else 0
    return [f"Topic {i}" for i in range(1, topics + 1)] if topics and named[0].startswith("Exam ") else named


def _hours_a_day(ask: Ask, days: int) -> str:
    """The time they said they have, in blocks and in all."""
    found = ask.find(r"\b(\d{1,2}) hours? (?:a|per|each) day\b")
    working = days - days // 7
    return f"\n\nAt {found} hours a day, give each of the two blocks half: about {int(found) * working} hours over the {days} days." if found else ""


def study(ask: Ask, today: datetime.date) -> str:
    weeks = number(ask, "week", 4, 16)
    days = number(ask, "day", 0, 21) or (weeks * 7 if weeks < 3 else 0) or 7 * bool(re.search(r"\bnext week\b", ask.low))
    named = _to_study(ask)
    if on := day_named(ask.low, today):
        left = (on - today).days - 1
        days, weeks = left if left <= 21 else 0, min(16, max(1, left // 7))
    if days:
        return _by_day(named, days, today) + _hours_a_day(ask, days)
    rows = []
    for week in range(weeks):
        start = today + datetime.timedelta(days=1 + 7 * week)
        last = week == weeks - 1
        each = max(2, -(-len(named) // max(1, weeks - 1)))
        focus = [named[(week * each + i) % len(named)] for i in range(min(each, len(named)))]
        task = (
            "Past papers under time, then weak spots"
            if last
            else "Past papers and gap filling"
            if week >= weeks * 2 // 3
            else "Learn and summarise the topics"
            if week < max(1, weeks // 3)
            else "Active recall and practice questions"
        )
        rows.append((week + 1, f"{_day(start)} to {_day(start + datetime.timedelta(days=6))}", ", ".join(named if last else focus), task))
    size = len(named)
    each = [(day, named[2 * i % size], named[(2 * i + 1) % size] if size > 1 else "Practice questions") for i, day in enumerate(_STUDY_DAYS)]
    daily = f"Each week:\n\n{table(('Day', 'First 50 minutes', 'Second, after 10 minutes off'), [*each, ('Sunday', 'Off', 'Off')])}"
    return (
        f"## Study timetable, {weeks} weeks\n\n{table(('Week', 'Dates', 'Focus', 'Work'), rows)}\n\n{daily}\n\n*Tell "
        f"me your exam dates and I'll order it around them.*"
    )


# -- home and food ------------------------------------------------------------

#: (dinner, vegetarian, what to buy by aisle)
_MEALS = (
    ("Vegetable stir-fry with rice", True, "rice,broccoli,capsicum,carrots,soy sauce"),
    ("Tomato and basil pasta", True, "pasta,tinned tomatoes,basil,parmesan"),
    ("Chickpea curry", True, "chickpeas,curry paste,coconut milk,spinach,rice"),
    ("Lentil soup and bread", True, "red lentils,carrots,onions,stock,bread"),
    ("Veggie tacos", True, "tortillas,black beans,lettuce,tomatoes,cheese"),
    ("Mushroom risotto", True, "arborio rice,mushrooms,stock,parmesan"),
    ("Frittata and salad", True, "eggs,spinach,feta,salad leaves"),
    ("Roast vegetable couscous", True, "couscous,pumpkin,capsicum,feta"),
    ("Roast chicken and potatoes", False, "chicken,potatoes,lemons,green beans"),
    ("Spaghetti bolognese", False, "beef mince,spaghetti,tinned tomatoes,onions"),
    ("Salmon, rice and greens", False, "salmon,rice,bok choy,lemons"),
    ("Chicken wraps", False, "chicken,wraps,lettuce,yoghurt"),
    ("Sausage tray bake", False, "sausages,potatoes,onions,capsicum"),
    ("Beef tacos", False, "beef mince,tortillas,lettuce,tomatoes,cheese"),
)


def meals(ask: Ask, today: datetime.date) -> str:
    veg = ask.has(r"\bveg(?:etarian|an|gie)\b")
    pool = [m for m in _MEALS if m[1] or not veg]
    if ask.has(r"\bvegan\b"):
        pool = [m for m in pool if not re.search(r"cheese|feta|parmesan|eggs", m[2])]
    days = number(ask, "day", 7, 7)
    week = shuffled(pool, ask.seed, ask.low)
    week = [week[i % len(week)] for i in range(days)]
    rows = [(WEEKDAYS[i], meal[0]) for i, meal in enumerate(week)]
    shop = sorted({item for meal in week for item in meal[2].split(",")})
    extras = (
        "Breakfast and lunch basics: oats, fruit, milk, bread, eggs, salad things."
        if not ask.has(r"\bvegan\b")
        else "Breakfast and lunch basics: oats, fruit, plant milk, bread, hummus, salad things."
    )
    return (
        f"## Meal plan for {days} days\n\n{table(('Day', 'Dinner'), rows)}\n\n**Shopping "
        f"list**\n\n{_boxes(upper_first(i) for i in shop)}\n\n{extras}\n\n*Tell me what you don't eat and I'll swap meals.*"
    )


def moving(ask: Ask, today: datetime.date) -> str:
    groups = [
        (
            "Six weeks before",
            [
                "Give notice or confirm your settlement date",
                "Book removalists or a van",
                "Start using up the freezer and pantry",
                "Sell or donate what you won't take",
            ],
        ),
        (
            "Two to four weeks before",
            [
                "Arrange power, gas, water and internet at both homes",
                "Redirect mail and update your address",
                "Collect boxes, tape and markers",
                "Pack the things you rarely use",
            ],
        ),
        (
            "The week before",
            [
                "Label every box by room",
                "Pack an essentials bag: chargers, medication, kettle, toiletries, a change of clothes",
                "Defrost the fridge",
                "Confirm times with the movers",
            ],
        ),
        (
            "Moving day",
            [
                "Photograph meter readings and the empty rooms",
                "Check every cupboard",
                "Keep keys and documents on you",
                "Make up the beds first at the new place",
            ],
        ),
    ]
    return _sections("Moving house checklist", groups, "Tell me your moving date and I'll put real dates on each stage.")


def cleaning(ask: Ask, today: datetime.date) -> str:
    groups = [
        ("Every day", ["Make the bed", "Wash up or run the dishwasher", "Wipe the benches", "Ten-minute tidy before bed"]),
        (
            "Weekly",
            [
                "Monday: bathroom",
                "Tuesday: dust and tidy the living room",
                "Wednesday: kitchen and fridge",
                "Thursday: washing",
                "Friday: floors",
                "Weekend: sheets and towels",
            ],
        ),
        (
            "Monthly",
            ["Clean the oven and microwave", "Windows and mirrors", "Wipe skirting boards, switches and door handles", "Clear one drawer or shelf"],
        ),
    ]
    return _sections("Cleaning plan", groups, "Tell me your rooms or how much time you have and I'll trim it.")


def chores(ask: Ask, today: datetime.date) -> str:
    said = ask.find(r"\bfor ((?:[A-Z][a-z]{1,20},? (?:and )?){1,8}[A-Z][a-z]{1,20})")
    people = [p for p in re.split(r",| and |\s+", said) if p and p != "and"] or [
        f"Person {i}" for i in range(1, number(ask, "(?:people|person|kid|children|flatmate|housemate)", 3, 8) + 1)
    ]
    jobs = ["Dishes", "Bins", "Vacuuming", "Bathroom", "Laundry", "Cooking", "Tidy the living room", "Water the plants"]
    rows = [(job, *[people[(i + d) % len(people)] for d in range(7)]) for i, job in enumerate(jobs)]
    return (
        f"## Chore chart\n\n{table(('Chore', *[d[:3] for d in WEEKDAYS]), rows)}\n\n*Jobs rotate each day; tell me if your chores are different.*"
    )


def _money_rows(income: float) -> list:
    share = (
        ("Rent or mortgage", 30),
        ("Bills and utilities", 8),
        ("Groceries", 12),
        ("Transport", 8),
        ("Eating out and fun", 15),
        ("Other wants", 7),
        ("Savings", 20),
    )
    return [(name, f"{pct}%", f"${income * pct / 100:,.0f}" if income else "", "") for name, pct in share]


def budget(ask: Ask, today: datetime.date) -> str:
    said = ask.find(r"[$£€]?\b(\d{1,3}(?:,\d{3})+|\d{3,7})\b")
    income = float(said.replace(",", "")) if said else 0.0
    period = "week" if ask.has(r"\bweek") else "fortnight" if ask.has(r"\bfortnight") else "month"
    head = ("Category", "Share", f"Planned per {period}", "Spent")
    lead = f"Income: ${income:,.0f} a {period}." if income else f"Income per {period}: [amount]."
    return f"## Budget\n\n{lead}\n\n{table(head, _money_rows(income))}\n\n*These shares are a starting point; change them to match your real costs.*"


def habits(ask: Ask, today: datetime.date) -> str:
    count = number(ask, "habit", 5, 15)
    days = number(ask, "day", 7, 14)
    said = ask.find(r"\b(?:tracking|for) ((?:[a-z ]{3,20}, ?){0,8}[a-z ]{3,20} and [a-z ]{3,20})")
    names = [upper_first(n.strip()) for n in re.split(r",| and ", said) if n.strip()] or [f"Habit {i}" for i in range(1, count + 1)]
    head = ("Habit", *([d[:3] for d in WEEKDAYS] if days == 7 else range(1, days + 1)))
    return f"## Habit tracker\n\n{table(head, [(n, *[''] * days) for n in names])}\n\n*Tick a box each day you do it.*"


def planner(ask: Ask, today: datetime.date) -> str:
    monday = today + datetime.timedelta(days=7 - today.weekday())
    rows = [(f"{WEEKDAYS[i][:3]} {_day(monday + datetime.timedelta(days=i))}", "", "", "") for i in range(7)]
    return (
        f"## Week of {_day(monday)}\n\n{table(('Day', 'Morning', 'Afternoon', 'Evening'), rows)}\n\n**Top three this week**\n\n{_boxes(['', '', ''])}"
    )


def routine(ask: Ask, today: datetime.date) -> str:
    night = ask.has(r"\bnight|evening|bedtime|sleep")
    start = ask.time()
    steps = (
        [
            "Put the phone on charge outside the bedroom",
            "Tidy for ten minutes",
            "Lay out tomorrow's clothes and bag",
            "Wash and brush your teeth",
            "Read or stretch for 20 minutes",
            "Lights out",
        ]
        if night
        else [
            "Get up without snoozing",
            "Drink a glass of water",
            "Open the curtains and get some light",
            "Move for ten minutes",
            "Shower and dress",
            "Eat breakfast",
            "Pick the one thing that matters today",
        ]
    )
    title = "Evening routine" if night else "Morning routine"
    lead = f"\n\nStart at {start}." if start else ""
    return (
        f"## {title}{lead}\n\n"
        + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
        + "\n\n*Start with three of these and add the rest once they stick.*"
    )


_KIDS = re.compile(r"\b(?:(?P<n>\d{1,2}|a couple of|some) )?(?P<age>\d{1,2})[- ]year[- ]olds?\b|\b(?:kids?|children|toddlers?)(?:'?s)?\b")


def _kids_party(ask: Ask, found: re.Match) -> str:
    """A party for children: two hours, food they eat, games that need nothing, and what each part costs of the budget."""
    count, age = int(found["n"]) if (found["n"] or "").isdigit() else 0, int(found["age"] or 0)
    said = ask.find(r"[$£€]\s?(\d{2,5})\b") or ask.find(r"\bbudget (?:is |of |about )?(\d{2,5})\b") or ask.find(r"\b(?:for|under|with) (\d{3,5})\b")
    sign = next((s for s in "$£€" if s in ask.text), "")
    money = int(said) if said else 0
    games = ["Musical statues", "Pass the parcel, a small sweet in each layer", "Treasure hunt with six clues", "Pin the tail, or a drawing of the theme"] if age < 9 else ["Scavenger hunt in teams", "Make your own pizza", "Quiz with silly prizes", "Film or games console for the last half hour"]
    groups = [("Two weeks before", ["Pick a two hour slot, late morning or early afternoon", f"Invite {f'{count} children' if count else 'the children'} and ask each parent about allergies", "Ask one other adult to help"]),
              ("The day before", ["Make sandwiches, fruit sticks and popcorn; ice the cake", "Wrap the parcel and fill the party bags", "Clear the room and put away anything breakable"]),
              ("On the day", ["0:00 Arrive, stickers and free play", f"0:20 {games[0]}, then {games[1][:1].lower()}{games[1][1:]}", f"1:00 Food and cake, then {games[2][:1].lower()}{games[2][1:]}", "1:50 Party bags, coats and home"])]
    shares = (("Food and cake", 0.4), ("Games and craft", 0.2), ("Party bags", 0.25), ("Decorations", 0.15))
    spend = f"\n\n**Where {sign}{money} goes**\n\n{table(('For', 'About'), [(name, f'{sign}{round(money * share)}') for name, share in shares])}" if money else ""
    kids = f"{count} " if count else ""
    who = f"{age}-year-olds" if age else "children"
    return f"{_sections(f'Party plan: {kids}{who}', groups, '')}".rstrip() + f"{spend}\n\nTwo hours is plenty at this age, and one spare game saves the day if something finishes early."


def party(ask: Ask, today: datetime.date) -> str:
    if young := _KIDS.search(_counted_words(ask.low)):
        return _kids_party(ask, young)
    who = ask.find(r"\b([A-Z][a-z]{1,20})'s\b") or ask.find(r"\bfor (?:my )?(?!a\b|an\b|the\b|\d)([A-Za-z]{2,20}(?: (?:friend|son|daughter))?)\b")
    kind = next((k for k in ("birthday", "engagement", "farewell", "housewarming", "christmas", "graduation", "dinner") if ask.has(k)), "")
    guests = number(ask, "(?:people|guest|kid)", 0, 500)
    groups = [
        (
            "Three weeks before",
            [
                "Pick the date, time and place",
                "Set a budget",
                f"Write the guest list{f' ({guests} people)' if guests else ''} and send invitations",
                "Choose a theme if you want one",
            ],
        ),
        ("One week before", ["Chase replies and ask about allergies", "Plan food and drinks", "Sort music", "Buy decorations and tableware"]),
        (
            "The day before",
            [
                "Shop for fresh food and ice",
                "Make what can be made ahead",
                "Charge the speaker and camera",
                "Clear space and set out chairs and bins",
            ],
        ),
        ("On the day", ["Decorate", "Put drinks on ice", "Greet people and introduce them", "Do the cake or toast after food"]),
    ]
    title = f"{upper_first(who) + chr(39) + 's ' if who and who.title() not in WEEKDAYS else ''}{kind + ' ' if kind else ''}party plan"
    return _sections(upper_first(title), groups, "Tell me the date, numbers and budget and I'll tighten it.")


def _counted_words(low: str) -> str:
    """"eight 6 year olds" with every number a figure."""
    names = {w: str(i) for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
    return re.sub(rf"\b({'|'.join(names)})\b", lambda m: names[m[1]], low)


def _timed(shares: tuple, length: int) -> list[int]:
    """Whole minutes for each part that add up to the length asked for."""
    minutes = [max(1, round(length * share)) for _name, share in shares]
    minutes[max(range(len(minutes)), key=lambda i: minutes[i])] += length - sum(minutes)
    return minutes


def _standup(ask: Ask) -> str:
    length = number(ask, "(?:minute|min)", 15, 60)
    parts = (("Start on time, whoever is here", 0.07), ("Each person: done since last time, doing next, anything stuck", 0.67), ("Who helps with what is stuck", 0.19), ("Anything everyone needs to know", 0.07))
    rows = [(name, f"{m} min") for (name, _s), m in zip(parts, _timed(parts, length))]
    return f"## Standup agenda\n\n**Length:** {length} minutes\n\n{table(('Item', 'Time'), rows)}\n\nKeep each person to about a minute. Anything that needs a discussion gets a name and a time after the standup."


def agenda(ask: Ask, today: datetime.date) -> str:
    if ask.has(r"\bstand-?up\b|\bscrum\b"):
        return _standup(ask)
    topic = ask.find(r"\b(?:about|on|for|to discuss) (?:a |the |our |my )?(.{3,60}?)(?= meeting| on \w+day|$)")
    topic = re.sub(r"(?i)\bmeeting\b", "", topic).strip()
    topic = "" if topic.title() in WEEKDAYS or topic.lower() in ("today", "tomorrow", "next week") else topic
    length = number(ask, "(?:minute|min)", 60 if ask.has(r"\b(?:hour|1h)\b") else 30, 240)
    parts = (
        ("Welcome and goal of the meeting", 0.1),
        ("Updates and actions from last time", 0.2),
        (f"Main item: {topic or '[topic]'}", 0.4),
        ("Questions and other business", 0.15),
        ("Decisions, owners and dates", 0.15),
    )
    rows = [(name, f"{m} min", "") for (name, _share), m in zip(parts, _timed(parts, length))]
    when = ask.when()
    length_line = f"**When:** {when}, {length} minutes" if when else f"**Length:** {length} minutes"
    heading = f"## Meeting agenda{f': {topic}' if topic else ''}"
    return f"{heading}\n\n{length_line}\n\n{table(('Item', 'Time', 'Lead'), rows)}"


def project(ask: Ask, today: datetime.date) -> str:
    what = ask.find(r"\bproject (?:plan )?(?:for|to|on|about) (.+)") or "[the project]"
    weeks = number(ask, "week", 6, 52)
    shares = (
        ("Define the goal and what done looks like", 0.15),
        ("Plan tasks, owners and risks", 0.15),
        ("Build the first version", 0.4),
        ("Test and fix", 0.2),
        ("Finish, share and review", 0.1),
    )
    rows, used = [], 0.0
    for name, share in shares:
        start = today + datetime.timedelta(days=round(used * weeks * 7))
        used += share
        end = today + datetime.timedelta(days=max(round(used * weeks * 7) - 1, round((used - share) * weeks * 7)))
        rows.append((name, _day(start), _day(end)))
    return f"## Project plan: {proper(what)}\n\n{table(('Stage', 'From', 'To'), rows)}\n\n**Check each week:** what moved, what's stuck, what's next."


def general_plan(ask: Ask, today: datetime.date) -> str | None:
    goal = ask.find(r"\bplan(?:ning)? (?:to |for |how to )?(.{3,120})") or ask.find(r"\b(?:a|an) (.{3,60}?) plan\b")
    goal = re.sub(r"^(?:me |out )", "", goal)
    if not goal or re.fullmatch(r"(?:a|an|the|it|this|that|something)", goal, re.I):
        return None
    mid, end = today + datetime.timedelta(days=14), today + datetime.timedelta(days=42)
    return (
        f"## Plan: {proper(goal)}\n\n**Goal**\\\nWrite one sentence that says how you'll know it's done.\n\n**Steps**\n\n"
        + _boxes(
            [
                "This week: list what you already have and what you're missing",
                "This week: pick the first small action and put a time on it",
                f"By {_day(mid)}: finish the first real piece and see what was harder than expected",
                f"By {_day(end)}: finish, then decide what comes next",
            ]
        )
        + "\n\n*This is a starting frame; tell me the deadline and what's in the way and I'll fill it in.*"
    )


# -- essays -------------------------------------------------------------------


def _known_of(topic: str):  # noqa: ANN202
    """The encyclopedia's opening on the essay's subject, when it is long enough to build on."""
    from tessellate.ai import composer_reference as reference

    found = reference.article(topic.strip(" ?.!"), mend=False)
    return found if found and len(found.text) > 160 else None


def _points(text: str) -> str:
    from tessellate.ai.composer_teach import sentences

    return "\n".join(f"- {s}" for s in sentences(text)[:4])


def essay(ask: Ask, today: datetime.date) -> str | None:
    topic = ask.find(r"\b(?:essay|outline)(?: outline| plan)?(?: (?:about|on|for|discussing|arguing))(?: (?:the topic|whether|that))? (.+)")
    topic = (
        topic
        or ask.find(r"\b(?:write|writing) (?:something |a piece |an article |a speech )?about (.+)")
        or ask.find(r"\b(?:speech|article|blog post) (?:about|on) (.+)")
    )
    if not topic:
        return None
    said = re.sub(r"^(?:my|a|an) ", "", topic)
    claim = re.search(r"\b(?:should|is|are|can|does|do|must|will)\b", said)
    t = "this question" if claim else said
    full = ask.has(r"\bessay\b") and not ask.has(r"\boutline\b|\bplan\b|\bstructure\b")
    length = re.search(r"\b(\d[\d,]{2,5})[- ]words?\b", ask.low)
    known = _known_of(said)
    if known and not claim:
        said = t = known.title if known.title.lower() == said.lower() else said
    words = int(length[1].replace(",", "")) if length else 0
    share = f" For {words:,} words, allow about {round(words * 0.1, -1):,.0f} each for the introduction and conclusion and {round(words * 0.2, -1):,.0f} for each numbered part." if words else ""
    out = [
        *([f"The full prose needs a local model, so here is the plan to write it from.{share}"] if full else []),
        f"## Outline: {upper_first(proper(said))}",
        *([f"**What to build on**\n\n{_points(known.text)}\n\n{known.credit}"] if known else []),
        f"**Introduction**\n\n- Open with a question, a short scene or a fact you can back up.\n- "
        f"Say what you mean by {t} and why it matters.\n- State your position in one sentence.",
        f"**1. Background**\n\n- Where does the story of {t} start, and what has changed since?\n- What does the reader need to know first?",
        "**2. The strongest case**\n\n- What is the main reason for your view?\n- Which example or evidence shows it best?",
        "**3. Effects**\n\n- Who gains, who loses, and how?\n- What happens in the short term and the long term?",
        "**4. The other side**\n\n- What would someone who disagrees say?\n- Where are they right, and why does your view still hold?",
        f"**Conclusion**\n\n- Answer your opening.\n- Say what should happen next, or what the reader should think about {t}.",
    ]
    if full:
        out.append("*Write a rough paragraph for each part and paste it here: I can shorten it, fix the grammar or make it formal.*")
    return "\n\n".join(out)


def opening(ask: Ask, today: datetime.date) -> str | None:
    """An introduction or a thesis: known facts first, then the claim, which is the writer's to make."""
    topic = re.sub(r"^(?:my|a|an|the) ", "", ask.find(r"\b(?:introduction|intro|opening|conclusion|thesis)(?: (?:paragraph|statement|sentence|line))?s? (?:about|on|for|to|of|arguing|saying)(?: (?:my|an?|the) essay (?:about|on))? (.+)")).strip(" ?.!")
    if not topic:
        return None
    if (claim := re.match(r"(?i)(?:why |that )(?P<on>.{3,40}?) (?P<says>(?:should|shouldn't|must|mustn't|need|needs|ought) .+)$", topic)) and not ask.has(r"\bthesis\b"):
        on, says = claim["on"], f"{claim['on']} {claim['says']}"
        if ask.has(r"\bconclusion\b"):
            return f"In short, {says}. [The two reasons that carried it.] The strongest point on the other side, [name it], does not outweigh them, because [why]. What matters now is [what should happen next].\n\nThe gaps hold what only you can say."
        return (f"{upper_first(on)} [a fact, a figure or a short scene that shows them today]. Those in favour say that [their best point]. This essay argues that {says}, because [first reason] and [second reason].\n\n"
                "The gaps hold what only you can say. Naming the other side's best point early makes your own case stronger.")
    if ask.has(r"\bthesis\b"):
        return (f"A thesis takes a side and says why. Three shapes for {topic}:\n\n- **Cause:** {upper_first(topic)} [has changed / has harmed / has helped] [whom] because [first reason] and [second reason].\n"
                f"- **Weighing up:** Although [the strongest point against], {topic} [your view], since [reason].\n- **Call:** [Who] should [do what] about {topic}, because [reason].\n\nTest it: if nobody could disagree, sharpen it. Paste yours here and I'll tidy the wording.")
    known = _known_of(topic)
    from tessellate.ai.composer_teach import sentences

    if ask.has(r"\bconclusion\b") or known is None:
        lead = f"In short, [your answer about {topic}]. " if ask.has(r"\bconclusion\b") else f"[A fact, a question or a short scene about {topic}.] "
        rest = "[The two reasons that carried it.] What matters now is [what should happen next]." if ask.has(r"\bconclusion\b") else f"Yet [what most people miss, or what is argued about]. This essay looks at {topic} and argues that [your view], because [first reason] and [second reason]."
        return f"{lead}{rest}\n\nThe gaps hold what only you can say."
    return f"{' '.join(sentences(known.text)[:2])} This essay argues that [your view], because [first reason] and [second reason].\n\nPut the facts in your own words before you hand it in, and name the source.\n\n{known.credit}"


#: (what names it, its builder). The first match by position in the ask wins, chosen in the dispatcher.
PLANS = (
    (r"\b(?:essay )?(?:introduction|intro|opening|conclusion)(?: paragraph)? (?:about|on|for|to)\b|\b(?:introduction|introductory|opening|conclusion) paragraph\b|\bthesis(?: statement)?\b", opening),
    (r"pack(?:ing)?(?: list)?\b|what (?:should i|to) pack", packing),
    (r"itinerary|trip plan|plan (?:a|my|the|our) (?:[\w-]+ ){0,3}(?:trip|holiday)|\bdays? in (?!(?:bash|python|javascript|js|sql|excel|css|html|regex)\b)[a-z]", trip),
    (r"workout|exercise (?:plan|routine)|gym|running plan|training plan|fitness", workout),
    (r"(?:study|revision) (?:timetable|plan|schedule)|(?:timetable|plan|schedule) (?:for|of) (?:my |the )?(?:revision|revising|study|studying|exams?|finals)\b|revise for|study for", study),
    (r"meal plan|(?:meal|dinner|lunch|tea)s? for (?:the|a|this|next) week|dinner plan|weekly meals|week(?:'?s worth)? of (?:[a-z]+ ){0,2}(?:meals|dinners|lunches|teas)", meals),
    (r"to[- ]?do list for moving|moving (?:house|checklist)|move house|moving out", moving),
    (r"cleaning (?:plan|schedule|checklist|list|routine)", cleaning),
    (r"chore", chores),
    (r"budget", budget),
    (r"habit track", habits),
    (r"^(?!.*\b(?:revis|exam|stud)).*(?:weekly (?:planner|schedule|timetable)|week planner)", planner),
    (r"(?:morning|evening|night|bedtime) routine", routine),
    (r"party (?:plan|checklist)|plan (?:a|an|my|the|\w+'s) (?:[\w']+ )?party|organi[sz]e (?:a|an) (?:\w+ )?party", party),
    (r"agenda", agenda),
    (r"project plan", project),
    (r"essay|outline|speech about|article about|blog post|write something about", essay),
)
