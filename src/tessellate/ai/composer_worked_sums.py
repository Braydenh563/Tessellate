"""Sums a note's own figures make (`composer_worked` asks these): a count times a price and its share per head,
how much of a thing covers an area, the total of a note's list of amounts, who owes whom, a kept recipe for more
or fewer, and the nights of a trip. Each answer shows the working and names the note.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from tessellate.ai import composer_figures_kitchen
from tessellate.ai.composer_figures_words import mixed
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.ai.composer_worked_base import AMOUNT, best, live, noise, number, overlap, reply, said, sentences, stems, title
from tessellate.core.lazyre import lazy_compile

_COUNT_WORD = r"\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def _count(text: str) -> int:
    return _WORDS[text] if text in _WORDS else int(text)


# --- a count times a price -----------------------------------------------------------------------------------

_EACH = r"(?:a|per|each)\s+(?P<per>head|person|ticket|night|seat|adult)\b|(?P<each>each|pp)\b"
_PRICE = lazy_compile(rf"(?P<about>about |around |roughly |~)?{AMOUNT}\s*(?:{_EACH})", re.I)
_HOW_MANY = lazy_compile(rf"\b(?:table for|booked for|party of|for)\s+(?P<n>{_COUNT_WORD})\b|\b(?P<m>{_COUNT_WORD})\s+(?:people|of us|tickets|seats|nights|adults|guests|places)\b", re.I)
_ASKED_COUNT = lazy_compile(rf"\bfor (?P<n>{_COUNT_WORD})(?: (?:of us|people|nights|tickets|adults|guests)\b|$)|\b(?:split|shared?|divided?)(?: \w+){{0,4}}? (?:between|by|among) (?P<m>{_COUNT_WORD})\b", re.I)
_TOGETHER = lazy_compile(r"\b(?:altogether|all together|in total|total|in all|all in|cost|costs|come to|for (?:all|everyone|the lot)|for (?:two|three|four|\d+))\b", re.I)
_SHARE = lazy_compile(r"\b(?:per (?:head|person)|a head|each (?:pay|if|person)|what'?s it each|split|shared?\b.*\bbetween|divided?)\b|\beach\b(?=.*\b(?:if|drops?|pay)\b)", re.I)
_DROPPED = lazy_compile(rf"\b(?:if|without)\b(?:\s+(?P<n>{_COUNT_WORD}|one|someone|somebody)(?: (?:person|people|of us))?)?[\w' ]{{0,30}}?(?:doesn'?t|does not|don'?t|can'?t|cannot|isn'?t|won'?t|not|drops?|pulls?|without)", re.I)
_PRICE_NOISE = noise("much cost costs total altogether pay paying head person per each split between price one two three four five people us going come everyone drop doesnt dont cant would will night nights ticket tickets pound pounds money")


def _priced(ctx: Ctx, question: str) -> tuple[dict, str, re.Match] | None:
    """The note and sentence whose price-each the question names: a word of the ask in the sentence or the title."""
    wanted = stems(question) - _PRICE_NOISE
    #: "What are the theatre tickets": "tickets" alone names the price when nothing else does.
    wanted = wanted or stems(question) & {"ticket"}
    found = [(n, s, m) for n in live(ctx) for s in sentences(n) if (m := _PRICE.search(s))]
    top = best([n for n, _s, _m in found], wanted)
    return next((row for row in found if row[0] is top), None) if top else None


def _count_in(note: dict, sentence: str, per: str) -> int | None:
    """How many the note says it is for: nights for a price a night, else people, seats or a table."""
    for text in (sentence, *sentences(note)):
        for m in _HOW_MANY.finditer(text):
            if per == "night" or "night" not in m.group(0).lower():
                return _count(m["n"] or m["m"])
    return None


def priced(ctx: Ctx, question: str) -> Reply | None:
    share = bool(_SHARE.search(question))
    if not (share or _TOGETHER.search(question)):
        return None
    #: "And per head if one can't pay" names nothing: the ask before it does.
    before = str(ctx.history[-1].get("question") or "") if ctx.history else ""
    found = _priced(ctx, question) or (_priced(ctx, before) if before and (share or _ASKED_COUNT.search(question)) else None)
    if not found:
        return None
    note, sentence, price = found
    per = (price["per"] or "each").lower()
    unit, cur, about = number(price["n"]), price["cur"] or "", "about " if price["about"] else ""
    asked = None if share else _ASKED_COUNT.search(question)
    split = _ASKED_COUNT.search(question) if share else None
    count = _count(asked["n"] or asked["m"]) if asked else _count_in(note, sentence, per)
    if not count:
        return None
    total = unit * count
    if share:
        dropped = _DROPPED.search(question)
        payers = _count(split["n"] or split["m"]) if split else count
        if dropped:
            word = (dropped["n"] or "one").lower()
            payers -= _count(word) if word in _WORDS or word.isdigit() else 1
        if payers < 1 or not (dropped or split):
            return None
        each = total / payers
        shown = f"{cur}{each:,.2f}" if each % 1 else said(each, cur)
        return reply(f"**{shown} each** between {payers}: {count} × {said(unit, cur)} = {said(total, cur)}, ÷ {payers}.", (note, sentence))
    label = "a night" if per == "night" else "each" if per == "each" else f"a {per}"
    return reply(f"**{about.capitalize()}{said(total, cur)}** altogether: {count} × {about}{said(unit, cur)} {label}.", (note, sentence))


# --- how much covers it --------------------------------------------------------------------------------------

_COVER_ASK = lazy_compile(r"\bhow (?:much|many)\b.*\b(?:do|will|should) (?:i|we) (?:need|buy|get)\b|\bhow many (?:tins|litres|liters|bags|packs|boxes|rolls)\b", re.I)
_COVERS = lazy_compile(r"\b(?:one|1|a|each) (?P<unit>litre|liter|tin|bag|pack|box|roll|can)\b[^.]*?\bcovers? (?:about )?(?P<n>\d+(?:\.\d+)?) ?(?P<sq>square (?:metres?|meters?|feet)|sq\.? ?m|m2|m²)", re.I)
_AREA = lazy_compile(r"(?:(?:is|are) )?(?:about |around |roughly )?(?P<n>\d+(?:\.\d+)?) ?(?:square (?:metres?|meters?|feet)|sq\.? ?m\b|m2\b|m²)", re.I)
_COATS = lazy_compile(rf"\b(?P<n>{_COUNT_WORD}) coats?\b", re.I)


def coverage(ctx: Ctx, question: str) -> Reply | None:
    if not _COVER_ASK.search(question):
        return None
    held = [(n, s, m) for n in live(ctx) for s in sentences(n) if (m := _COVERS.search(s))]
    top = best([n for n, _s, _m in held], stems(question))
    if not top:
        return None
    _n, covering, rate = next(row for row in held if row[0] is top)
    area = next(((s, m) for s in sentences(top) if s != covering and (m := _AREA.search(s))), None)
    if not area:
        return None
    coats = next((_count(m["n"].lower()) for s in sentences(top) if (m := _COATS.search(s))), 1)
    size, each = number(area[1]["n"]), number(rate["n"])
    need = size * coats / each
    unit = rate["unit"].lower()
    loose = unit in ("litre", "liter")
    amount = f"About {said(round(need, 1))}" if loose else f"{math.ceil(need)}"
    plural = unit if amount.endswith(" 1") or amount == "1" else f"{unit}es" if unit == "box" else f"{unit}s"
    working = f"{said(size)} m² × {coats} coat{'s' if coats > 1 else ''} ÷ {said(each)} m² a {unit}"
    return reply(f"**{amount} {plural}**: {working}{'' if loose else f' = {said(round(need, 2))}, rounded up'}.", (top, area[0]), (top, covering))


# --- the sum of a list ----------------------------------------------------------------------------------------

_SUM_ASK = lazy_compile(
    r"\b(?:total|sum|altogether|all together|in all|add up|adds up|come to|comes to)\b.*\b(?:bills?|outgoings|subscriptions|direct debits|standing orders)\b"
    r"|\b(?:bills?|outgoings|subscriptions|direct debits|standing orders)\b.*\b(?:total|altogether|all together|in all|add up|come to|comes? to)\b", re.I)
_ROW = lazy_compile(rf"^(?:and )?(?P<label>[A-Za-z][A-Za-z '&/\-]{{1,30}}?)\s*[:=]?\s+(?P<about>about |around |roughly |~)?{AMOUNT}(?:\s*(?:a|per) month)?\.?$")
_INCOME = lazy_compile(r"\b(?:pay|salary|wages?|income|take home|refunds?|earn\w*|received|savings?)\b", re.I)
_YEAR_ASKED = lazy_compile(r"\b(?:19|20)\d\d\b")
_SUM_NOISE = noise("total sum altogether monthly month bill bills outgoing outgoings subscription subscriptions add come note direct debit debits standing order orders much list")


def _rows(note: dict) -> list[tuple[str, str, float, bool, str]]:
    """`(sentence, label, figure, about, sign)` of each "label amount" in the note's lines and comma lists."""
    out = []
    for sentence in sentences(note):
        for part in re.split(r"[,;]\s+(?=[A-Za-z])|\.$", sentence):
            if (m := _ROW.match(part.strip())) and not _INCOME.search(m["label"]):
                out.append((sentence, m["label"].strip(), number(m["n"]), bool(m["about"]), m["cur"] or ""))
    return out


