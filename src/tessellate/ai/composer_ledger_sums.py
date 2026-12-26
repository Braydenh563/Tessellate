"""A sum told as a story, read into quantities: "3 bags at £14 each and some gloves for 6, paid with a hundred".

Each clause gives an amount and its part (spent, held, handed over), the question says what is wanted, and the sum is
done only when every figure in the story has a place. A figure left over, or a word that changes a sum in a way not
read here, means no answer: a wrong sum is far worse than none."""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass

from tessellate.ai import composer_ledger_measures
from tessellate.ai.composer_figures_words import N, said
from tessellate.ai.composer_request import Request
from tessellate.ai.composer_story_sums import _IN_A_YEAR

_N = N[1:-1]  # the figure, with no group of its own
_MONEY = rf"£?(?:{_N})"


# --- one spelling of the figures ---------------------------------------------------------

_SPELLINGS = (
    (r"\bhalf a dozen\b", "6"), (r"\b(?:a|1|one) dozen\b", "12"), (r"\ba hundred\b|\bone hundred\b", "100"), (r"\ba thousand\b", "1000"),
    (r"\b(?:a )?tenner\b", "£10"), (r"\b(?:a )?fiver\b", "£5"), (r"\ba (fifty|twenty)\b(?: (?:pound )?note\b)?", r"\1"),
    (r"\bonce (a|per|every)\b", r"1 times \1"), (r"\btwice (a|per|every)\b", r"2 times \1"),
    (r"\bone\b(?= (?:adult|child|kid|extra|more|large|small)\b)", "1"), (r"\b(?:per ?cent|percent)\b", "%"),
)
_CURRENCY = (
    (rf"£ ?(?={_N})", "£"), (rf"(?<![\w.])£?({_N}) ?(?:quid|pounds?(?! note))\b", r"£\1"), (r"(?<![\w.])(\d\d?) ?p\b(?!\.)", None),
    (rf"(?<![\w.])£?({_N}) (?:pound )?notes?\b", r"£\1"),
)


_NOTES = {"fivers": 5, "tenners": 10, "twenties": 20, "fifties": 50}


def normal(question: str) -> str:
    """The words in one spelling: digits for numbers, a sign on money."""
    low = " ".join(question.lower().replace("’", "'").split())
    for pattern, to in _SPELLINGS[:8]:
        low = re.sub(pattern, to, low)
    low = said(low)
    low = re.sub(r"\b(\d+) (fivers|tenners|twenties|fifties)\b", lambda m: f"£{int(m[1]) * _NOTES[m[2]]}", low)
    for pattern, to in _SPELLINGS[8:]:
        low = re.sub(pattern, to, low)
    for pattern, to in _CURRENCY:
        low = re.sub(pattern, to if to is not None else lambda m: f"£{int(m[1]) / 100:.2f}", low)
    return low


# --- the people, the rates and what was handed over ---------------------------------------

_OTHERS = r"(?:others?|mates?|friends?|flatmates?|housemates?|colleagues?|people)"
#: (pattern, how many on top of the figure); a pattern with no figure is two people.
_PEOPLE = (
    (rf"\b(?:me|myself) and (?:my )?(\d+) (?:other )?{_OTHERS}\b", 1),
    (r"\b(?:between )?(?:me|myself) and my (?:partner|wife|husband|brother|sister|mate|friend|flatmate)\b", 0),
    (r"\b(?:between |among )?(?:the )?(\d+) of us\b", 0),
    (r"\b(?:me|myself) and (?!\d)[a-z]+(?= (?:split|share[ds]?|are splitting|went halves|are going halves)\b)", 0),
    (r"\b(?:between|among|amongst) (\d+)(?: people| friends)?\b", 0),
    (r"\b(?:for )?(\d+) (?:people|ways)\b", 0),
)


def _people(low: str) -> tuple[str, int]:
    """(the words with the head count taken out, the heads); 0 when none is said, -1 when two disagree."""
    heads: set[int] = set()
    for pattern, more in _PEOPLE:
        for found in re.finditer(pattern, low):
            heads.add(int(found[1]) + more if found.groups() else 2)
        low = re.sub(pattern, " we ", low)
    if len(heads) > 1:
        return low, -1
    return low, heads.pop() if heads else 0


_UP = r"vat|tax|gst|tip|service(?: charge)?"
_RATES = (
    (rf"(?:(?:plus|add(?:ing)?|and) )?(?:a )?({_N}) ?% (?P<way>{_UP}|off|discount)\b", 1),
    (rf"\b(?P<way>{_UP})(?: here)?(?: is| of| at|ping)? ({_N}) ?%", 2),
)


