"""Amounts and measures worked out from the notes (2026-10-30 sweep).

"How much have I spent this month" and "what's my biggest expense" found
nothing, or quoted the spending note whole: the answer is a sum or a
maximum of the amounts the notes hold, so it is computed here and every
figure is cited to the sentence it came from. Money owed, lent or earned is
not spending and is left out. A distance, a weight or a stretch of time
is added up the same way, in the unit table the converter uses ("how far
did I run", "how many hours did I spend on the deck"). No model, and the
same with one on.
"""

from __future__ import annotations

import functools
import re
from datetime import date, datetime, time
from typing import NamedTuple

from tessellate.ai import arithmetic, composer_money_goal, composer_money_scan, realise
from tessellate.ai.composer_money_window import _in_window, _month_asked, _Win, _window_asked
#: `left_out_line` is read by the chat routes through this front door (tests/test_composer_boundary.py).
from tessellate.ai.composer_money_scan import Scanned, left_out_line

__all__ = ["left_out_line"]
from tessellate.ai import composer, composer_frame, composer_lists, moved_on, recognise
from tessellate.ai.composer_ask import user_today
from tessellate.core.calendar_words import day_said
from tessellate.core.lazyre import lazy_compile

#: "How much money have I recorded I've spent" and "what have I spent so far"
#: are the same total: the ask can say where the figures are kept.
_SPENT = lazy_compile(
    r"^(?:how much|what) (?:money )?(?:have|did|do|has) (?:i|we) "
    r"(?:(?:really|actually|ever|just|already|even) )?(?:(?:recorded|logged|noted|tracked|written(?: down)?|put down)(?: (?:that|as))? (?:(?:i|we)(?:'ve| have|ve)? )?)?"
    r"(?:spen[dt]|paid|pay|spending)\b(.*)$",
    re.I,
)
#: "How much grocery spending have I recorded", "what's my recorded travel
#: spending": the subject sits before the noun (stress run 2026-10-30).
_KIND_SPENT = lazy_compile(r"^(?:how much|what(?:'s|s| is)?) (?:my |our )?(?:recorded |paid )?(?P<tail>\S.*)$", re.I)
_KIND_NOUNS = frozenset({"spending", "expense", "expenses", "cost", "costs"})
_KIND_RECORDED = lazy_compile(r"^(?:have|did|do) (?:i|we) (?:recorded|logged|noted|tracked|got|have)\b", re.I)


def _kind_spent(q: str) -> tuple[str, str] | None:
    """(subject, rest) of "how much grocery spending have I recorded", or
    None. The noun is found word by word, not by a pattern that could split
    the subject many ways (CodeQL)."""
    m = _KIND_SPENT.match(q)
    words = m.group("tail").split(" ") if m else []
    at = next((i for i, w in enumerate(words) if w.lower().rstrip("?.!,") in _KIND_NOUNS), 0)
    if at < 1 or not all(re.fullmatch(r"[\w'-]+", w) for w in words[:at]):
        return None
    rest = " ".join(words[at + 1:])
    recorded = _KIND_RECORDED.match(rest)
    return " ".join(words[:at]), rest[recorded.end():] if recorded else (" " + rest if rest else "")


#: "What's my total spending", "total spent in October".
_TOTAL = lazy_compile(
    r"^(?:and )?(?:what(?:'s|s| is| was)? )?(?:my |our |the )?(?:total|net|gross) (?:of )?(?:all )?(?:(?:what|that) (?:i|we)(?:'ve| have)? )?(?:my |the )?(?:recorded )?(?:outgoing )?"
    r"(?:spend(?:ing)?|spent|expenses?|payments?|purchases?)\b(.*)$",
    re.I,
)
#: "What do my October payments add up to", "how much was the hotel altogether".
_ADD_UP = lazy_compile(
    r"^what do (?:my|the|our) (?P<subject>(?:(?!(?:payments|expenses|purchases|spending|costs)\b)[\w'-]+ )*)(?:payments|expenses|purchases|spending|costs) (?:add up to|come to|total)\b(?P<rest>.*)$"
    r"|^how much (?:was|were|did) (?:the|my|our) (?P<thing>(?:(?!(?:cost|altogether|in|all|overall)\b)[\w'-]+ )*(?!(?:cost|altogether|in|all|overall)\b)[\w'-]+) (?:cost )?(?P<all>altogether|in total|all up|overall)\??$",
    re.I,
)
#: "How much is left on my hotel bill", "how much travel money is still unpaid".
_DUE_ASK = lazy_compile(
    r"^how much (?P<subject>(?:(?!(?:money|is|do)\b)[\w'-]+ )*)(?:money )?(?:is|do i have) (?:still )?(?:explicitly )?(?:left (?:to pay )?(?:on|for)|owing|unpaid|outstanding|due)\b(?P<rest>.*)$",
    re.I,
)
#: A question about a word, not an amount: "what did I mean by recorded spending".
_ABOUT_WORDS = lazy_compile(r"\b(?:mean|meant|meaning|referring|refer|stand for|define|definition)\b", re.I)
_MOST = lazy_compile(r"^what(?:'s| is| was| were)? (?:my|the|our) (biggest|largest|highest|smallest|cheapest|lowest|priciest) (.+)$", re.I)
_MONEY_NOUNS = frozenset({"expense", "expenses", "cost", "costs", "bill", "bills", "purchase", "purchases", "payment", "payments", "spend", "spending"})
_SMALL = frozenset({"smallest", "cheapest", "lowest"})
#: "Sam paid me £50", "sold the bike for £80", "got £50 birthday money": money that came in. The words alone say nothing:
#: "a sold-out gig", "the invoice Sam sent me" and "a £12 selling fee" are all of things paid for (review 1226).
_SUM = r"(?:[$£€]\s?\d[\d,.]*|\d[\d,.]*\s?(?:pounds?|quid|dollars?|bucks|euros?)\b)"
_BILLED = r"(?!\s*(?:invoice|bill|quote|receipt|fine)\b)"
_IN = lazy_compile(
    r"\b(?:paid|pays) (?:me|us)\b"
    rf"|\b(?:gave|gives|sent|transferred) (?:me|us) (?:back )?(?:the |an? |another |about )?{_SUM}{_BILLED}"
    rf"|\bpaid {_SUM} (?:to (?:me|us)\b|(?:in)?to (?:my|our) (?:\w+ )?account\b)"
    rf"|\b(?:got|received) (?:the |another |about )?{_SUM} (?:back|from|for|in (?:cash|tips|change)|cash|(?:\w+ ){{0,2}}(?:money|gift|bonus|tips?)(?! for\b))\b"
    rf"|{_SUM} (?:came|comes|has come) in\b|\breimburs\w+ (?:me|us)\b"
    r"|\bgot paid\b|\breceived\b(?!.*\b(?:invoice|bill|quote|receipt|fine)\b)|^\W*selling\b(?! (?:fee|cost|charge)s?\b)|\bsold\b(?!-| out\b| to (?:me|us)\b| by\b)", re.I)
#: The person's own paying, which no word of money coming in outweighs.
_I_PAID = lazy_compile(r"(?:^\W*|\b(?:i|we)(?:'ve| have)?(?: just| also)? )(?:paid|spent|bought|spend|pay)\b", re.I)


def _clauses(text: str) -> list[str]:
    return re.split(r"[;,.](?!\d)|\band\b", text)


def _came_in(clause: str) -> bool:
    return bool(_IN.search(clause)) and not _I_PAID.search(clause)


#: Clauses about money that is not spent: owed, earned, a target, a budget,
#: an asking price, a balance still due, or an amount the note denies ("not
#: $320 each way"). A refund is read apart (`_REFUND`) and taken off.
_NOT_SPENT = lazy_compile(
    r"\b(?:owes?|owed|lent|lend|borrow\w*|earn\w*|salary|income|refund\w*|saved|savings|save|goal|targets?|budget\w*"
    r"|listing|listed|asking|quoted|due|balance|unpaid|reached|aim\w*|limit|cap)\b|\bnot\s+(?:[A-Z]{3}\s*)?[$£€]"
    #: "keep food under $100" is the aim, not money spent (gold answer 15).
    r"|\bkeep(?:\s+\w+){0,4}\s+(?:under|below)\b",
    re.I,
)
_REFUND = lazy_compile(r"\brefund\w*\b", re.I)
#: A goal or a plan is not a measure done: "Q1: run a 10k" adds nothing.
_PLANNED = lazy_compile(r"\b(?:goals?|plan(?:s|ned|ning)?|targets?|want(?:s|ed)? to|aim(?:s|ing)? to|hope to|going to|will|should|wishlist)\b", re.I)
#: A stretch still to come, said of any quantity: "another 5 hours to go".
_DUE_LEFT = lazy_compile(
    r"\b(?:due|unpaid|owing|outstanding|remaining|to go|still (?:to|need|left|owed)|left (?:to|over|on|until|before))\b", re.I,
)
#: Words that make a clause no quantity done: a plan, a goal or budget, a
#: balance still to come, a refund (read apart and taken off).
_NOT_DONE = lazy_compile(_PLANNED.pattern + r"|\bbudget\w*|\blimits?\b|\baim\w*|" + _REFUND.pattern + "|" + _DUE_LEFT.pattern, re.I)
#: A balance still owed, said beside the total so it is not mistaken as missed.
_STILL_DUE = lazy_compile(r"\b(?:due|unpaid|balance|haven't paid|not paid)\b", re.I)
#: A note is a spending note when its title or text says so.
_SPENDING = lazy_compile(r"\b(?:spen[dt]\w*|expenses?|costs?|paid|charged|bought|purchases?|bills?|receipts?|shop\w*|subscriptions?)\b", re.I)
_DATE_TAIL = lazy_compile(r"(?<!\s)\s+(?:on|in|at|from|for)\s+.*$", re.I)


class Item(NamedTuple):
    label: str
    symbol: str
    value: float
    view: object
    sentence: object


_VERB = lazy_compile(r"^(?:i\s+)?(?:paid|spent|bought|charged|cost|was|were|aud|usd|gbp|eur|nzd|cad)\b\s*", re.I)
#: Word by word: a blank run is split one way only (CodeQL).
_AFTER = lazy_compile(r"^\s*(?:for|on|at|to)\s+(?P<what>[\w'-]+(?:\s+[\w'-]+)*?)(?:\s+(?:to|because|as|in|on)\b.*)?\s*$", re.I)


#: A clause longer than this has no label to read after its amount: `_AFTER` tries a connector word at every
#: word and each try runs to the end of the line, so a 50,000-character line cost seconds (review 1109).
AFTER_MAX = 400