def bills(ctx: Ctx, question: str) -> Reply | None:
    if not _SUM_ASK.search(question):
        return None
    notes = live(ctx)
    lists = [(n, rows) for n in notes if len(rows := _rows(n)) >= 3]
    if (years := _YEAR_ASKED.findall(question)):
        lists = [(n, r) for n, r in lists if any(y in str(n.get("content")) for y in years)]
    wanted = stems(question) - _SUM_NOISE
    if wanted:
        top = best([n for n, _r in lists], wanted)
        lists = [(n, r) for n, r in lists if n is top]
    elif len(lists) > 1:
        #: Two lists and no name: the one that says it is money going out.
        named = [(n, r) for n, r in lists if re.search(r"\b(?:bills?|money|budget|outgoings|rent)\b", str(n.get("content")), re.I)]
        lists = named or lists
    if not lists:
        return None
    note, rows = lists[0]
    cur = next((c for *_x, c in rows if c), "")
    if not cur:
        cur = next((m for m in re.findall(r"[£$€]", str(note.get("content")))), "")
    total = sum(v for _s, _l, v, _a, _c in rows)
    roughly = "About " if any(a for _s, _l, _v, a, _c in rows) else ""
    parts = " + ".join(f"{label} {said(value, cur)}" for _s, label, value, _a, _c in rows)
    return reply(f"**{roughly}{said(total, cur)}**: {parts}.", *[(note, s) for s, *_x in rows])