def _rate(low: str) -> tuple[str, float | None, str]:
    """(the words without the percentage, the factor on the total, how it reads); no factor when it cannot be read."""
    found = []
    for pattern, group in _RATES:
        found.extend((float(match[group]), match["way"]) for match in re.finditer(pattern, low))
        low = re.sub(pattern, " ", low)
    if "%" in low or len(found) > 1 or found and re.search(r"\b(?:includ\w*|inc|without|excluding|was it)\b", low):
        return low, None, ""
    if not found:
        return low, 1.0, ""
    rate, way = found[0]
    down = way in ("off", "discount")
    return low, 1 + (-rate if down else rate) / 100, f"{'less' if down else 'plus'} {_plain(rate)}% {'' if down else way}".strip()


_CASH = rf"(?:a )?{_MONEY}(?: and (?:a )?{_MONEY}(?![\d.]| (?:on|for)\b))*"
_TENDERS = (
    rf"\b(?:paid|pay|paying)(?: for [^.,?!]*?)??(?P<t> with {_CASH})",
    rf"(?P<t>\b(?:gave|give|handed|hand)(?: (?:them|him|her|over|the (?:man|woman|lady|guy|cashier|driver|shop)))? {_CASH})(?! (?:to|for|on|i)\b)",
    rf"(?P<t>\bwith {_CASH})(?=\W*(?:,|$| what| how))",
)


def _tender(low: str) -> tuple[str, float]:
    for pattern in _TENDERS:
        if found := re.search(pattern, low):
            paid = sum(float(n) for n in re.findall(_N, found["t"]))
            return low[:found.start("t")] + " " + low[found.end("t"):], paid
    return low, 0.0


# --- the clauses ----------------------------------------------------------------------------


@dataclass
class Entry:
    part: str  # "spent" or "held"
    value: float
    shown: str
    noun: str = ""
    strong: bool = False  # said with a verb that only ever means that part


_CUT = re.compile(r"(?<!\d)\.|\.(?!\d)|[;?!:,]| (?:and|plus|then|but|so|if|while) ")
_PACKS = r"(?:trays?|boxes|box|packs?|bags?|packets?|tins?|crates?|cartons?|rows?|bunches|tables|shelves|teams|groups)"
_PRODUCT = re.compile(rf"(?<![\d.£])(\d+) {_PACKS} of (\d+) (?P<noun>[a-z]+(?: (?!(?:for|to|and|in|on|of|at|we|i|then)\b)[a-z]+)?)")
_PER = r"(?: (?:each(?: way)?|apiece|an? [a-z]+|per [a-z]+))"
_LINES = (
    re.compile(rf"(?<![\d.£:])(?P<n>{_N}) (?:[a-z'-]+ ){{0,5}}?(?:at|@) (?P<p>{_MONEY})(?![\d.:]| ?(?:am|pm)\b){_PER}?"),
    re.compile(rf"(?<![\d.£:])(?P<n>{_N}) (?:[a-z'-]+ ){{0,5}}?(?:for|costing|cost) (?P<p>{_MONEY}){_PER}"),
    re.compile(rf"(?<![\d.£:])(?P<n>{_N}) (?:[a-z'-]+ ){{0,4}}?(?P<p>{_MONEY}) (?:each|apiece)\b"),
)
_HELD = re.compile(r"\b(?:got paid|paid me|gave me|sent me|earn\w*|made|won|i(?:'ve| have)? got(?! (?:a|an|the|some)\b)|(?:had|have)(?! (?:a|an|the|some|to)\b)|start\w* with|budget|i get(?! (?:a|an|the|there|home|back)\b)|in (?:the|my) (?:account|bank|wallet|purse|jar|pot)|(?:on|onto) (?:the|my) card|put|got(?= £?\d)|found|received|topped up|sold(?=[^\d]*\bfor\b)|loose|more|extra|tips?)\b")
_GONE = re.compile(r"\b(?:spent|spend|gave|owed?|went|took|sold|drank|ate|used|lost|bought)\b")
_OUT = re.compile(r"\b(?:bill|cost\w*|for|was|is|are|came|comes|quot\w*|says|rent|paid|pay|on)\b")
#: A figure counting these is no amount of money or things.
_NOT_AN_AMOUNT = re.compile(rf"{_N}(?:st|nd|rd|th)\b|{_N} ?(?:years?|months?|weeks?|days?|hours?|hrs?|minutes?|mins?|am|pm|km|miles?|kg|g|ml|litres?|cm|mm|feet|ft|k)\b|{_N}[:/]\d")