def _after_what(rest: str):
    return _AFTER.match(rest) if len(rest) <= AFTER_MAX else None


_LABEL_TAIL = frozenset({"is", "are", "was", "were", "cost", "costs", "costing", "about", "me", "us"})


def _what(clause: str, at: int, end: int, last: str) -> str:
    """What an amount bought: the words before it ("Groceries $86"), else the
    words after it ("Paid $42 for the plumber", "$24 at the market"), else
    the clause before's label."""
    before = clause[:at]
    while (cut := _VERB.sub("", before.strip())) != before.strip():
        before = cut
    words = [w for w in re.sub(r"[^\w\s'-]", " ", _DATE_TAIL.sub("", before)).split() if w.lower() not in ("and", "the", "a", "an", "my", "for")]
    #: "Flights cost $420" is flights, not "flights cost" (audit 1030 Z32).
    while words and words[-1].lower() in _LABEL_TAIL:
        words.pop()
    if words:
        #: "Paid rent: rent $280" is rent, said once.
        return " ".join(dict.fromkeys(words[-3:]))
    after = _after_what(clause[end:])
    #: "$112 on the 17th" is when, not what: it keeps the clause before's label.
    #: "$84 on groceries this week" is groceries: a window after the thing is dropped, not the label.
    thing = " ".join(recognise.without_windows(after.group("what")).split()) if after else ""
    if not thing or re.search(r"[0-9]", thing) or set(thing.lower().split()) & recognise.MONTH_NAMES:
        return last
    return re.sub(r"^my\b", "your", thing)


def _moved(clause: str, said: list) -> bool:
    """"Discounted from $150 to $68": the first figure is where it was, the
    last is where it went."""
    between = clause[said[0].end:said[1].at]
    return bool(re.search(r"\bfrom\s+(?:[A-Z]{3}\s*)?$", clause[:said[0].at], re.I) and re.fullmatch(r"\s*(?:down |up )?to\s*(?:[A-Z]{3}\s*)?", between, re.I))


def _read(text: str, dimension: str = "money") -> list:
    """The measures of one dimension in `text`, left to right: money is read
    by the same reader as a distance or a stretch of time. A price with no sign is read
    only when the clause holds no signed amount; a bare whole number may be a count."""
    found = [m for m in recognise.measures(text) if m[0] == dimension]
    return found or (recognise.bare_money(text) if dimension == "money" else [])


#: What is still to pay is part of what a bill comes to ("deposit £60, balance £140"), though it is not spent yet.
_OF_THE_BILL = lazy_compile(r"\b(?:due|balance|unpaid|quoted)\b", re.I)


def _counts(clause: str, refunds: bool, dimension: str, billed: bool) -> bool:
    """Whether a clause's amount belongs in the sum: spent (or done), or given back when refunds are asked for."""
    if dimension == "money" and _came_in(clause) or bool(_REFUND.search(clause)) != refunds:
        return False
    told = _OF_THE_BILL.sub(" ", clause) if billed else clause
    return refunds or not (_NOT_SPENT if dimension == "money" else _NOT_DONE).search(told)


def _clause_items(view, sentence, refunds: bool, dimension: str = "money", billed: bool = False) -> list[Item]:  # noqa: ANN001
    found: list[Item] = []
    last = ""
    for clause in _clauses(sentence.text):
        said = _read(clause, dimension)
        if not said or not _counts(clause, refunds, dimension, billed):
            continue
        #: "Discounted from $150 to $68": what was paid is where the price went.
        pick = said[-1] if len(said) > 1 and _moved(clause, said) else said[0]
        #: "2 x £45" is £90 spent (audit 1222).
        whole = arithmetic.times(clause, pick.at, pick[1]) if dimension == "money" else None
        last = _what(clause, whole[2] if whole else pick.at, pick.end, last) or _note_name(view)
        found.append(Item(last, pick[2], whole[1] if whole else pick[1], view, sentence))
    return found


def _about(view, sentence, subject: list[str], test=all) -> bool:  # noqa: ANN001
    """Whether an amount is about the asked subject: its sentence, its note's
    title, tags or category name it ("the plumber", #groceries, "eating out"
    for #eating-out)."""
    if not subject:
        return True
    have = set(sentence.words) | set(view.title_words) | set(view.filed_words)
    #: A compound names its stem: "books" finds "Bookshop receipt", "rent" "Rental bond".
    return test(st in have or (len(st) >= 4 and any(w.startswith(st) for w in have)) for st in subject)


def _items(views: list, win: _Win | None = None, subject: list[str] | None = None, refunds: bool = False, dimension: str = "money", forms: frozenset = frozenset()) -> list[Item]:
    """The quantities about every subject word, else about any of them ("your
    hotel bill" when no note says "bill")."""
    return _items_by(views, win, subject, refunds, all, dimension, forms) or (_items_by(views, win, subject, refunds, any, dimension, forms) if subject and len(subject) > 1 else [])


def _noted(views: list, dimension: str) -> list:
    """Money is read in the notes that are about spending; another quantity in any note."""
    if dimension != "money":
        return views
    return [v for v in views if _SPENDING.search(str(v.title) + " " + " ".join(s.text for s in v.sentences[:3])) or _REFUND.search(str(v.title))]


def _is_done(view, sentence, dimension: str, forms: frozenset) -> bool:  # noqa: ANN001
    """A quantity other than money counts when its sentence is no plan and
    says the doing asked ("ran", "run"); money counts wherever it stands."""
    if dimension == "money":
        return True
    said = set(re.findall(r"[a-z]+", (sentence.text + " " + str(view.title)).lower()))
    return (not forms or bool(forms & said)) and not _PLANNED.search(sentence.text + " " + str(view.title))


def _names_subject(label: str, subject: list[str] | None) -> bool:
    return bool(subject) and any(st in set(composer._words(label)) for st in subject)  # noqa: SLF001


def _view_items(view, subject: list[str] | None, refunds: bool, test, dimension: str, forms: frozenset) -> list[Item]:  # noqa: ANN001
    """One note's amounts about the subject. A note that names it in one sentence does not lend it to another that
    never says it ("The wok is costing me $25" under a "Dumpling night" title)."""
    kept = []
    for sentence in view.sentences:
        if _about(view, sentence, subject or [], test) and _is_done(view, sentence, dimension, forms):
            items = _clause_items(view, sentence, refunds, dimension)
            #: "$84 on groceries and $35 on fuel": the sentence is about groceries, its fuel is not.
            named = [i for i in items if _names_subject(i.label, subject)]
            kept.append((sentence, named or items, bool(named)))
    #: Money only: a note's times are all spent on what it is about ("Rested the dough for 12 hours" under "# Sourdough loaf").
    said = dimension == "money" and any(named for _, _, named in kept)
    return [i for sentence, items, named in kept for i in items if named or not said or _names_subject(" ".join(sentence.words), subject)]


def _items_by(views: list, win: _Win | None, subject: list[str] | None, refunds: bool, test, dimension: str = "money", forms: frozenset = frozenset()) -> list[Item]:  # noqa: ANN001
    found = []
    for view in sorted(_noted(views, dimension), key=lambda v: v.rank):
        if not _in_window(view, win):
            continue
        found.extend(_view_items(view, subject, refunds, test, dimension, forms))
    return found


def _still_due(views: list, win: _Win | None, subject: list[str], dimension: str = "money") -> list[Item]:
    return _due_by(views, win, subject, all, dimension) or (_due_by(views, win, subject, any, dimension) if len(subject) > 1 else [])


#: A balance or a stretch still to come: money says "another $160 is due",
#: any other quantity "another 5 hours to go" or "8 km left".
_DUE_CLAUSE = lazy_compile(r"\b(?:another|balance|due|unpaid)\b", re.I)


def _due_by(views: list, win: _Win | None, subject: list[str], test, dimension: str = "money") -> list[Item]:  # noqa: ANN001
    due = []
    money = dimension == "money"
    said, clause_words = (_STILL_DUE, _DUE_CLAUSE) if money else (_DUE_LEFT, _DUE_LEFT)
    for view in views:
        if not _in_window(view, win) or (money and not _SPENDING.search(" ".join(s.text for s in view.sentences))):
            continue
        for sentence in view.sentences:
            if _about(view, sentence, subject, test) and said.search(sentence.text):
                due.extend(
                    Item(_note_name(view), found[0][2], found[0][1], view, sentence)  # noqa: SLF001
                    for clause in re.split(r"[;,.](?!\d)", sentence.text)
                    if (found := _read(clause, dimension)) and clause_words.search(clause)
                )
    return due


def _money(symbol: str, value: float) -> str:
    return f"{symbol}{value:,.2f}" if value % 1 else f"{symbol}{int(value):,}"


def _cite_all(out, items: list[Item], said: str) -> None:  # noqa: ANN001
    seen = set()
    for item in items:
        key = id(item.sentence)
        if key not in seen:
            seen.add(key)
            composer_lists._cite(out, item.view, item.sentence, said)  # noqa: SLF001


#: The words of a money question that set its window or its manner, not its subject.
_WINDOW = lazy_compile(
    r"\b(?:so far|altogether|all up|in total|overall|"
    r"(?:before|after) refunds?|across the notebook|in (?:these|my) notes|(?:have i |i've )?recorded|actually|explicitly|"
    r"net|gross|total|(?:that )?(?:have|has|with) amounts?|(?:in |during |for |on |over |across |throughout )?(?:" + "|".join(sorted(recognise.MONTH_NAMES - {"may"})) + r")(?:\s+(?:of\s+)?20\d\d)?|(?:in |of |during )?(?:this|last) year|(?:in |of )20\d\d)\b",
    re.I,
)
#: Built at the first question, not at import: stemming loads the English list (about 160 ms).
@functools.cache
def _stop() -> frozenset[str]:
    return frozenset(composer._words("me my i in on for of the a an to have has did do is it that from all money spent spend spending paid pay amounts amount outgoing payments payment expenses expense notes note these this and with you your"))  # noqa: SLF001


_AUX = frozenset("is are was were am be been being do does did have has had there it actually really recorded logged noted tracked".split())


def _subject(rest: str) -> tuple[list[str], str]:
    """The stems of what the money went on, and those words as typed ("the plumber")."""
    said = " ".join(_WINDOW.sub(" ", recognise.without_windows(re.sub(r"\b(?:of )?20\d\d\b", " ", re.sub(r"[^\w\s'-]", " ", rest)))).split())
    said = re.sub(r"^(?:on|for|to|in)\s+", "", said, flags=re.I)
    said = re.sub(r"\bmy\b", "your", said, flags=re.I)
    #: "book spending is actually recorded": the subject stops at the verb.
    words = said.split()
    said = " ".join(words[:next((i for i, w in enumerate(words) if w.lower() in _AUX), len(words))])
    stems = [w for w in composer._words(said) if w not in _stop()]  # noqa: SLF001
    return stems, said if stems else ""