# --- who owes whom ----------------------------------------------------------------------------------------------

_DEBT_ASK = lazy_compile(r"\b(?:owes?|owing|owed)\b", re.I)
_DEBT_QUESTION = lazy_compile(r"^(?:and |so )?(?:who|what|how much|does|do|is|am|are)\b", re.I)
_NAME = r"(?P<who>[A-Z][a-z]+(?: [A-Z][a-z]+)?)"
_FIGURE = r"(?P<sum>(?:about )?[£$€]\s?\d[\d,]*(?:\.\d+)?)"
_FOR = r"(?P<why>(?: for| from)[^.;,]*)?"
_THEY = lazy_compile(rf"\b{_NAME} (?:still )?owes me {_FIGURE}{_FOR}")
_THEY_LATE = lazy_compile(rf"\b{_NAME} (?:still )?owes me{_FOR.replace('why', 'why2')}? {_FIGURE}")
_MINE = lazy_compile(rf"\bI (?:still )?owe {_NAME} {_FIGURE}{_FOR}")
_PAID = lazy_compile(r"\b(?:paid (?:me )?back|settled|paid up|all square)\b", re.I)


def debts(ctx: Ctx, question: str) -> Reply | None:
    if not (_DEBT_ASK.search(question) and _DEBT_QUESTION.match(question)):
        return None
    theirs, mine, cited = [], [], []
    for note in live(ctx):
        for sentence in sentences(note, ticked=False):
            if _PAID.search(sentence):
                continue
            for pattern, into in ((_THEY, theirs), (_MINE, mine)):
                for m in pattern.finditer(sentence):
                    into.append((m["who"], m["sum"], (m["why"] or "").rstrip()))
                    cited.append((note, sentence))
    low = question.lower()
    names = {who.lower(): who for who, _s, _w in [*theirs, *mine]}
    named = [n for n in names if re.search(rf"\b{re.escape(n)}\b", low)]
    if not named and re.search(r"\b(?:owe|owes) (?!me\b|who\b|anyone\b|anybody\b|someone\b|people\b|money\b)[a-z]", low) and not re.search(r"\bwho owes|do i (?:still )?owe (?:anyone|anybody|people|money)", low):
        return None  # a person no note has a debt with
    want_theirs = bool(re.search(r"\bowes? (?:who )?me\b|\bowes? (?:who|money)\b|\bwho owes\b|\bowed to me\b|\bam i owed\b", low))
    want_mine = bool(re.search(r"\b(?:do|did) i (?:still )?owe\b|\bi owe\b|\bdo i have to pay\b|\bwho owes (?:who|whom)\b|\bam i owing\b", low))
    if not (want_theirs or want_mine):
        want_theirs = want_mine = True
    if named:
        theirs, mine = [r for r in theirs if r[0].lower() in named], [r for r in mine if r[0].lower() in named]
    lines = [f"{who} owes you {amount}{why}." for who, amount, why in theirs] if want_theirs else []
    lines += [f"You owe {who} {amount}{why}." for who, amount, why in mine] if want_mine else []
    if not lines or not cited:
        return None
    return reply(" ".join(lines), *cited)