def _plain(value: float) -> str:
    return f"{round(value, 2):,.2f}".rstrip("0").rstrip(".")


def _cash(value: float, sign: str) -> str:
    """Money to the penny when it has pence; a bare number stays bare."""
    return f"{sign}{value:,.2f}" if round(value, 2) % 1 else f"{sign}{value:,.0f}"


def _line(clause: str, sign: str) -> Entry | None:
    for pattern in _LINES:
        if found := pattern.search(clause):
            count, price = float(found["n"]), float(found["p"].lstrip("£"))
            return Entry("spent", count * price, f"{_plain(count)} × {_cash(price, sign)}")
    return None


_TAKEN_OFF = re.compile(rf"\bvoucher off\b|\bcoupon\b|£{_N} off\b|£{_N} (?:voucher|discount) off\b")


#: A figure said per head ("each paid 12"): multiplied by the heads, never split between them.
_PER_HEAD = re.compile(rf"{_N} (?:each|apiece)\b|\beach (?:paid|pays?|put|spent|gave|had|got|chipped|day|night|morning|week)\b")


def _single(clause: str, sign: str, before: str) -> Entry | None:
    if _NOT_AN_AMOUNT.search(clause) or _PER_HEAD.search(clause):
        return None
    value = float(re.search(_N, clause)[0])
    if _TAKEN_OFF.search(clause):
        return Entry("off", -value, _cash(value, sign))
    if re.search(r"\bgave me\b|\bgot paid\b", clause) or _HELD.search(clause) and not re.search(r"\btip\b(?!s)", clause):
        part, strong = "held", not re.search(r"\b(?:tips?|loose|more|extra)\b", clause)
    elif _GONE.search(clause):
        part, strong = "spent", True
    else:
        part, strong = ("spent" if _OUT.search(clause) or not before else before), False
    return Entry(part, value, _cash(value, sign), strong=strong)


def _entry(clause: str, sign: str, before: str) -> Entry | None:
    """The one amount a clause holds; None when it holds figures that cannot be placed."""
    figures = len(re.findall(_N, clause))
    if figures == 2 and (found := _PRODUCT.search(clause)):
        packs, each = int(found[1]), int(found[2])
        return Entry("held", packs * each, f"{packs} × {each}", noun=found["noun"])
    if figures == 2:
        return _line(clause, sign)
    return _single(clause, sign, before) if figures == 1 else None


#: "2 pots" is a count with no price, never an amount of money, unless the story is one of counting things.
_A_COUNT = re.compile(rf"(?<![£\d.]){_N} (?!(?:is|was|as|less|this|its|his|plus)\b)[a-z]+s\b")


def _entries(low: str, sign: str, counting: bool) -> list[Entry] | None:
    made: list[Entry] = []
    for clause in _CUT.split(low):
        if not re.search(r"\d", clause):
            continue
        entry = _entry(clause.strip(), sign, made[-1].part if made else "")
        if entry is None:
            return None
        if not entry.noun and "×" not in entry.shown and _A_COUNT.search(clause) and not (counting or _PRODUCT.search(low)):
            return None
        made.append(entry)
    #: "3 pints at £5 and my mate had 2": two more pints, not two pounds.
    if sign and any("×" in e.shown for e in made) and re.search(rf"\b(?:had|has|ate|drank|bought|got|wants?)(?: another)? (?<!£){_N} ?(?:$|[.,;?]| and )", low):
        return None
    return made or None


# --- what is wanted -----------------------------------------------------------------------