def _one_of_several(items: list, views: list, win: _Win | None, subject: list[str]) -> bool:
    """One amount in a note of several, with no refund or balance beside it: nothing to add up, so the digest says it
    with its week and what sits beside it (gold answer 15). Another sentence's spend makes it a sum of one (L-chat-320)."""
    if len(items) != 1 or len(_read(" ".join(s.text for s in items[0].view.sentences if not any(_came_in(c) for c in _clauses(s.text))))) <= 1:
        return False
    #: "Rent is $300 a week" beside "Paid rent $280": the sum says both, the paid and the standing amount.
    view, said = items[0].view, items[0].sentence
    if any(not _a_rate(i) for s in view.sentences if s is not said for i in _clause_items(view, s, False)) or any(r[1].sentence is not said for r in _rates([view], subject)):
        return False
    return not _items(views, win, subject, refunds=True) and not _still_due(views, win, subject)


#: What an untitled note says was bought ("I just bought a new gaming mouse
#: discounted from $150 to $68": "a new gaming mouse"), its name in a list of
#: spending rather than the whole sentence with its old price (INBOX 1456).
_BOUGHT = lazy_compile(
    r"\b(?:bought|purchased|ordered|got|paid for)\s+(?P<what>(?:(?!for|at|from|on|discounted|reduced|marked|haha|lol)[\w'-]+\s?){1,5})",
    re.I,
)


#: A figure and its unit in a name ("5km", "a 10 km run"): the answer says the figure once, in its own place.
_FIGURE_IN_NAME = lazy_compile(r"\b\d[\d.,]*\s?(?:[a-zA-Zµ]+\b)?")


#: A first word that says when or where, not what, after "bought".
_WHEN_WORDS = frozenset("in on at from since by last this next yesterday today tomorrow january february march april may june july august september october november december".split())


#: "My phone is ...", "The car was ...": a short subject before its verb.
_SUBJECT = lazy_compile(r"((?:my|your|the)\s+[\w-]+(?:\s[\w-]+){0,2}?)\s+(?:is|are|was|were)\b", re.I)


def _note_name(view) -> str:  # noqa: ANN001
    """A note as a sum names it: its title, what it bought, or a short noun
    phrase for what it is about ("your note on the run"), never its whole
    line and never a figure the answer says beside it (composer-1031)."""
    if view.titled:
        return composer_lists._title(view)  # noqa: SLF001
    #: What it bought, unless that is a time or place ("bought in March") and no thing (R3-23).
    if (m := _BOUGHT.search(str(view.note.get("content") or ""))) and m.group("what").split()[0].lower() not in _WHEN_WORDS:
        return m.group("what").strip(" ,;:")
    #: "My phone is a Pixel 8" is the phone: the subject before its verb names the thing.
    if (subject := _SUBJECT.match(str(view.note.get("content") or "").strip())):
        return re.sub(r"^my\b", "your", subject.group(1), flags=re.I)
    #: Else the note's words (`composer_frame.clipped_words`, R3-15) up to the
    #: figure: "Order 4471 from Amazon arrives Tuesday" is the order.
    named = composer_frame.clipped_words(view.note)
    cut = named.endswith("…")
    named = named.rstrip("…")
    figure = re.search(r"\s\S*\d", named)
    if figure and figure.start() > 2:
        named, cut = named[: figure.start()], False
    bare = " ".join(_FIGURE_IN_NAME.sub("", named).split()).rstrip(" ,;:")
    #: Only the spending verb ("Spent") or a clause ("Prices: you spent", L-chat-478) names nothing.
    if not bare or not _VERB.sub("", bare) or re.search(r"\b(?:on|of|for|about|after|before)$|\byou\b", bare):
        return composer_frame.name_of(view.note)
    #: The note's clipped first words are its name (R3-15), quoted as `name_of`
    #: quotes them; a name cut at its figure ("Order") is a noun, said bare.
    return f"“{bare}…”" if cut else bare


def _payee(asked: str, item: Item) -> str:
    """"Sam " when the person asked about is named beside the amount, so the sum says who it went to: a small model given
    "You paid £85, going by Plumber" answered that no note mentions Sam."""
    for name in re.findall(r"\b[A-Z][\w-]+\b(?!')", asked):
        #: The one who charged, never one the charge was for: "Kennel for Rex charged £60", "Sam and I were charged".
        did = rf"(?:^|[.;,]|\band )\W*{re.escape(name)} (?:(?:charged|billed)\b|(?!and\b|or\b)\w+(?:ed|t)\b[^,;.]*\band (?:charged|billed)\b)"
        if re.search(rf"{did}|\b(?i:paid|gave) {re.escape(name)}\b(?!')", item.sentence.text):
            return f"{name} "
    return ""


def _spent_line(items: list, symbol: str, on: str, when: str) -> tuple[str, float]:
    """The total said once, by note or by label within one note, and the total."""
    by_note: dict[str, float] = {}
    for item in items:
        name = _note_name(item.view)
        by_note[name] = by_note.get(name, 0) + item.value
    total = sum(by_note.values())
    if len(items) == 1:
        name = next(iter(by_note))
        what = "" if items[0].label == name else on if re.search(r"\byou\b", items[0].label, re.I) else f" for {items[0].label}"  # a clause label: the asked thing
        return f"You paid {_payee(on, items[0])}{_money(symbol, total)}{what}, going by {name}.", total
    if len(by_note) == 1:
        by_label: dict[str, float] = {}
        for item in items:
            by_label[item.label] = by_label.get(item.label, 0) + item.value
        listed = realise.listed([f"{label.lower() if i else label} {_money(symbol, v)}" for i, (label, v) in enumerate(by_label.items())])
        return f"You spent {_money(symbol, total)}{on}{when}, going by {next(iter(by_note))}: {listed}.", total
    listed = composer_lists.listed_most(by_note, lambda name, v: f"{realise.opening(name)} {_money(symbol, v)}")
    return f"Your notes record {_money(symbol, total)} spent{on}{when}: {listed}.", total


_PAID = lazy_compile(r"\b(?:paid|spent|bought|booked|purchased|ordered|charged|got)\b", re.I)


#: An order with its number has been placed: the day it arrives is no plan to spend ("Order 4471 arrives Tuesday").
_PLACED = lazy_compile(r"\border\s+(?:(?:#|no\.?\s*|number\s+)[\w-]*\d|\d{4,}\b)", re.I)


def _planned(view, today: date) -> bool:  # noqa: ANN001
    """A note about something still ahead (a dated trip) that says nothing was
    paid: its amounts are prices, not spending (audit 1030 Z30)."""
    return not any(_PAID.search(s.text) or _PLACED.search(s.text) for s in view.sentences) and bool(composer_lists._dated(view, today, "future"))  # noqa: SLF001


def spent_only(items: list[Item], today: date) -> list[Item]:
    """`items` without the amounts of notes that are plans. A line of a day gone by is no plan, whatever is ahead in the
    rest of its note ("Boiler serviced on 3 November, cost £85. Next one due in a year")."""
    plans: dict[int, bool] = {}
    return [i for i in items if not plans.setdefault(id(i.view), _planned(i.view, today)) or _gone_by(i, today)]


def _gone_by(item: Item, today: date) -> bool:
    def holds(tense: str) -> bool:
        return any(composer_lists._sentence_at(item.view, at) is item.sentence for _, at in composer_lists._dated(item.view, today, tense))  # noqa: SLF001

    return holds("past") and not holds("future")


#: A price of something only looked at is nobody's spending: "Viewed the Mill Lane flat. £980 a month".
_LOOKED_AT = lazy_compile(r"\b(?:view(?:ed|ing)s?|look(?:ed|ing) at|went to see|(?:flat|house|job|car)[ -]?hunt(?:ing)?|consider(?:ed|ing)|shortlist(?:ed)?|for rent|to let)\b", re.I)


def _only_looked_at(view) -> bool:  # noqa: ANN001
    text = str(view.note.get("content") or "")
    return bool(_LOOKED_AT.search(text)) and not _PAID.search(text)


def _only_priced(out, items: list[Item]) -> bool:  # noqa: ANN001
    """Every amount found sits in a note about something ahead: said as a
    price, not as money spent."""
    parts = [f"{i.label.lower()} {_money(i.symbol, i.value)}" for i in items]
    line = f"Nothing says that was paid yet; your notes price it: {realise.listed(parts)}."
    out.lines.append(line)
    _cite_all(out, items, line)
    return True


#: "Rent is $1,200 a month", "groceries about $80 a week": a standing amount,
#: said as the rate it is, never as money paid (audit 1031 C30).
_PER = lazy_compile(r"\s*(?:/|(?:a|per|each|every)\s+)(?P<per>day|week|fortnight|month|quarter|year|time|session|visit|lesson|class)\b", re.I)
#: "Netflix is 10.99 a month, Spotify 11.99, gym 32": the rest of a list is by the same period as its first.
_NEXT_RATE = lazy_compile(r"\s*(?:,|\band\b)\s*(?:and\s+)?(?P<name>[a-z][a-z'+ -]{1,30}?)\s+(?P<sign>[$£€¥]?)(?P<n>\d{1,6}(?:\.\d{2})?)(?P<own>\s*(?:/|(?:a|per)\s+)(?:day|week|month|year)\b)?(?=\s*(?:[,;.)\n]|\band\b|$))(?!\.\d)", re.I)
#: What makes a thing with a figure after it no priced name: "paid since 2019", "I am 34", "renews on 14", "walked 12".
_NO_NAME = lazy_compile(r"\b(?:i|i'm|we|he|she|it|am|is|are|was|were|be|since|on|in|at|by|until|till|for|of|from|to|about|over|under|age|aged|room|page|week|day|chapter|no|number|\w{3,}ed|read|ran|did|got)\b", re.I)
_CANCELLED = lazy_compile(r"\b(?:cancel\w*|stopped|ended|quit|dropped|no longer|used to)\b", re.I)
_APPROX = lazy_compile(r"\b(?:about|around|roughly|approximately|approx|~)\b", re.I)
_RATE_FILLER = lazy_compile(r"\b(?:is|are|was|were|cost|costs|runs|about|around|roughly|approximately|approx|at|of|comes to|come to)\b|~", re.I)
#: A period typed with the ask ("what do I spend on rent a month") is no part of the subject.
_PERIOD_ASKED = lazy_compile(r"\b(?:(?:a|per|each|every) (?:day|week|fortnight|month|quarter|year)|daily|weekly|monthly|yearly|annually)\b", re.I)


