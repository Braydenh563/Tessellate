"""Sums a note's own figures make (`composer_worked` asks these): a count times a price and its share per head,
how much of a thing covers an area, the total of a note's list of amounts, who owes whom, a kept recipe for more
or fewer, and the nights of a trip. Each answer shows the working and names the note.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from tessellate.ai import composer_figures_kitchen, composer_span, composer_study
from tessellate.ai.composer_figures_words import mixed
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.ai.realise import count_word
from tessellate.ai.composer_worked_base import AMOUNT, best, live, noise, number, overlap, reply, said, sentences, stems, title
from tessellate.core.calendar_words import MONTH_ANY, WEEKDAY_ANY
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


def _asked_price(ctx: Ctx, question: str, share: bool) -> tuple[dict, str, re.Match] | None:
    """The price the question names; "and per head if one can't pay" names nothing, so the ask before it does."""
    before = str(ctx.history[-1].get("question") or "") if ctx.history else ""
    return _priced(ctx, question) or (_priced(ctx, before) if before and (share or _ASKED_COUNT.search(question)) else None)


def _payers(question: str, count: int) -> int | None:
    """How many the total is split between: the number asked for, less who drops out; None when neither is said."""
    split = _ASKED_COUNT.search(question)
    dropped = _DROPPED.search(question)
    payers = _count(split["n"] or split["m"]) if split else count
    if dropped:
        word = (dropped["n"] or "one").lower()
        payers -= _count(word) if word in _WORDS or word.isdigit() else 1
    return None if payers < 1 or not (dropped or split) else payers


def _say_share(question: str, count: int, unit: float, cur: str, cited: tuple) -> Reply | None:
    if not (payers := _payers(question, count)):
        return None
    total = unit * count
    each = total / payers
    shown = f"{cur}{each:,.2f}" if each % 1 else said(each, cur)
    return reply(f"**{shown} each** between {payers}: {count} × {said(unit, cur)} = {said(total, cur)}, ÷ {payers}.", cited)


def priced(ctx: Ctx, question: str) -> Reply | None:
    share = bool(_SHARE.search(question))
    if not (share or _TOGETHER.search(question)):
        return None
    if not (found := _asked_price(ctx, question, share)):
        return None
    note, sentence, price = found
    per = (price["per"] or "each").lower()
    unit, cur, about = number(price["n"]), price["cur"] or "", "about " if price["about"] else ""
    asked = None if share else _ASKED_COUNT.search(question)
    count = _count(asked["n"] or asked["m"]) if asked else _count_in(note, sentence, per)
    if not count:
        return None
    if share:
        return _say_share(question, count, unit, cur, (note, sentence))
    label = "a night" if per == "night" else "each" if per == "each" else f"a {per}"
    return reply(f"**{about.capitalize()}{said(unit * count, cur)}** altogether: {count} × {about}{said(unit, cur)} {label}.", (note, sentence))


# --- how much covers it --------------------------------------------------------------------------------------

_COVER_ASK = lazy_compile(r"\bhow (?:much|many)\b.*\b(?:do|will|should) (?:i|we) (?:need|buy|get)\b|\bhow many (?:tins|litres|liters|bags|packs|boxes|rolls)\b", re.I)
_COVERS = lazy_compile(r"\b(?:one|1|a|each) (?P<unit>litre|liter|tin|bag|pack|box|roll|can)\b[^.]*?\bcovers? (?:about )?(?P<n>\d+(?:\.\d+)?) ?(?P<sq>square (?:metres?|meters?|feet)|sq\.? ?m|m2|m²)", re.I)
_AREA = lazy_compile(r"(?:(?:is|are) )?(?:about |around |roughly )?(?P<n>\d+(?:\.\d+)?) ?(?:square (?:metres?|meters?|feet)|sq\.? ?m\b|m2\b|m²)", re.I)
_COATS = lazy_compile(rf"\b(?P<n>{_COUNT_WORD}) coats?\b", re.I)


def _covering(ctx: Ctx, question: str) -> tuple[dict, str, re.Match, str, re.Match, int] | None:
    """`(note, what one covers, that rate, the area line, the area, coats)` of the note asked about."""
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
    return top, covering, rate, area[0], area[1], coats


def coverage(ctx: Ctx, question: str) -> Reply | None:
    if not (held := _covering(ctx, question)):
        return None
    note, covering, rate, area_line, area, coats = held
    size, each = number(area["n"]), number(rate["n"])
    need = size * coats / each
    unit = rate["unit"].lower()
    loose = unit in ("litre", "liter")
    amount = f"About {said(round(need, 1))}" if loose else f"{math.ceil(need)}"
    plural = unit if amount.endswith(" 1") or amount == "1" else f"{unit}es" if unit == "box" else f"{unit}s"
    working = f"{said(size)} m² × {coats} coat{'s' if coats > 1 else ''} ÷ {said(each)} m² a {unit}"
    return reply(f"**{amount} {plural}**: {working}{'' if loose else f' = {said(round(need, 2))}, rounded up'}.", (note, area_line), (note, covering))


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
        out += [
            (sentence, m["label"].strip(), number(m["n"]), bool(m["about"]), m["cur"] or "")
            for part in re.split(r"[,;]\s+(?=[A-Za-z])|\.$", sentence) if (m := _ROW.match(part.strip())) and not _INCOME.search(m["label"])
        ]
    return out


def _list_asked(ctx: Ctx, question: str) -> tuple[dict, list] | None:
    """The note and rows of the list asked to be added up."""
    if not _SUM_ASK.search(question):
        return None
    lists = [(n, rows) for n in live(ctx) if len(rows := _rows(n)) >= 3]
    if (years := _YEAR_ASKED.findall(question)):
        lists = [(n, r) for n, r in lists if any(y in str(n.get("content")) for y in years)]
    return _list_meant(lists, stems(question) - _SUM_NOISE)


def _list_meant(lists: list, wanted: set) -> tuple[dict, list] | None:
    """The list the words asked name; with none, one that says it is money going out, else the newest."""
    if wanted:
        top = best([n for n, _r in lists], wanted)
        return next(((n, r) for n, r in lists if n is top), None)
    named = [(n, r) for n, r in lists if re.search(r"\b(?:bills?|money|budget|outgoings|rent)\b", str(n.get("content")), re.I)] if len(lists) > 1 else []
    return next(iter(named or lists), None)


def bills(ctx: Ctx, question: str) -> Reply | None:
    if not (held := _list_asked(ctx, question)):
        return None
    note, rows = held
    cur = next((c for *_x, c in rows if c), "")
    if not cur:
        cur = next((m for m in re.findall(r"[£$€]", str(note.get("content")))), "")
    total = sum(v for _s, _l, v, _a, _c in rows)
    roughly = "About " if any(a for _s, _l, _v, a, _c in rows) else ""
    parts = " + ".join(f"{label} {said(value, cur)}" for _s, label, value, _a, _c in rows)
    return reply(f"**{roughly}{said(total, cur)}**: {parts}.", *[(note, s) for s, *_x in rows])


_BILLS_ASK = lazy_compile(
    r"^(?:(?:so|and|ok|can you|please) )*(?:what|which|list|show me|tell me)(?: are| all)?(?: of)?(?: (?:my|our|the))?(?: (?:monthly|regular|household|other))? (?:bills|outgoings|direct debits|standing orders)"
    r"(?: (?:do|have|are|must|should) (?:i|we|there)(?: (?:have|pay|got|to|got to))*(?: (?:every|each|a|per) month)?)?$"
    r"|^what do (?:i|we) pay (?:for )?(?:every|each|a|per) month$", re.I)
#: What a household is billed for, beside an amount.
_HOUSEHOLD = lazy_compile(
    r"\b(?:bills?|rent|mortgage|electric(?:ity)?|gas|energy|water|council tax|broadband|wifi|internet|phone contract|sim|tv licen[cs]e|insurance|direct debit|standing order|subscription|netflix|spotify)\b", re.I)


def _bill_row(held: tuple[dict, str]) -> str:
    """The line as written, itself the link where it is what its note is named by."""
    note, line = held
    if line.lower().startswith(title(note).rstrip(" .…").lower()):
        return f"- [{line.rstrip('.')}](#/notes/{note['id']})"
    return f"- {composer_study._link(note)}: {line}"  # noqa: SLF001


def each_bill(ctx: Ctx, question: str) -> Reply | None:
    """"What bills do I have": each line that names one with its amount, as written, not the one that says "bill"."""
    if not _BILLS_ASK.search(question):
        return None
    held = [(n, s) for n in live(ctx) for s in sentences(n, ticked=False) if _HOUSEHOLD.search(s) and re.search(AMOUNT, s) and not _INCOME.search(s)]
    held = list({s.lower().rstrip(". "): (n, s) for n, s in held}.values())  # one written down twice is one bill
    if len(held) < 2 or any(len(_rows(n)) >= 3 for n, _s in held):
        return None  # one bill is an answer of its own, and a list of bills is shown whole
    out = Reply(f"Your notes hold {count_word(len(held))} bills:\n" + "\n".join(map(_bill_row, held)))
    out.cites = [{"note_id": n["id"], "sentence": s} for n, s in held]
    return out


# --- who owes whom ----------------------------------------------------------------------------------------------

_DEBT_ASK = lazy_compile(r"\b(?:owes?|owing|owed)\b", re.I)
_DEBT_QUESTION = lazy_compile(r"^(?:and |so )?(?:who|what|how much|does|do|is|am|are)\b", re.I)
_NAME = r"(?P<who>[A-Z][a-z]+(?: [A-Z][a-z]+)?)"
_FIGURE = r"(?P<sum>(?:about )?[£$€]\s?\d[\d,]*(?:\.\d+)?)"
_FOR = r"(?P<why>(?: for| from)[^.;,]*)?"
_THEY = lazy_compile(rf"\b{_NAME} (?:still )?owes me {_FIGURE}{_FOR}")
_THEY_LATE = lazy_compile(rf"\b{_NAME} (?:still )?owes me{_FOR.removesuffix('?')} {_FIGURE}")
_MINE = lazy_compile(rf"\bI (?:still )?owe {_NAME} {_FIGURE}{_FOR}")
#: "Lent Tom £60 on 11 Dec for the gig tickets" is Tom owing it, "borrowed £20 from Sam" is owing Sam.
_ON_A_DAY = rf"(?i: (?:back )?on (?:\d{{1,2}}(?:st|nd|rd|th)? (?:{MONTH_ANY})|{WEEKDAY_ANY})\b)?"
_LENT = lazy_compile(rf"(?:^|\bI (?:have )?)(?i:lent) {_NAME} {_FIGURE}{_ON_A_DAY}{_FOR}")
_BORROWED = lazy_compile(rf"(?:^|\bI (?:have )?)(?i:borrowed) {_FIGURE} (?:from|off) {_NAME}{_ON_A_DAY}{_FOR}")
_PAID = lazy_compile(r"\b(?:paid (?:me |him |her |them )?back|settled|paid up|all square)\b", re.I)


#: "He paid £20 back on 15 Dec", "paid me back £20": part of a debt its note tells before.
_PART_BACK = lazy_compile(r"\b(?:paid|gave|sent|transferred) (?:me |him |her |them )?(?:(?P<a>[£$€]\s?\d[\d,]*(?:\.\d+)?) back|back (?P<b>[£$€]\s?\d[\d,]*(?:\.\d+)?))", re.I)


def _debts_written(ctx: Ctx) -> tuple[list, list, list]:
    """`(owed to you, owed by you, the lines cited)` of every debt the notes hold that is not ticked or paid."""
    theirs, mine, cited = [], [], []
    for note in live(ctx):
        held, back = [], []
        for sentence in sentences(note, ticked=False):
            back += [(note, sentence, m["a"] or m["b"]) for m in _PART_BACK.finditer(sentence)]
            if not _PAID.search(sentence):
                held += [(into, m, (note, sentence)) for pattern, into in ((_THEY, theirs), (_THEY_LATE, theirs), (_MINE, mine), (_LENT, theirs), (_BORROWED, mine)) for m in pattern.finditer(sentence)]
        for into, m, line in held:
            left = _left_to_pay(m["sum"], [paid for *_x, paid in back]) if len(held) == 1 else m["sum"]
            if left:
                into.append((m["who"], left, (m["why"] or "").rstrip()))
                cited += [line] + [(n, s) for n, s, _paid in back if left != m["sum"]]
    return theirs, mine, cited


def _left_to_pay(lent: str, back: list[str]) -> str:
    """"£60" less the "£20" a later line of its note says came back; empty when that is all of it."""
    if not back:
        return lent
    left = number(re.sub(r"[^\d.]", "", lent)) - sum(number(re.sub(r"[^\d.]", "", b)) for b in back)
    return "" if left <= 0 else said(left, re.search(r"[£$€]", lent)[0])


def _a_stranger(low: str) -> bool:
    """The ask is about a person, and not one of anybody, money or oneself."""
    someone = re.search(r"\b(?:owe|owes) (?!me\b|who\b|anyone\b|anybody\b|someone\b|people\b|money\b)[a-z]", low)
    return bool(someone) and not re.search(r"\bwho owes|do i (?:still )?owe (?:anyone|anybody|people|money)", low)


def _sides_asked(low: str) -> tuple[bool, bool]:
    """Whether what is owed to you, and what you owe, is asked for: both when neither is picked out."""
    theirs = bool(re.search(r"\bowes? (?:who )?me\b|\bowes? (?:who|money)\b|\bwho owes\b|\bowed to me\b|\bam i owed\b", low))
    mine = bool(re.search(r"\b(?:do|did) i (?:still )?owe\b|\bi owe\b|\bdo i have to pay\b|\bwho owes (?:who|whom)\b|\bam i owing\b", low))
    return (theirs, mine) if theirs or mine else (True, True)


def _debt_lines(theirs: list, mine: list, named: list, sides: tuple[bool, bool]) -> list[str]:
    """A line a debt, of the sides asked and, where a person is named, theirs alone."""
    if named:
        theirs, mine = [r for r in theirs if r[0].lower() in named], [r for r in mine if r[0].lower() in named]
    lines = [f"{who} owes you {amount}{why}." for who, amount, why in theirs] if sides[0] else []
    return lines + ([f"You owe {who} {amount}{why}." for who, amount, why in mine] if sides[1] else [])


_ANYONE_AT_ALL = lazy_compile(r"^(?:and |so )?(?:who (?:still )?owes me|who do i (?:still )?owe|(?:does|do) any(?:one|body) (?:still )?owe me|do i owe any(?:one|body))(?: any)?(?: (?:money|cash|anything))?$", re.I)


def _written_debt(sentence: str) -> bool:
    return any(p.search(sentence) for p in (_THEY, _THEY_LATE, _MINE, _LENT, _BORROWED))


def _no_debt(ctx: Ctx, question: str, sides: tuple[bool, bool]) -> Reply | None:
    """Their own money asked for, and none written down: said so, never a card on lending."""
    if not _ANYONE_AT_ALL.match(question.strip(" ?!.")) or any(_OF_DEBT.search(s) and re.search(r"\d", s) and not _PAID.search(s) and not _written_debt(s) for n in live(ctx) for s in sentences(n, ticked=False)):
        return None
    return Reply(f"No note says {'anyone owes you' if sides[0] else 'you owe anyone'} money.")


#: Money between people, in words the reader above may not follow: those notes are the composer's to tell.
_OF_DEBT = lazy_compile(r"\b(?:ow(?:e|es|ed|ing)|lent|loaned|borrowed|iou)\b", re.I)


def debts(ctx: Ctx, question: str) -> Reply | None:
    if not (_DEBT_ASK.search(question) and _DEBT_QUESTION.match(question)):
        return None
    theirs, mine, cited = _debts_written(ctx)
    low = question.lower()
    names = {who.lower(): who for who, _s, _w in [*theirs, *mine]}
    named = [n for n in names if re.search(rf"\b{re.escape(n)}\b", low)]
    if not named and _a_stranger(low):
        return None  # a person no note has a debt with
    sides = _sides_asked(low)
    lines = _debt_lines(theirs, mine, named, sides)
    if not lines and not named and cited:  # only the other side is written down: say so, and tell it
        lines = [f"No note says {'you owe anyone' if sides[1] else 'anyone owes you'}, but"] + _debt_lines(theirs, mine, named, (True, True))
    return reply(" ".join(lines), *cited) if lines and cited else _no_debt(ctx, question, sides)


# --- a present given --------------------------------------------------------------------------------------------

_GAVE_ASK = lazy_compile(r"^(?:and |so )?what (?:did|have) (?:i|we) (?:get|got|give|gave|given|buy|bought) (?:for )?(?:my )?(?P<who>[\w'-]+) (?:for|at) (?P<when>[\w' -]+)$", re.I)


def given(ctx: Ctx, question: str) -> Reply | None:
    """"What did I get dad for Christmas" from a list of who got what: "Dad: gardening gloves. Nia: lego"."""
    asked = _GAVE_ASK.match(question.rstrip(" ?!."))
    if not asked:
        return None
    wanted, line = stems(asked["when"]), re.compile(rf"^(?:[-*] )?(?P<who>{re.escape(asked['who'])}): (?P<what>[^:]+)$", re.I)
    for note in live(ctx):
        if not wanted <= stems(str(note.get("content") or "")):
            continue
        for sentence in sentences(note):
            if found := line.match(sentence.strip().rstrip(".")):
                return reply(f"You got {found['who']} {found['what'].strip()}.", (note, sentence))
    return None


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


def _all_in(words: set[str], note: dict) -> bool:
    """Every named word is in the note, or "half the lasagne recipe" scales the dal for sharing "recipe". "Mums soup" is "Mum's soup"."""
    held = stems(str(note.get("content") or ""))
    return all(w in held or w.removesuffix("s") in held for w in words - {"recipe", "curry"})


def _recipe_asked(ctx: Ctx, question: str) -> tuple[re.Match | None, re.Match | None, dict] | None:
    """`(the "half the" match, the "for 6" match, the recipe note)`; one of the matches is None."""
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
    if not note or not _all_in(stems(what), note):
        return None
    return by_word, scaled, note


def recipe(ctx: Ctx, question: str) -> Reply | None:
    if not (held := _recipe_asked(ctx, question)):
        return None
    by_word, scaled, note = held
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


def _trips(ctx: Ctx) -> list[tuple[dict, list]]:
    """Each note listing two or more stays, with them."""
    held = [(n, [(s, m) for s in sentences(n) for m in _STAY.finditer(s)]) for n in live(ctx)]
    return [(n, stays) for n, stays in held if len(stays) >= 2]


def _stays_asked(ctx: Ctx, question: str) -> tuple[dict, list] | None:
    """The trip note asked about and the stays it lists."""
    if composer_span.counts(question) or not (_NIGHTS_ASK.search(question) and _ALL.search(question)):
        return None
    held = _trips(ctx)
    wanted = stems(question) - _STAY_NOISE
    top = best([n for n, _s in held], wanted) if wanted else (held[0][0] if len(held) == 1 else None)
    if not top or (wanted and not overlap(wanted, top)):
        return None
    return top, next(s for n, s in held if n is top)


def nights(ctx: Ctx, question: str) -> Reply | None:
    if not (held := _stays_asked(ctx, question)):
        return None
    note, stays = held
    unit = stays[0][1]["unit"].rstrip("s")
    total = sum(int(m["n"]) for _s, m in stays)
    parts = " + ".join(f"{m['place']} {m['n']}" for _s, m in stays)
    return reply(f"**{total} {unit}s**: {parts}.", *[(note, s) for s, _m in stays])


READERS = (debts, given, recipe, bills, each_bill, coverage, nights, priced)