_ASKS = {
    "change": r"\bchange\b|\bget(?:ting)? back\b",
    "left": r"\bleft(?: ?over)?\b|\bremain\w*|\btaking home\b",
    "each": r"\beach\b|\bmy half\b|\bapiece\b|\bpersons? share\b|\bper (?:person|head)\b|\beveryone\b|\bmy share\b|\bdo (?:i|we) (?:owe|send|pay)\b|\b(?:i|we) (?:owe|send)\b",
    "total": r"\btotal\b|\ball? ?together\b|\bin all\b|\bcome to\b|\bcost me\b|\b(?:did|do) i (?:make|pay|spend|earn)\b|\bhow (?:much|many) (?:is (?:that|it)|altogether)\b",
}
_ASKING = re.compile(r"\?|\b(?:what|whats|how much|how many)\b|\b(?:change|total|left|each)\W*$")
#: Words that change a sum in a way no reader here follows.
_UNREAD = re.compile(r"\b(?:refund\w*|except|free|half price|thirds?|quarters?|some (?:money|of)|a few|already|only|each other|bogof|deposit|owes? (?:me|us)|lent|borrow\w*|another|returned|returning|no|not|didn'?t|doesn'?t|don'?t|isn'?t|wasn'?t|won'?t|without|apart from|twice as|double|instead|other half|the rest|back (?:to|from)|(?:gave|sent|paid) (?:me )?[^,.]*? back)\b")


def _wanted(low: str) -> set[str]:
    bare = re.sub(rf"(?<=\d){_PER}", "", re.sub(r"(?<=\d) (?:each(?: way)?|apiece)\b", "", low))
    return {ask for ask, pattern in _ASKS.items() if re.search(pattern, bare)}


@dataclass
class Story:
    low: str
    sign: str
    entries: list[Entry]
    heads: int
    factor: float
    rate_said: str
    paid: float
    wanted: set[str]


def _sum_said(entries: list[Entry], sign: str) -> tuple[float, str]:
    total = sum(e.value for e in entries)
    shown = " + ".join(e.shown for e in entries if e.part != "off") + "".join(f" − {e.shown}" for e in entries if e.part == "off")
    one = len(entries) == 1 and "×" not in shown
    return total, "" if one else f"{shown} = {_cash(total, sign)}"


def _change(story: Story) -> str | None:
    if not story.paid or story.heads or any(e.part != "spent" for e in story.entries):
        return None
    total, working = _sum_said(story.entries, story.sign)
    total = round(total * story.factor, 2)
    back = round(story.paid - total, 2)
    if back < 0:
        return None
    lead = f"{working}, and " if working else ""
    return f"**{_cash(back, story.sign)} change**. {lead}{_cash(story.paid, story.sign)} − {_cash(total, story.sign)} = {_cash(back, story.sign)}."


def _part(story: Story, part: str) -> list[Entry]:
    return [e for e in story.entries if e.part == part]


def _left(story: Story) -> str | None:
    held, spent = _part(story, "held"), _part(story, "spent")
    unclear = story.paid or story.heads or story.factor != 1 or len(held) + len(spent) != len(story.entries)
    left = round(sum(e.value for e in held) - sum(e.value for e in spent), 2)
    if not held or not spent or unclear or left < 0:
        return None
    shown = " + ".join(e.shown for e in held) + " − " + " − ".join(e.shown for e in spent)
    return f"{_left_said(left, held, story.sign)}. {shown} = {_cash(left, story.sign)}."


def _left_said(left: float, held: list[Entry], sign: str) -> str:
    """Money and things are named inside the bold; a bare number stands alone."""
    noun = next((f" {e.noun}" for e in held if e.noun), "")
    return f"**{_cash(left, sign)}{noun} left**" if sign or noun else f"**{_cash(left, sign)}** left"


def _total(story: Story) -> str | None:
    """The sum of it, with the tip or tax on, and each one's part when heads were counted."""
    if story.paid or ("each" in story.wanted) != bool(story.heads) or _both_ways(story.entries):
        return None
    total, working = _sum_said(story.entries, story.sign)
    if story.factor != 1:
        total = round(total * story.factor, 2)
        working = f"{working or _cash(sum(e.value for e in story.entries), story.sign)} {story.rate_said} = {_cash(total, story.sign)}"
    if story.heads:
        return _shared(story, total, working)
    if not working or not story.wanted and story.factor == 1:
        return None
    noun = next((f" {e.noun}" for e in story.entries if e.noun), "")
    return f"**{_cash(total, story.sign)}{noun}** in all. {working}."


def _both_ways(entries: list[Entry]) -> bool:
    """Money in and money out in one story: which total is meant is a guess."""
    return any(e.part == "spent" and e.strong for e in entries) and any(e.part == "held" for e in entries)


def _shared(story: Story, total: float, working: str) -> str:
    each = total / story.heads
    if not story.sign and "how many" in story.low and total % story.heads:  # things are not cut up
        return f"**{_plain(total // story.heads)} each, with {_plain(total % story.heads)} left over**. {_cash(total, '')} ÷ {story.heads}."
    about = "about " if abs(each * 100 - round(each * 100)) > 1e-6 else ""
    lead = f"Total {_cash(total, story.sign)}, " if "total" in story.wanted else ""
    part = _cash(round(each, 2), story.sign)
    steps = f"{working}, and " if working else ""
    return f"**{lead}{about}{part} each**. {steps}{_cash(total, story.sign)} ÷ {story.heads} = {part}."