class _Rate(NamedTuple):
    said: str
    sign: str
    value: float
    per: str
    start: int


def _rates_in(text: str) -> list[_Rate]:
    """The standing amounts of a sentence, "$300 a week", "1,150 pounds a month" and "10.99 a month" alike, and the rest of
    a list that gives its period once."""
    sums = [(m.at, m.end, m[1], m[2]) for m in recognise.measures(text) if m[0] == "money"]
    bare = [(at, end, value, "") for value, at, end in recognise.bare_prices(text) if not any(a <= at < e or a <= end <= e for a, e, *_ in sums)]
    found: list[_Rate] = []
    for at, end, value, sign in sorted(sums + bare):
        if per := _PER.match(text, end):
            found.append(_Rate(text[at:per.end()], sign, value, per["per"].lower(), at))
            found += _listed_after(text, per.end(), found[-1])
    return found


def _listed_after(text: str, at: int, first: _Rate) -> list[_Rate]:
    """What a list goes on to price by `first`'s period: each named, with `first`'s sign or, after a figure with none, none."""
    more: list[_Rate] = []
    while (m := _NEXT_RATE.match(text, at)) and (m["sign"] or not first.sign) and not _PERIOD_ASKED.search(m["name"]):
        gone = _CANCELLED.search(m["name"])
        #: A whole figure is a price once the list has gone on to another: "walked 12" after the first is none.
        if not gone and (_NO_NAME.search(m["name"]) or not (m["sign"] or m["own"] or "." in m["n"] or more)):
            break
        if not gone:
            per = _PER.match(m["own"])["per"].lower() if m["own"] else first.per
            more.append(_Rate(m[0].strip(" ,"), m["sign"] or first.sign, float(m["n"]), per, m.start("sign")))
        at = m.end()
    return more


#: What stands right after an amount and ends it. "Cancelled the gym" after a comma names something else.
_GIVEN_UP_AFTER = lazy_compile(r"[\s,;:(–-]*(?:but |now |and |since |which i |i )*(?:cancell?ed|stopped|ended|given up|gave (?:it )?up)(?: (?:it|this|that|in|on|last|from|since|this)\b|\W*$|[).;,])", re.I)


def _is_over(text: str, rate: _Rate) -> bool:
    """Whether the amount is of something given up: "cancelled Netflix, it was 10.99 a month", "The Economist £240 a year,
    cancelled in March"."""
    own = _clause_at(text, rate)
    said_after = _GIVEN_UP_AFTER.match(text, text.find(rate.said, rate.start) + len(rate.said)) if rate.said in text[rate.start:] else None
    if said_after:
        return True
    return bool(_CANCELLED.search(own) or (re.match(r"\s*(?:it|that|which|was)\b", own, re.I) and _CANCELLED.search(text[: rate.start])))


def _a_rate(item: Item) -> bool:
    """"Rent is $300 a week": a standing amount, never added to what was paid (L-chat-320)."""
    return any(rate.value == item.value for rate in _rates_in(item.sentence.text))


def _clause_at(text: str, rate: _Rate) -> str:
    """The clause before a standing amount: "Rent is $300 a week and I earn $420 a week" is two (L-chat-320)."""
    return re.split(r"[;,]|\band\b", text[: rate.start])[-1]


def _rates_paid(text: str) -> list[_Rate]:
    """The standing amounts still paid: none earned, owed, aimed at or given up."""
    return [r for r in _rates_in(text) if not _NOT_SPENT.search(_clause_at(text, r) + r.said) and not _is_over(text, r)]


def _rates(views: list, subject: list[str]) -> list[tuple[str, Item]]:
    """The standing amounts the notes give about the subject, each as the
    words to say it and its Item (for the citation)."""
    found: list[tuple[str, Item]] = []
    for view in views:
        if _only_looked_at(view):
            continue
        for sentence in view.sentences:
            hits = _rates_paid(sentence.text)
            if not hits or not _about(view, sentence, subject):
                continue
            #: A list with a capital past its first word is of names: "Netflix 10.99 a month, Spotify 11.99".
            named = any(_clause_at(sentence.text, r).strip()[:1].isupper() for r in hits[1:])
            #: "What do I pay for the gym" is the gym's figure, not the first of the list it stands in.
            for hit in [r for r in hits if set(subject) & set(composer._words(_clause_at(sentence.text, r)))] or hits:
                before = _clause_at(sentence.text, hit)
                label = " ".join(_RATE_FILLER.sub(" ", before).split()).strip(" :-,") or _note_name(view).partition(":")[0]  # noqa: SLF001
                said = f"{label if named else label.lower()} {'about ' if _APPROX.search(before) else ''}{_money(hit.sign, hit.value)} a {hit.per}"
                found.append((said, Item(label, hit.sign, hit.value, view, sentence)))
    return found


#: Paid or got by the month, and nothing anybody subscribes to.
_NO_SUBSCRIPTION = lazy_compile(
    r"\b(?:rent|mortgage|loan|council|tax|taxes|gas|electric\w*|energy|water|petrol|fuel|food|grocer\w*|child ?care|nursery|wages?|pay|paid me|gives?|gave|gets?|pocket money|allowance"
    r"|saving|sav\w*|put(?:ting)? (?:away|aside|by)|pension|interest|donat\w+|spend\w*|bus|train|parking|repayments?)\b", re.I)


def _subscribed(views: list, subject: list[str]) -> list[tuple[str, Item]]:
    """What is paid by the month or the year, for "subscriptions" no note calls by that word."""
    if [w for w in subject if not w.startswith("subscri")] or not subject:
        return []
    return [r for r in _rates(views, []) if re.search(r" a (?:week|month|quarter|year)$", r[0]) and not _NO_SUBSCRIPTION.search(r[0])]


def _rates_total(rates: list[tuple[str, Item]]) -> str:
    """" That is £592 a year in all.", when the standing amounts share a currency and a period (R9-10)."""
    pers = {re.search(r"\ba (\w+)$", said).group(1) for said, _ in rates if re.search(r"\ba (\w+)$", said)}
    signs = {item.symbol for _, item in rates}
    if len(rates) < 2 or len(pers) != 1 or len(signs) != 1 or any(_APPROX.search(said) for said, _ in rates):
        return ""
    return f" That is {_money(signs.pop(), sum(item.value for _, item in rates))} a {pers.pop()} in all."


def _standing(rates: list[tuple[str, Item]]) -> tuple[list[tuple[str, Item]], list[str]]:
    """One amount for one thing: a later note's figure takes the earlier one's place from the day it starts; one still
    to come is told apart, with when (L-chat-11701: "£64 a month in all" for one gym)."""
    views = {r[1].view.note["id"]: r[1].view for r in rates}
    notes = [moved_on.Note(i, v.note["content"], datetime.combine(v.written, time(9))) for i, v in views.items() if v.written]
    gone, later, today = set(), [], user_today()
    for change in moved_on.changes(notes):
        if change.kind != moved_on.AMOUNT:
            continue
        starts = moved_on.coming(change.now, today)
        old = change.now if starts else change.was
        gone.add((old.note.id, old.value[1]))
        if starts:
            when = "Later" if starts == moved_on.SOMEDAY else f"From {day_said(starts, today)}"
            later.append(f" {when} it is {change.now.phrase}.")
    return [r for r in rates if (r[1].view.note["id"], r[1].value) not in gone], later


def _say_rates(out, rates: list[tuple[str, Item]], lead: str) -> bool:  # noqa: ANN001
    every, (rates, later) = rates, _standing(rates)
    lead = lead.replace("a regular amount", "regular amounts") if len(rates) > 1 else lead
    line = f"{lead} {realise.listed([said for said, _ in rates])}.{_rates_total(rates)}{''.join(later)}"
    out.lines.append(line)
    _cite_all(out, [item for _, item in (every if later else rates)], line)
    return True


def _spent_nothing(out, every: list, rates: list, on: str, when: str, others: bool = False) -> bool:  # noqa: ANN001
    """No amount spent: only prices (nothing paid yet), a regular amount, or nothing."""
    if every:
        return _only_priced(out, every) and (not rates or _say_rates(out, rates, "Your notes also give a regular amount:"))
    if rates:
        lead = "No note is called a subscription, but your notes give a regular amount:" if "subscription" in on and not any("subscri" in f"{r[1].view.title} {r[1].sentence.text}".lower() for r in rates) else "Your notes give a regular amount:"
        return _say_rates(out, rates, lead)
    out.lines.append(f"I found no amounts spent{on}{when} in your notes." if not others else f"Your notes hold amounts, but I could not tell which were spent{on}{when}.")
    return True


def _spent_by_sign(out, items: list, views: list, ask: tuple, on: str, when: str) -> None:  # noqa: ANN001
    """Each currency said on its own, never dropped or added to another."""
    win, subject = ask
    for sign in dict.fromkeys(i.symbol for i in items):
        mine = [i for i in items if i.symbol == sign]
        line, total = _spent_line(mine, sign, on, when)
        out.lines.append(line)
        _cite_all(out, mine, line)
        _refunds_and_due(out, views, win, subject, "money", sign, total)


def _holds_other_amounts(views: list, win, named: tuple) -> bool:  # noqa: ANN001
    """Whether the notebook records amounts a named subject did not match."""
    return bool(all(named) and _items(views, win, []))


def _regular(views: list, subject) -> list:  # noqa: ANN001
    return _rates(views, subject) or _subscribed(views, subject)


def _say_unsummed(out, rates: list, items: list) -> None:  # noqa: ANN001
    """The regular amounts a sum left out: a budget note's "rent $1,200 a month" is spending too (audit 1031 C30)."""
    if left := [r for r in rates if all(r[1].sentence is not i.sentence for i in items)]:
        _say_rates(out, left, "Your notes also give a regular amount:")


def _spent(out, rest: str, views: list, today: date) -> bool:  # noqa: ANN001
    win = _window_asked(rest, today, views)
    subject, said = _subject(_PERIOD_ASKED.sub(" ", rest))
    every = _items(views, win, subject)
    items = [i for i in spent_only(every, today) if not _a_rate(i)]
    on = f" on {said}" if said else ""
    when = f" {win.said}" if win else ""
    if not items:
        rates = [] if win else _regular(views, subject)
        if rates:
            every = [i for i in every if not _a_rate(i)]  # "Netflix £10.99 a month" is no price of something not yet paid
        #: Amounts the subject did not match say so plainly, rather than "no amounts" (L-chat-1103, the last argument).
        return _spent_nothing(out, every, rates, on, when, _holds_other_amounts(views, win, (subject, said)))
    if len({i.symbol for i in items}) == 1 and _one_of_several(items, views, win, subject):
        return False
    _spent_by_sign(out, items, views, (win, subject), on, when)
    if not win:
        _say_unsummed(out, _rates(views, subject), items)
    return True