# --- a recipe for more or fewer -----------------------------------------------------------------------------

_BY = {"half": Fraction(1, 2), "halve": Fraction(1, 2), "halved": Fraction(1, 2), "double": Fraction(2), "doubled": Fraction(2), "triple": Fraction(3), "treble": Fraction(3)}
_RECIPE_BY = lazy_compile(r"^(?:(?:can you |could you )?(?:do |make |give me )?|how (?:do i|would i|much for) )?(?:a )?(?P<by>half|halved?|double[d]?|triple|treble)(?: of)?(?: (?:a|the|my|that|this))? (?P<what>[\w' -]{3,40}?)(?: recipe)?$", re.I)
_RECIPE_FOR = lazy_compile(
    r"^(?:(?:can you |could you )?(?:do |make |scale |give me |i need )?(?:the |my |that )?)?(?P<what>[\w' -]{0,40}?)(?: recipe)? ?\b(?:for|to(?: serve| feed)?) (?P<new>\d{1,2})(?: people| of us| servings)?(?: (?:instead of|rather than|not) (?P<old>\d{1,2}))?$", re.I)
_SERVES = lazy_compile(r"\b(?:serves|feeds|makes|for) (?P<n>\d{1,2})(?: people)?\s*:\s*(?P<items>[^.\n]+)", re.I)
_ITEM_LEAD = lazy_compile(r"^\s*(?:[-*]\s*)?(?:\d|½|¼|¾)")