def _solve(story: Story) -> str | None:
    if not story.heads and "total" in story.wanted:  # "what do i pay" with nobody to share it with is the whole
        story.wanted = story.wanted - {"each"}
    if "change" in story.wanted:
        return _change(story)
    if "left" in story.wanted:
        return _left(story)
    counting = re.search(r"\bhow many\b", story.low) and any(e.noun for e in story.entries)
    if story.wanted or counting or story.factor != 1 and re.search(r"\bwhat do i pay\b|\bhow much\b", story.low):
        return _total(story)
    return None


# --- a fare paid so many times ----------------------------------------------------------------

_FARE = re.compile(rf"(£?{_N}) (?:each way|a single|per single|each trip|a trip|a ride)\b")
_TRIPS = re.compile(r"\b(?:thats|that's|that is|so) (\d+) (singles|trips|journeys|rides)\b")


_CARD = re.compile(rf"\bput (£?{_N}) (?:on|onto) (?:the|my) card\b|\b(?:have|has|got) (£?{_N}) on (?:the|my) card\b")


def _fares(low: str) -> str | None:
    """"3.20 each way ... thats 7 singles ... i put 30 on the card": the restated count must agree with the days."""
    fare, trips = _FARE.search(low), _TRIPS.search(low)
    card = _CARD.search(low)
    if not (fare and trips and card and re.search(r"\bleft\b", low)) or not _trips_agree(low, [fare, trips, card], int(trips[1])):
        return None
    count, price, held = int(trips[1]), float(fare[1].lstrip("£")), float((card[1] or card[2]).lstrip("£"))
    left = round(held - count * price, 2)
    if left < 0:
        return None
    sign = "£" if "£" in low or "card" in low and "$" not in low else ""
    return f"**{_cash(left, sign)} left**. {count} × {_cash(price, sign)} = {_cash(count * price, sign)}, and {_cash(held, sign)} − {_cash(count * price, sign)} = {_cash(left, sign)}."


def _trips_agree(low: str, read: list[re.Match], count: int) -> bool:
    """No figure left over, and the days a week (there and back) with any extras come to the count said."""
    days, extra = re.search(r"(\d+) days a week", low), re.search(r"(\d+) extra", low)
    for found in [*read, days, extra]:
        low = low.replace(found[0], " ", 1) if found else low
    if re.search(r"\d", low):
        return False
    return not days or 2 * int(days[1]) + int(extra[1] if extra else 0) == count


# --- the same money over another length of time ---------------------------------------------------

_EVERY = r"(?:a|an|per|each|every) (day|week|fortnight|month|year)\b"
_STATED = re.compile(rf"(?P<m>{_MONEY})(?: (?:a|per) go)? {_EVERY}")
_REPEATED = re.compile(rf"(?P<m>{_MONEY})(?: (?:a|per|each) (?:day|time|go|visit))?[^.?!\d]*?(?P<k>\d+) (?:times|days) {_EVERY}")


_NOT_A_RATE = re.compile(r"%|\bsav\w*|\binterest\b|\bhow (?:long|many)\b")


def _periods(low: str) -> str | None:
    """"its 950 a month, what a year": one rate, said again over the time asked for."""
    repeated = _REPEATED.search(low)
    found = repeated or _STATED.search(low)
    if not found or not re.search(r"\b(?:whats?|what's|how much)\b", low) or _NOT_A_RATE.search(low):
        return None
    rest = low[:found.start()] + " " + low[found.end():]
    asked = re.findall(_EVERY, rest) + [w[:-2] for w in re.findall(r"\b(yearly|weekly|monthly)\b", rest)]
    if re.search(r"\d|\b(?:over|for|in|after) an? (?:day|week|month|year)\b", rest) or not asked:  # "over a year" is a total
        return None
    return _over(float(found["m"].lstrip("£")), int(found["k"]) if repeated else 1, found.groups()[-1], dict.fromkeys(asked), "£" if "£" in low else "")