def _say(unit: str, value: float) -> str:
    """A figure said in its unit: "$1,200", "13.5 km"."""
    return _money(unit, value) if unit in _SIGNS else _figure(value, unit)


_SIGNS = frozenset("$£€¥")


def _refunds_and_due(out, views: list, win: _Win | None, subject: list[str], dimension: str, unit: str, total: float) -> None:  # noqa: ANN001
    """A refund taken off, with the net; a balance still due, named and not
    counted. Said of any quantity (a refund of hours, a stretch still to go)."""
    def mine(items: list[Item]) -> list[Item]:
        return [i for i in items if dimension != "money" or i.symbol == unit]

    back = mine(_items(views, win, subject, refunds=True, dimension=dimension))
    if back:
        off = sum(i.value for i in back)
        line = f"Less {_say(unit, off)} refunded ({realise.listed(sorted({_note_name(i.view) for i in back}))}), that is {_say(unit, total - off)} net."  # noqa: SLF001
        out.lines.append(line)
        _cite_all(out, back, line)
    if due := mine(_still_due(views, win, subject, dimension)):
        line = _due_line(due, bool(subject), dimension, unit, total)
        out.lines.append(line)
        _cite_all(out, due, line)


def _due_line(due: list[Item], named: bool, dimension: str, unit: str, total: float) -> str:
    """A balance still due, added to the total when the ask named a subject."""
    if not named:
        return f"Not counted: {realise.listed([f'{_say(unit, i.value)} still due ({i.label})' for i in due])}."
    owed = sum(i.value for i in due)
    paid = " once that is paid" if dimension == "money" else ""
    return f"Another {_say(unit, owed)} is still {'due' if dimension == 'money' else 'to go'} ({realise.listed(sorted({i.label for i in due}))}), so {_say(unit, total + owed)} all up{paid}."


def _most(out, size: str, noun: str, views: list) -> bool:  # noqa: ANN001
    if not set(noun.lower().rstrip("?. ").split()) & _MONEY_NOUNS:
        return False
    items = _items(views)
    if not items:
        out.lines.append("I found no amounts spent in your notes.")
        return True
    for sign in dict.fromkeys(i.symbol for i in items):
        #: The most of each currency: a dollar is not weighed against a pound.
        pick = (min if size.lower() in _SMALL else max)((i for i in items if i.symbol == sign), key=lambda i: i.value)
        line = f"{pick.label}, at {_money(pick.symbol, pick.value)}, is the {size.lower()} amount in {_note_name(pick.view)}."  # noqa: SLF001
        out.lines.append(line)
        _cite_all(out, [pick], line)
    return True


#: "What subscriptions do I pay for": the regular amounts, whatever the note calls them.
_SUBSCRIBED_TO = lazy_compile(r"^(?:what|which)(?: are)?(?: all)?(?: my| the)? (?:monthly |yearly |regular )?subscriptions?(?: (?:do|have|am|are) (?:i|we)\b.*)?$|^(?:list|show)(?: me)?(?: all)? my (?:monthly |yearly |regular )?subscriptions$|^what (?:am|are) (?:i|we) subscribed to$", re.I)


def _total_asked(q: str):  # noqa: ANN202
    if _ABOUT_WORDS.search(q) or _MOST.match(q):
        return None
    return _total_rest(q)


def _total_rest(q: str):  # noqa: ANN202
    """The rest of a money question (its subject and window), or None. "How
    much did I spend on groceries" is asked here too: the subject scopes the
    sum (stress run 2026-10-30: "how much did I pay the plumber" summed every
    expense)."""
    if m := _SPENT.match(q) or _TOTAL.match(q):
        return m.group(1)
    if _SUBSCRIBED_TO.match(q):
        return "subscriptions"
    if (m := _ADD_UP.match(q)):
        #: Two named things ("the dentist and the car service") are summed by composer_sum, not scoped here.
        if " and " in (m.group("thing") or ""):
            return None
        return " ".join(x for x in (m.group("subject"), m.group("rest"), m.group("thing"), m.group("all")) if x)
    if (kind := _kind_spent(q)) and not re.search(r"\b(?:did|do|does|i|we|will|would|could|can|should|might)\b", kind[0], re.I):
        return f"{kind[0]} {kind[1]}"
    if m := _LISTING.match(q):
        return " ".join(x.strip() for x in m.groups() if x and x.strip())
    return _bare_total(q)


#: "What expenses have I recorded", "list my purchases", "what have I bought"
#: (INBOX 1456): a list of what was spent is the sum with its items named.
_LISTING = lazy_compile(
    r"^(?:what|which) ([\w'-]+ )?(?:expenses|purchases|payments|costs|bills|spending) (?:have|did|do) (?:i|we) "
    r"(?:recorded|logged|noted|tracked|made|had|written down|got)\b(.*)$"
    r"|^(?:list|show)(?: me)? (?:all )?(?:my|our|the) (?:recorded )?([\w'-]+ )?(?:expenses|purchases|payments|spending)\b(.*)$"
    r"|^what (?:have|did) (?:i|we) (?:bought|buy|purchased|purchase|paid for|pay for)\b(.*)$",
    re.I,
)

_ALL_UP = ("all up", "altogether", "in total", "overall")
_NOT_A_THING = frozenset({"is", "are", "was", "were", "did", "do", "does", "have", "has", "had", "i", "we", "money", "time", "can", "should", "will", "would"})


def _bare_total(q: str) -> str | None:
    """"How much desk all up after that money back thing": a thing and a
    total word with no verb, read word by word (CodeQL); "money back" is a
    refund (stress run 2026-10-30)."""
    low = q.lower()
    at = min((i for i in (low.find(f" {w}") for w in _ALL_UP) if i > 0), default=-1)
    if not low.startswith("how much ") or at < 0:
        return None
    thing = low[len("how much "):at].split()
    if not thing or set(thing) & _NOT_A_THING or not all(re.fullmatch(r"[\w'-]+", w) for w in thing):
        return None
    rest = re.sub(r"\b(?:(?:that|the) )?money back(?: thing)?\b", "refunds", q[at:], flags=re.I)
    return f"{' '.join(thing)} {rest}"


def _unit_of(items: list[Item], dimension: str, asked: str = "") -> str:
    """The unit a total is said in: the one asked by name, else the largest
    written ("km" over "m"); money's is its sign."""
    if dimension == "money":
        return items[0].symbol
    return asked if len(asked) > 1 else max(items, key=lambda i: i.value).symbol


def _due(out, rest: str, views: list, today: date, dimension: str = "money", asked: str = "") -> bool:  # noqa: ANN001
    subject, said = _subject(rest)
    due = _still_due(views, None, subject, dimension)
    if not due:
        out.lines.append(f"I found nothing still {'to pay' if dimension == 'money' else 'to go'}{' for ' + said if said else ''} in your notes.")
        return True
    unit = _unit_of(due, dimension, asked)
    due = [i for i in due if dimension != "money" or i.symbol == unit]
    owed = "to pay" if dimension == "money" else "to go"
    if len(due) == 1:
        line = f"{_say(unit, due[0].value)} is still {owed}, going by {due[0].label}."
    else:
        line = f"{_say(unit, sum(i.value for i in due))} is still {owed}: {realise.listed([f'{_say(unit, i.value)} ({i.label})' for i in due])}."
    out.lines.append(line)
    _cite_all(out, due, line)
    return True


#: A measure asked by its dimension's word or by a unit: "how far did I run",
#: "how many km have I walked", "what's my total distance".
_MEASURE = lazy_compile(
    r"^(?:how (?P<far>far)|how (?:many|much) (?P<unit>[a-zµ]+)|how (?P<long>long)(?= (?:have|did) (?:i|we) (?:spen[dt]|practi[sc]ed|worked|studied)\b)"
    r"|what(?:'s|s| is| was)? (?:my |our |the )?total (?P<noun>distance|weight|time))(?P<rest>(?: .*)?)$",
    re.I,
)
_CALENDAR = frozenset({"day", "days", "week", "weeks", "fortnight", "fortnights", "month", "months", "year", "years"})
_DIMENSION_WORDS = {"far": "length", "distance": "length", "weight": "mass", "time": "time", "long": "time"}
_DOER = lazy_compile(r"^\s*(?:(?:did|have|had|do) (?:i|we)|i've|i have|we've|i|we) (?P<verb>[a-z]+)\b(?P<after>.*)$", re.I)
#: Verbs that say a measure was recorded, not what was done: no filter.
_ANY_VERB = frozenset({"spend", "spent", "been", "got", "get", "done", "do", "logged", "recorded", "noted", "tracked", "put", "had", "have", "go", "went", "gone"})
#: "how far in total", "how many km altogether": the sum asked with no doing
#: word; what follows ("for running") names the subject.
_TOTAL_TAIL = lazy_compile(r"(?:in total|altogether|overall|all up|in all|in sum)\b(?P<after>[^?!.]*)", re.I)
_PAST = {"run": ("ran", "run"), "swim": ("swam", "swum"), "ride": ("rode", "ridden"), "drive": ("drove", "driven"), "lose": ("lost", "lost"), "gain": ("gained", "gained")}
_BASE = {forms[0]: verb for verb, forms in _PAST.items()} | {forms[1]: verb for verb, forms in _PAST.items()}


class _Measure(NamedTuple):
    dimension: str
    unit: str
    verb: str
    after: str


def _one_day(rest: str) -> bool:
    """"How many km did I run on Sunday" is one day's value, the slots' to
    read. The anchor only places the day; whether it is one does not move."""
    return any((got := recognise.span(phrase, date(2026, 1, 5), "past")) and got[0] == got[1] for _s, _e, phrase in recognise.find(rest.lower()))


def _dimension_of(word: str) -> tuple[str | None, bool]:
    """"far" is a length and "km" one by the unit table; "pounds" is money's."""
    named = recognise.UNITS.get(word) if word not in recognise.CURRENCY_NAMES and len(word) > 1 else None
    return _DIMENSION_WORDS.get(word) or (named[0] if named and named[0] != "temperature" else None), bool(named)


#: "Total time", "how much time in total", "how long altogether": the same
#: bare total as "what is my total time".
_BARE_TOTAL = lazy_compile(r"^(?:(?:my|our|the) )?total (?P<noun>distance|weight|time)(?P<rest>(?: [^?!.]*)?)$|^how (?:much time|long) (?:in total|altogether|overall|all up)$", re.I)