def _ingredients(note: dict) -> tuple[int | None, str, str] | None:
    """`(serves, the comma list, the line it came from)` of a recipe note; serves None when it does not say."""
    body = str(note.get("content") or "")
    if m := _SERVES.search(body):
        return int(m["n"]), m["items"].strip(), m.group(0)
    lines = [s for s in sentences(note) if _ITEM_LEAD.match(s)]
    serves = re.search(r"\b(?:serves|feeds) (\d{1,2})\b", body, re.I)
    if len(lines) >= 2:
        return (int(serves[1]) if serves else None), ", ".join(x.rstrip(".") for x in lines), lines[0]
    listed = next((s for s in sentences(note) if len(s.split(",")) >= 3 and _ITEM_LEAD.match(s)), None)
    return ((int(serves[1]) if serves else None), listed.rstrip("."), listed) if listed else None


def recipe(ctx: Ctx, question: str) -> Reply | None:
    text = question.rstrip(" ?!.")
    by_word, scaled = _RECIPE_BY.match(text), _RECIPE_FOR.match(text)
    if not (by_word or scaled):
        return None
    what = (by_word or scaled)["what"] or ""
    wanted = stems(what) - {"recipe"}
    if not wanted and ctx.history:  # "for 6 instead of 4" after the recipe
        wanted = stems(str(ctx.history[-1].get("question") or ""))
    cooks = [n for n in live(ctx) if _ingredients(n)]
    note = best(cooks, wanted)
    #: Every named word is in the note, or "half the lasagne recipe" scales the dal for sharing "recipe".
    if not note or (stems(what) - {"recipe", "curry"} - stems(str(note.get("content")))):
        return None
    serves, items, line = _ingredients(note)
    if by_word:
        factor = _BY[by_word["by"].lower()]
        new, how = (serves * factor if serves else None), f"each amount × {mixed(factor)}"
    else:
        old = int(scaled["old"]) if scaled["old"] else serves
        if not old:
            return reply(f"Your recipe doesn't say how many it serves, so I can't scale it to {scaled['new']}.", (note, line))
        factor, new = Fraction(int(scaled["new"]), old), int(scaled["new"])
        how = f"each amount × {new}/{old}"
    made = composer_figures_kitchen.scaled(items, factor, keep=True)
    if not made:
        return None
    for_whom = f", for {mixed(Fraction(new))}" if new else ""
    return reply(f"**{title(note)}{for_whom}**: {', '.join(made)}. That is {how}.", (note, line))


# --- the nights of a trip -----------------------------------------------------------------------------------

_NIGHTS_ASK = lazy_compile(r"\b(?:how many nights|total nights|how long (?:am|is|are|will))\b", re.I)
_ALL = lazy_compile(r"\b(?:altogether|all together|in total|total|in all|all up|how many nights (?:am|are) (?:i|we)\b)\b", re.I)
_STAY = lazy_compile(r"\b(?P<place>[A-Z][a-z]+)(?: for)? (?P<n>\d{1,3}) (?P<unit>nights?|days?)\b")
_STAY_NOISE = noise("how many long night total altogether trip holiday stay all together away")


def nights(ctx: Ctx, question: str) -> Reply | None:
    if not (_NIGHTS_ASK.search(question) and _ALL.search(question)):
        return None
    held = [(n, [(s, m) for s in sentences(n) for m in _STAY.finditer(s)]) for n in live(ctx)]
    held = [(n, stays) for n, stays in held if len(stays) >= 2]
    wanted = stems(question) - _STAY_NOISE
    top = best([n for n, _s in held], wanted) if wanted else (held[0][0] if len(held) == 1 else None)
    if not top or (wanted and not overlap(wanted, top)):
        return None
    stays = next(s for n, s in held if n is top)
    unit = stays[0][1]["unit"].rstrip("s")
    total = sum(int(m["n"]) for _s, m in stays)
    parts = " + ".join(f"{m['place']} {m['n']}" for _s, m in stays)
    return reply(f"**{total} {unit}s**: {parts}.", *[(top, s) for s, _m in stays])


READERS = (debts, recipe, bills, coverage, nights, priced)