def _over(value: float, count: int, every: str, asked: dict, sign: str) -> str | None:
    year = value * count * _IN_A_YEAR[every]
    lines = []
    for unit in asked:
        if unit != every or count > 1:
            worth = round(year / _IN_A_YEAR[unit], 2)
            about = "about " if abs(year / _IN_A_YEAR[unit] - worth) > 1e-9 else ""
            lines.append(f"{about}{_cash(worth, sign)} a {unit}")
    if not lines:
        return None
    times = f"{count} × " if count > 1 else ""
    return f"**{', '.join(lines)}**. {times}{_cash(value, sign)} a {every} × {_IN_A_YEAR[every]} = {_cash(year, sign)} a year."


# --- an amount of something, shared out ---------------------------------------------------------------

_HELD_MEASURE = re.compile(rf"(?<![\d.£])({_N}) ?-?(litres?|liters?|l|kg|kilos?)\b")
_INTO = re.compile(r"\b(?:into|in|between) (\d+) (?:bags|glasses|cups|portions|bottles|jars|boxes|pieces|tubs)\b")


_ASKED_SMALL = re.compile(r"\bhow (?:many|much) (ml|millilit\w+|grams?|g)\b.*?\beach\b|\bhow (?:many|much) (ml|millilit\w+|grams?|g) (?:in|is) each\b")
_GUESTS = re.compile(r"\bfor (\d+) (?:kids|children|guests|friends|adults)\b")


def _poured(low: str, heads: int) -> str | None:
    """"2.4 litres and 8 people, how many ml each"."""
    held, asked = _HELD_MEASURE.search(low), _ASKED_SMALL.search(low)
    if not held or not asked:
        return None
    wet, unit = held[2].startswith("l"), asked[1] or asked[2]
    into = _INTO.search(low) or (None if heads else _GUESTS.search(low))
    parts = int(into[1]) if into else heads
    rest = low.replace(held[0], " ", 1).replace(into[0] if into else "", " ", 1)
    if wet != unit.startswith("m") or parts < 2 or into and heads or re.search(r"\d", rest):
        return None
    small = "ml" if wet else "g"
    each = float(held[1]) * 1000 / parts
    return f"**{'about ' if each % 1 else ''}{_plain(round(each))} {small} each**. {_plain(float(held[1]) * 1000)} {small} ÷ {parts} = {_plain(each)} {small}."


_PRICED_BY = re.compile(rf"(?P<p>£{_N}) (?:a|per) (?P<u>night|ticket|game|lesson|session)\b(?P<mid>[^\d?]*?)(?P<n>\d+) (?P=u)s\b")


def _story(low: str) -> str | None:
    if len(set(re.findall(r"\b(?:a|per|each|every) (week|fortnight|month|year)\b", low))) > 1:
        return None  # a rate over one length of time asked over another is `_periods`, or nothing
    low = _PRICED_BY.sub(r"\g<n> \g<u>s at \g<p> a \g<u> \g<mid>", low)  # the price said before the count
    wanted = _wanted(low)
    text, heads = _people(low)
    if heads < 0:
        return None
    if made := _poured(text, heads):
        return made
    text, factor, rate_said = _rate(text)
    if factor is None:
        return None
    sign = "£" if "£" in low else "$" if "$" in low else ""
    text = text.replace("$", "£")
    paid = 0.0
    if "change" in wanted:
        text, paid = _tender(text)
    entries = _entries(text, sign, not sign and "how many" in low)
    if not entries:
        return None
    return _solve(Story(low, sign, entries, heads, factor, rate_said, paid, wanted))


#: Asks that are a thing to do in the app or a question of the person's own notes, whatever figures they hold.
_NOT_A_SUM = re.compile(r"\b(?:remind\w*|notes?|notebook|shopping list|to[- ]do|calendar)\b")


_BANKNOTE = re.compile(r"\b(?:pound|five|ten|twenty|fifty|hundred|\d+) notes?\b")


def answer(request: Request, today: datetime.date) -> str | None:
    """The sum or conversion a story asks for; None when any figure has no certain place."""
    raw = request.raw
    if request.given and ":" not in raw or len(raw) > 320 or _NOT_A_SUM.search(_BANKNOTE.sub(" ", raw.lower())):
        return None
    try:
        if made := composer_ledger_measures.answer(raw, today):
            return made
        low = normal(raw).rstrip(" .!")
        if not re.search(r"\d", low) or not _ASKING.search(low) or _UNREAD.search(low):
            return None
        return _fares(low) or _periods(low) or _story(low)
    except (ZeroDivisionError, OverflowError, ValueError):
        return None