def _without_trailing_punctuation(text: str) -> str:
    """`text` less the run of non-word characters at its end. A loop, not
    `\\W*$` after an open-ended group (CodeQL 1889: that backtracked
    polynomially on a long run of spaces)."""
    end = len(text)
    while end and not (text[end - 1].isalnum() or text[end - 1] == "_"):
        end -= 1
    return text[:end]


def _totalled(q: str) -> str:
    found = _BARE_TOTAL.match(_without_trailing_punctuation(q.strip()))
    return f"what is my total {found.group('noun') or 'time'}{found.group('rest') or ''}" if found else q


def _asks_a_sum(m: re.Match, word: str, doer: re.Match | None, total: re.Match | None) -> bool:
    """"How many days until..." and "how far is the station" are a day and a
    fact, not a sum: a sum is asked of something done, or asked as a total."""
    return bool(doer or m.group("noun") or total) and word not in _CALENDAR and not _one_day(m.group("rest"))


def _measure_asked(q: str) -> _Measure | None:
    """The dimension, the unit asked, the doing verb and the rest, or None."""
    m = _MEASURE.match(_totalled(q))
    if not m:
        return None
    word = (m.group("far") or m.group("long") or m.group("noun") or m.group("unit")).lower()
    dimension, named = _dimension_of(word)
    if not dimension:
        return None
    doer = _DOER.match(m.group("rest"))
    total = None if doer or m.group("noun") else _TOTAL_TAIL.fullmatch(m.group("rest").lstrip())
    if not _asks_a_sum(m, word, doer, total):
        return None
    if total:
        return _Measure(dimension, word if named else "", "", total.group("after"))
    verb = doer.group("verb").lower() if doer and doer.group("verb").lower() not in _ANY_VERB else ""
    #: "total time spent on sourdough": "spent" is the sum's own word, not a doing to match.
    rest = re.sub(r"^\s*(?:spent|taken|logged|recorded)\b", "", m.group("rest"))
    return _Measure(dimension, word if named else "", _BASE.get(verb, verb), doer.group("after") if doer else rest)


def _one_short_vowel(verb: str) -> bool:
    """One vowel, second from last, then a consonant ("run", "stop"): the
    last letter doubles before -ing. Said without a regex (CodeQL 1872)."""
    vowels = [i for i, c in enumerate(verb) if c in "aeiou"]
    return len(verb) >= 2 and vowels == [len(verb) - 2] and verb[-1] not in "aeiouwy"


def _forms(verb: str) -> set[str]:
    """"run": ran, runs, running, run; "cycle": cycled, cycling."""
    stem = verb[:-1] if verb.endswith("e") else verb
    double = verb + verb[-1] if _one_short_vowel(verb) else verb
    return {verb, verb + "s", stem + "ed", stem + "ing", double + "ing", double + "ed", *_PAST.get(verb, ())}


def _done(verb: str) -> str:
    if verb in _PAST:
        return _PAST[verb][1]
    return verb + ("d" if verb.endswith("e") else "ed")


def _figure(value: float, unit: str) -> str:
    size = recognise.UNITS[unit][1]
    shown = f"{value / size:,.2f}".rstrip("0").rstrip(".")
    #: "10k" is said "10 km"; another glued letter by its name ("800m", 800 metres).
    name = unit if len(unit) > 1 else "km" if unit == "k" else recognise.UNITS[unit][2]
    #: "40 hour goal" is said "40 hours".
    name = recognise.UNITS[unit][2] if len(unit) > 1 and recognise.UNITS[unit][2] == unit + "s" else name
    return f"{shown} {name[:-1] if shown == '1' and name.endswith('s') and len(name) > 3 else name}"


def _measures_line(items: list[Item], unit: str, tail: str) -> str:
    by_note: dict[str, float] = {}
    for item in items:
        name = _note_name(item.view)
        by_note[name] = by_note.get(name, 0) + item.value
    total = _figure(sum(by_note.values()), unit)
    if len(by_note) == 1:
        #: One figure is said once ("14 km cycled, going by Bike commute"), several are listed after it.
        listed = f": {realise.listed([_figure(i.value, i.symbol) for i in items])}" if len(items) > 1 else ""
        return f"Your notes record {total}{tail}, going by {next(iter(by_note))}{listed}."
    ranked = dict(sorted(by_note.items(), key=lambda kv: -kv[1]))
    return f"Your notes record {total}{tail}: {composer_lists.listed_most(ranked, lambda name, v: f'{name} {_figure(v, unit)}')}."


def _which_measure(items: list[Item], noun: str) -> str:
    """A total of every duration in the notebook adds unlike things together
    ("85 days: Spanish, Passport, Sourdough"): the subject is asked for. Only
    time is asked about: a distance or weight with no verb still totals every
    note (tests/test_composer_measures_1030.py)."""
    names = list(dict.fromkeys(_note_name(i.view) for i in items))
    shown = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
    return f"Total {noun} of what? Your notes give {noun}s for {shown}. Say which, for example “my total {noun} on {names[0]}”."


def _measure(out, asked: _Measure, views: list, today: date) -> bool:  # noqa: ANN001
    win = _window_asked(asked.after, today, views)
    subject, said = _subject(asked.after)
    prep = re.match(r"\s*(on|for|with|to|at|in)\s", asked.after)
    tail = (f" {_done(asked.verb)}" if asked.verb else "") + (f" {prep.group(1) if prep else 'on'} {said}" if said else "") + (f" {win.said}" if win else "")
    items = _items(views, win, subject, dimension=asked.dimension, forms=frozenset(_forms(asked.verb) if asked.verb else ()))
    if not items:
        out.lines.append(f"I found no {asked.unit or _DIMENSION_NOUN[asked.dimension]}{tail} in your notes.")
        return True
    if asked.dimension == "time" and not (asked.verb or asked.unit or subject or win):
        said = _which_measure(items, _DIMENSION_NOUN[asked.dimension])
        out.lines.append(said)
        _cite_all(out, items[:3], said)
        return True
    unit = _unit_of(items, asked.dimension, asked.unit)
    line = _measures_line(items, unit, tail)
    out.lines.append(line)
    _cite_all(out, items, line)
    _refunds_and_due(out, views, win, subject, asked.dimension, unit, sum(i.value for i in items))
    return True


_DIMENSION_NOUN = {"length": "distance", "mass": "weight", "time": "time", "volume": "volume", "area": "area", "speed": "speed"}


#: A stretch or a balance asked as what is left: "how many hours are left on
#: the deck", "how many hours do I have left", "how much time is still to go".
#: Money's own wording is `_DUE_ASK`.
_LEFT_ASK = lazy_compile(
    r"^how (?:(?P<far>far)|(?:many|much) (?P<unit>[a-zµ]+))\b(?P<subject>(?: (?!(?:is|are|do|does|have|has|will|would|can|did|left|remain|remains)\b)[\w'-]+)*?)"
    r"(?: (?:is|are|do i have|do we have|have i got|remain|remains))? (?:still )?(?:left|remaining|remain|to go|outstanding|owing|due)\b(?P<rest>.*)$",
    re.I,
)
#: "How many days are left until Christmas" is a day, not a stretch to go.
_UNTIL = lazy_compile(r"\b(?:until|till|before|by)\b", re.I)


def _left_asked(q: str) -> tuple[str, str, str] | None:
    """(dimension, the unit asked, the rest) of "how many hours are left on
    the deck", or None; money's "how much is left on the bill" is not one."""
    m = _LEFT_ASK.match(q)
    if not m or _UNTIL.search(m.group("rest")):
        return None
    word = (m.group("far") or m.group("unit")).lower()
    dimension, named = _dimension_of(word)
    if not dimension or word in _CALENDAR:
        return None
    return dimension, word if named else "", f"{m.group('subject')} {m.group('rest')}"


_DEFAULT_UNIT = {"length": "km", "mass": "kg", "time": "hours", "volume": "litres", "money": "$"}
_CEILING = frozenset({"budget", "limit", "cap"})
_TARGET_WORD = lazy_compile(r"\b(goal|target|budget|limit|cap|aim)s?\b", re.I)
_TARGET_ASK = lazy_compile(r"^(?:and )?how (?P<head>far|many|much|long|close|near)\b(?P<rest>.*)$", re.I)
#: What makes "how much is my budget" a question about a figure, and "how far
#: am I from my goal" one about the distance left to it.
_TARGET_CUE = lazy_compile(
    r"\b(?:short|left|remain\w*|to go|further|farther|more|away|off|until|before|toward\w*|from|reach\w*|hit|get(?:ting)? to|need|close|near|under|over|within|behind|ahead|past|beyond|exceed\w*|used|used up|against|spent|spend)\b",
    re.I,
)


class _Target(NamedTuple):
    dimension: str
    value: float | None
    unit: str
    noun: str
    forms: frozenset
    after: str


def _ing_forms(word: str) -> frozenset:
    """"walking": walk, walked, walks; "running": run, ran, runs."""
    stem = word[:-3]
    bases = {stem, stem + "e"} | ({stem[:-1]} if len(stem) > 2 and stem[-1] == stem[-2] else set())
    return frozenset(f for b in bases for f in _forms(b))


_NOT_A_DOING = frozenset({"still", "also", "really", "actually", "just", "now", "need", "want", "get", "ever", "even", "already", "managed", "got"})


def _target_verb(rest: str) -> frozenset:
    """The doing a goal is for, from "have I run" or "my walking target"."""
    if doer := re.search(r"\b(?:did|have|had|do) (?:i|we) ([a-z]+)\b", rest, re.I):
        verb = doer.group(1).lower()
        return frozenset(_forms(_BASE.get(verb, verb))) if verb not in _ANY_VERB | _NOT_A_DOING else frozenset()
    if ing := re.search(r"\b([a-z]{4,}ing) (?:goal|target|budget|limit|aim)", rest, re.I):
        return _ing_forms(ing.group(1).lower())
    return frozenset()


def _target_dimension(head: str, rest: str, figure: list, word: str) -> str | None:
    """What a goal is of: the figure's own dimension, else the head word
    ("far", "long"), the unit after it ("how many km"), else money for a budget."""
    first = rest.split()[0].lower() if rest.split() else ""
    if figure:
        return figure[0][0]
    return _DIMENSION_WORDS.get(head) or _dimension_of(first)[0] or ("money" if word in _CEILING else None)


def _target_asked(q: str) -> _Target | None:
    """"How far short of my 10k goal am I", "how many km left to my 50 km
    target", "how much of my $400 budget is left": the figure aimed at, the
    quantity it is of and the doing, or None. A money goal that is not a
    ceiling (a savings goal) is not spending's to answer."""
    m = _TARGET_ASK.match(q)
    if not m or _ABOUT_WORDS.search(q):
        return None
    rest = m.group("rest")
    noun = _TARGET_WORD.search(rest)
    if not noun or not _TARGET_CUE.search(q):
        return None
    word, figure = noun.group(1).lower(), recognise.measures(rest)
    dimension = _target_dimension(m.group("head").lower(), rest, figure, word)
    if not dimension or (dimension == "money" and word not in _CEILING):
        return None
    first = rest.split()[0].lower() if rest.split() else ""
    unit = figure[0][2] if figure else first if _dimension_of(first)[1] else ""
    return _Target(dimension, figure[0][1] if figure else None, unit, word, _target_verb(q), rest)


#: Words that name the same kind of figure: a limit is not a budget, a target is a goal.
_KIND = {"goal": "goal", "target": "goal", "aim": "goal", "budget": "budget", "limit": "limit", "cap": "limit"}


def _says_kind(text: str, noun: str) -> bool:
    return any(_KIND.get(w.lower().rstrip("s")) == _KIND.get(noun) for w in _TARGET_WORD.findall(text))


def _goal_in(views: list, dimension: str, noun: str = "", aim: float | None = None) -> Item | None:
    """The newest figure a note sets as the goal, target or budget asked for.
    A sentence of another kind ("Overdraft limit £500" is not a budget) does
    not count, and a note titled for it counts only when it holds one figure
    (a Budget note listing rent, groceries and phone sets no limit)."""
    goals = []
    for view in views:
        figures = [s for s in view.sentences if _read(s.text, dimension)]
        for sentence in view.sentences:
            named = _says_kind(sentence.text, noun) if noun else bool(_TARGET_WORD.search(sentence.text))
            titled = _says_kind(str(view.title), noun) if noun else bool(_TARGET_WORD.search(str(view.title)))
            if named or (titled and len(figures) == 1):
                goals += [(named, view.written or date.min, Item(_note_name(view), m[2], m[1], view, sentence)) for m in _read(sentence.text, dimension)]  # noqa: SLF001
    return _newest_goal(goals, aim)


def _newest_goal(goals: list, aim: float | None) -> Item | None:
    """The newest goal; a question that names the figure ("my 10k goal") means the goal that sets it."""
    goals = [g for g in goals if aim is None or g[2].value == aim] or goals
    return max(goals, key=lambda g: g[:2])[2] if goals else None


def _adjective(unit: str, value: float) -> str:
    """A figure before a noun: "50 km", "40-hour", "$400"."""
    said = _say(unit, value)
    figure, _, name = said.partition(" ")
    return f"{figure}-{name[:-1]}" if name.endswith("s") and len(name) > 3 and unit not in _SIGNS else said


def _verdict(noun: str, aim: str, left: float, unit: str) -> str:
    if noun in _CEILING:
        return f"You have {_say(unit, left)} left of your {aim} {noun}." if left > 0 else f"You are {_say(unit, -left)} over your {aim} {noun}." if left < 0 else f"You have used all of your {aim} {noun}."
    return f"You are {_say(unit, left)} short of your {aim} {noun}." if left > 0 else f"You are {_say(unit, -left)} past your {aim} {noun}." if left < 0 else f"You have just reached your {aim} {noun}."


def _goal_forms(goal: Item | None, dimension: str) -> frozenset:
    """The doing a goal's own sentence names ("Run a 10k", "50 km walked a month"), for a question that names
    none: "how close am I to my 10k goal" counts the runs, not every distance written."""
    for word in re.findall(r"[a-z]+", str(getattr(goal and goal.sentence, "text", "")).lower()):
        for verb, kind in _VERB_DIMENSION.items():
            if kind == dimension and dimension != "money" and word in _forms(verb):
                return frozenset(_forms(verb))
    return frozenset()


def _budget_of(ask: _Target, views: list) -> tuple[list[str], list]:
    """The thing a money figure is for ("the Harbor budget") and the notes about it, when one of them sets that figure:
    another thing's spending is not taken off it (audit 1222: the electricity bill came off Harbor's)."""
    if ask.dimension != "money" or ask.value is not None:
        return [], views
    subject = [w for w in composer._words(_TARGET_WORD.sub(" ", ask.after)) if w not in ("left", "remain", "spend", "spent")]  # noqa: SLF001
    own = [v for v in views if subject and all(st in v.words or st in v.title_words or st in v.filed_words for st in subject)]
    return (subject, own) if own and _goal_in(own, ask.dimension, ask.noun) else ([], views)


def _toward(out, ask: _Target, views: list, today: date) -> bool:  # noqa: ANN001
    """What is left of a goal, target or budget: the figure aimed at less the
    quantity the notes record, both cited."""
    win = _window_asked(ask.after, today, views)
    aim, goal = ask.value, None
    subject, views = _budget_of(ask, views)
    if aim is None:
        goal = _goal_in(views, ask.dimension, ask.noun)
        if goal is None:
            out.lines.append(f"I found no {ask.noun} figure in your notes.")
            return True
        aim = goal.value
    items = _items(views, win, subject, dimension=ask.dimension, forms=ask.forms or _goal_forms(goal or _goal_in(views, ask.dimension, ask.noun, ask.value), ask.dimension))
    pool = items or ([goal] if goal else [])
    unit = _unit_of(pool, ask.dimension, ask.unit) if pool else ask.unit or _DEFAULT_UNIT[ask.dimension]
    left: list[Item] = []
    if ask.dimension == "money":
        ([items], left) = _in_one_currency(items)
        unit = items[0].symbol if items else unit
    done = sum(i.value for i in items)
    out.lines.append(_verdict(ask.noun, _adjective(unit, aim), aim - done, unit))
    if items:
        line = _spent_line(items, unit, "", "")[0] if ask.dimension == "money" else _measures_line(items, unit, "")
        out.lines.append(line)
        _cite_all(out, items, line)
    if goal:
        _cite_all(out, [goal], out.lines[0])
    _left_out(out, left)
    return True


#: A difference between two stretches of the notes: "how much further did I
#: run than last week", "how much more did I spend in October than
#: September", "how much heavier am I this month than last month".
#: DOTALL and no `$`: the rest always matches, so a failed start cannot
#: rescan the tail (CodeQL 1873, polynomial on "than vs vs ...").
_LINK = lazy_compile(r"\s(?P<link>than|compared (?:to|with)|versus|vs\.?)\s+(?P<other>\S.*)", re.I | re.S)
_HOW = lazy_compile(r"^(?:and )?how (?:much|many)\b(?P<body>.*)$", re.I)
_DOING = lazy_compile(r"\b(?:did|have|had|do) (?:i|we) (?P<verb>[a-z]+)\b", re.I)
_MORE = {"more": "less", "further": "less", "farther": "less", "longer": "less", "heavier": "lighter"}
_LESS = {"less": "more", "fewer": "more", "lighter": "heavier", "shorter": "longer"}
_COMPARATIVE_DIMENSION = {"further": "length", "farther": "length", "heavier": "mass", "lighter": "mass", "longer": "time"}
#: What a doing is measured in, when the ask names no unit.
_VERB_DIMENSION = {
    "spend": "money", "pay": "money", "buy": "money",
    "run": "length", "walk": "length", "swim": "length", "ride": "length", "cycle": "length", "drive": "length", "hike": "length", "row": "length",
    "lift": "mass", "weigh": "mass", "lose": "mass", "gain": "mass",
    "work": "time", "study": "time", "practise": "time", "practice": "time", "sleep": "time",
}
_SPENT_FORMS = {"spent": "spend", "paid": "pay", "bought": "buy"}
_SIMPLE_PAST = {"spend": "spent", "pay": "paid", "buy": "bought"}


class _Diff(NamedTuple):
    dimension: str
    unit: str
    verb: str
    comparative: str
    being: str
    first: str
    second: str


def _names_window(text: str) -> bool:
    """Whether `text` names a month or a stretch of days, read against no clock."""
    return _month_asked(text, date(2000, 1, 1)) is not None or bool(recognise.find(text.lower()))


def _unit_named(body: str) -> tuple[str, str] | None:
    """The first real unit a question says ("km", "hours"): "in", "k" and
    "m" are units only glued to a number."""
    for word in re.findall(r"[a-zµ]+", body.lower()):
        dimension, named = _dimension_of(word)
        if named and dimension and word not in _CALENDAR and word not in recognise.GLUED_ONLY:
            return dimension, word
    return None


def _dimension_asked(body: str, comparative: str, verb: str) -> tuple[str | None, str]:
    """The dimension a difference is of: a distance, weight or time unit
    named; else money for spending; else another unit named, the doing
    ("run") or the comparative ("heavier")."""
    named = _unit_named(body)
    if named and named[0] in ("length", "mass", "time"):
        return named
    if _VERB_DIMENSION.get(verb) == "money":
        return ("time", "") if comparative == "longer" else ("money", "")
    return named or (_VERB_DIMENSION.get(verb) or _COMPARATIVE_DIMENSION.get(comparative), "")


def _difference_asked(q: str) -> _Diff | None:
    """The doing, the two windows and the comparative, or None. A comparison
    with no window after "than" ("a plane ticket than a train ticket") is
    not a difference of two sums."""
    link, how = _LINK.search(q), _HOW.match(q)
    if not link or not how or _ABOUT_WORDS.search(q) or not _names_window(link.group("other")):
        return None
    body = _LINK.sub("", how.group("body")).strip()
    comparative = next((w for w in re.findall(r"[a-z]+", body.lower()) if w in _MORE or w in _LESS), "")
    if not comparative and link.group("link").lower() == "than":
        return None
    doing = _DOING.search(body)
    verb = doing.group("verb").lower() if doing else ""
    verb = _SPENT_FORMS.get(verb, _BASE.get(verb, verb))
    dimension, unit = _dimension_asked(body, comparative, verb)
    if not dimension:
        return None
    return _Diff(dimension, unit, verb, comparative, "are" if re.search(r"\bam i\b", body, re.I) else "were" if re.search(r"\bwas i\b", body, re.I) else "", body, link.group("other"))


def _first_window(second: _Win, today: date) -> _Win | None:
    """"Than last week" compares with this week; "than September" with this month."""
    grain = second.span[2] if second.span else "month"
    return _window_asked({"week": "this week", "year": "this year", "day": "today"}.get(grain, "this month"), today)


def _past(verb: str, dimension: str) -> str:
    if verb in _PAST:
        return _PAST[verb][0]
    return _SIMPLE_PAST.get(verb) or ("spent" if dimension == "money" else verb + ("d" if verb.endswith("e") else "ed") if verb else "")


def _word_for(comparative: str, diff: float) -> str:
    """The comparative that is true of the difference: "further" for more, "less" for less."""
    comparative = "further" if comparative == "farther" else comparative
    up = comparative if comparative in _MORE else _LESS.get(comparative, "more")
    down = comparative if comparative in _LESS else _MORE.get(comparative, "less")
    return up if diff > 0 else down


def _side(items: list[Item], win: _Win, unit: str) -> str:
    if not items:
        return f"nothing recorded {win.said}"
    by_note: dict[str, float] = {}
    for item in items:
        name = _note_name(item.view)
        by_note[name] = by_note.get(name, 0) + item.value
    return f"{_say(unit, sum(by_note.values()))} {win.said} ({composer_lists.listed_most(by_note, lambda name, v: f'{name} {_say(unit, v)}')})"


def _in_one_currency(*sets: list[Item]) -> tuple[list[list[Item]], list[Item]]:
    """The sets kept to the currency most of their amounts are in, and the
    amounts of any other, which the answer names and does not add."""
    both = [i for one in sets for i in one]
    if not both:
        return list(sets), []
    signs = list(dict.fromkeys(i.symbol for i in both))
    sign = max(signs, key=lambda g: sum(1 for i in both if i.symbol == g))
    return [[i for i in one if i.symbol == sign] for one in sets], [i for i in both if i.symbol != sign]


def _left_out(out, left: list[Item]) -> None:  # noqa: ANN001
    """"Not counted": an amount in another currency, named beside the total."""
    if left:
        line = f"Not counted, in another currency: {realise.listed([f'{_money(i.symbol, i.value)} ({_note_name(i.view)})' for i in left])}."  # noqa: SLF001
        out.lines.append(line)
        _cite_all(out, left, line)


def _both_sets(d: _Diff, views: list, first: _Win, second: _Win) -> tuple[list[Item], list[Item], str, list[Item]]:
    """The items of each window, in one currency when money, the subject
    said, and the amounts left out for being in another."""
    drop = {*(_forms(d.verb) if d.verb else ()), d.comparative, d.unit, "did", "have", "had", "do", "am", "was", "i", "we", "much", "many"}
    subject, said = _subject(" ".join(w for w in d.first.split() if w.lower().strip("?.,") not in drop))
    forms = frozenset(_forms(d.verb)) if d.verb and d.dimension != "money" else frozenset()
    one, two = (_items(views, win, subject, dimension=d.dimension, forms=forms) for win in (first, second))
    left: list[Item] = []
    if d.dimension == "money":
        (one, two), left = _in_one_currency(one, two)
    return one, two, said, left


def _gap_line(d: _Diff, gap: float, unit: str, said: str, first: _Win, second: _Win, shown: float) -> str:
    on = f" on {said}" if said else ""
    if not gap:
        return f"Your notes record {_say(unit, shown)} both {first.said} and {second.said}{on}."
    lead = d.being or _past(d.verb, d.dimension) or "record"
    who = "You" if d.being or d.verb or d.dimension == "money" else "Your notes"
    return f"{who} {lead} {_say(unit, abs(gap))} {_word_for(d.comparative, gap)}{on} {first.said} than {second.said}."


def _difference(out, d: _Diff, views: list, today: date) -> bool:  # noqa: ANN001
    """Two sums over the same quantity in two windows, their difference, and
    both sets cited."""
    second = _window_asked(d.second, today, views)
    first = _window_asked(d.first, today, views) or (_first_window(second, today) if second else None)
    if not first or not second:
        return False
    one, two, said, left = _both_sets(d, views, first, second)
    if not one and not two:
        out.lines.append(f"I found no {d.unit or _DIMENSION_NOUN.get(d.dimension, 'amounts spent')} {first.said} or {second.said} in your notes.")
        return True
    unit = _unit_of(one + two, d.dimension, d.unit)
    total = sum(i.value for i in one)
    out.lines.append(_gap_line(d, total - sum(i.value for i in two), unit, said, first, second, total))
    both = f"That is {_side(one, first, unit)} against {_side(two, second, unit)}."
    out.lines.append(both)
    _cite_all(out, one + two, both)
    _left_out(out, left)
    return True


#: "how much more did I walk than run": the same notes, two doings (L-chat-234). Not a window after "than", so
#: it is not `_difference_asked`'s.
_VERSUS = re.compile(
    r"^(?:and )?how (?:much|many) (?:(?P<cmp>more|less|further|farther|longer|fewer) )?(?:did|have|do) (?:i|we) (?P<a>[a-z]+)"
    r"(?: (?:a lot|so much))? (?:than|compared (?:to|with)|versus|vs\.?) (?:(?:i|we) (?:have |had |did )?)?(?P<b>[a-z]+)\W*$",
    re.I,
)


#: "walked compared to ran", "my walks versus my runs": the same difference with no "how much" in front. Read here,
#: before `composer_ask.compare_sides` takes it for two words to list (L-chat-234).
_VERSUS_BARE = re.compile(
    r"^(?:and )?(?P<cmp>)(?:(?:my|our|the) )?(?P<a>[a-z]+) (?:than|compared (?:to|with)|versus|vs\.?) (?:(?:my|our|the) )?(?P<b>[a-z]+)\W*$",
    re.I,
)


class _Versus(NamedTuple):
    dimension: str
    comparative: str
    a: str
    b: str


def _doing(word: str) -> str:
    """"walks", "ran", "running" as the verb the dimension table holds ("walk", "run"); the word itself when none."""
    w = _BASE.get(_SPENT_FORMS.get(word, word), _SPENT_FORMS.get(word, word))
    return next((v for v in _VERB_DIMENSION if w in _forms(v)), w)


def _versus_asked(q: str) -> _Versus | None:
    m = _VERSUS.match(q) or _VERSUS_BARE.match(q)
    if not m:
        return None
    a, b = (_doing(m.group(side).lower()) for side in ("a", "b"))
    dimension = _VERB_DIMENSION.get(a)
    #: "how much more did I read than write": two doings with no amount the engine measures; said, not listed as notes.
    if m.re is _VERSUS and a not in _VERB_DIMENSION and b not in _VERB_DIMENSION and a != b:
        return _Versus("", (m.group("cmp") or "more").lower(), m.group("a").lower(), m.group("b").lower())
    if not dimension or dimension == "money" or _VERB_DIMENSION.get(b) != dimension or a == b:
        return None
    return _Versus(dimension, (m.group("cmp") or "more").lower(), a, b)


def _versus(out, v: _Versus, views: list) -> bool:  # noqa: ANN001
    """Two sums, one per doing, and their difference, both cited."""
    if not v.dimension:
        out.lines.append(f"I can only subtract amounts I can measure (distance, time, weight), and your notes give none for {v.a} or {v.b}.")
        return True
    sides = [_items(views, None, [], dimension=v.dimension, forms=frozenset(_forms(verb))) for verb in (v.a, v.b)]
    if not sides[0] and not sides[1]:
        out.lines.append(f"I found no {_DIMENSION_NOUN.get(v.dimension, 'amounts')} for {_done(v.a)} or {_done(v.b)} in your notes.")
        return True
    unit = _unit_of(sides[0] + sides[1], v.dimension)
    gap = sum(i.value for i in sides[0]) - sum(i.value for i in sides[1])
    first, second = _past(v.a, v.dimension), _past(v.b, v.dimension)
    out.lines.append(f"You {first} {_say(unit, abs(gap))} {_word_for(v.comparative, gap)} than you {second}." if gap else f"You {first} and {second} the same, {_say(unit, sum(i.value for i in sides[0]))}.")
    both = " against ".join(f"{_say(unit, sum(i.value for i in items))} {past}" + (f" ({realise.listed(sorted({_note_name(i.view) for i in items}))})" if items else "") for items, past in zip(sides, (_done(v.a), _done(v.b)), strict=True))
    out.lines.append(f"That is {both}.")
    _cite_all(out, sides[0] + sides[1], out.lines[-1])
    return True


def asks(question: str) -> bool:
    q = " ".join(composer_lists._q(question).split())  # noqa: SLF001
    if _total_asked(q) is not None or _DUE_ASK.match(q) or _measure_asked(q) or _left_asked(q) or _target_asked(q) or _difference_asked(q) or _versus_asked(q):
        return True
    m = _MOST.match(q)
    return bool(m and set(m.group(2).lower().rstrip("?. ").split()) & _MONEY_NOUNS)


def sums_a_measure(question: str) -> bool:
    """"How many km have I run" is a sum, asked before the one-value slots
    ("how many km is the walk") read a single sentence."""
    q = " ".join(composer_lists._q(question).split())  # noqa: SLF001
    return composer_money_goal.asked(q) is not None or _measure_asked(q) is not None or _left_asked(q) is not None or _target_asked(q) is not None or _difference_asked(q) is not None or _versus_asked(q) is not None


def records_amounts(text: str, measured: bool = True) -> bool:
    """A note that names spending, a refund or a budget and holds an amount, or (`measured`) holds a measure: "500 g strong
    flour" is no part of what was spent."""
    #: A standing amount ("£412 a year") is an amount a note records, whatever its words (R9-10).
    return bool(_read(text) and (_SPENDING.search(text) or _REFUND.search(text) or _TARGET_WORD.search(text))) or bool(_rates_in(text)) or composer_money_goal.holds_savings(text) or measured and any(m[0] != "money" for m in recognise.measures(text))


def recorded_notes(list_page, holds=None) -> Scanned:  # noqa: ANN001
    """The newest notes `holds` is true of (by default, that record an amount or a measure); see `composer_money_scan`."""
    return composer_money_scan.recorded_notes(list_page, holds or (lambda text: bool(re.search(r"\d", text)) and records_amounts(text)))


def answer(out, asked: str, views: list, today: date) -> bool:  # noqa: ANN001
    """A sum or a maximum of the amounts spent; False when `asked` is not one."""
    q = " ".join(composer_lists._q(asked).split())  # noqa: SLF001
    if (diff := _difference_asked(q)) and _difference(out, diff, views, today):
        return True
    if verses := _versus_asked(q):
        return _versus(out, verses, views)
    if composer_money_goal.answer(out, q, views, today, _BASE, _say, lambda v: frozenset(_forms(v) | _forms(_done(v)))):
        return True
    if target := _target_asked(q):
        return _toward(out, target, views, today)
    if left := _left_asked(q):
        return _due(out, left[2], views, today, left[0], left[1])
    if measure := _measure_asked(q):
        return _measure(out, measure, views, today)
    if (rest := _total_asked(q)) is not None:
        return _spent(out, rest, views, today)
    if m := _DUE_ASK.match(q):
        return _due(out, f"{m.group('subject') or ''} {m.group('rest')}", views, today)
    if m := _MOST.match(q):
        return _most(out, m.group(1), m.group(2), views)
    return False
