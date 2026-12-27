"""Words that say when or how much, never what a note is about (L-general-873).

"KPMG interview Tuesday 10am, level 12, ... Bring ID" filed under Courses & Study on "10am",
"level" and "id"; a quotation on "best" and "time". A bare number, a clock time, an ordinal, a day or month
name and a few filler words are left out of a note's words (`lexical_filing.tokens`), for the
notes the notebook holds and the note being filed alike, so they neither vote nor count as evidence.
"""

from __future__ import annotations

import functools
import re
from collections import Counter

from tessellate.ai import plain_words

_WHEN = (
    "monday tuesday wednesday thursday friday saturday sunday "
    "january february march april june july august september october november december "
    "jan feb mar apr jun jul aug sep sept oct nov dec "
    "today tonight tomorrow yesterday morning afternoon evening"
).split()
_FILLER = "id level best time times hour hours minute minutes works".split()
NOISE = frozenset(_WHEN + _FILLER)
#: "10am", "4pm", "3rd", "2nd", "12th".
_CLOCK = re.compile(r"^\d{1,2}(?::\d{2})?(?:am|pm)$|^\d{1,2}(?:st|nd|rd|th)$")


#: A web address: its scheme, "www" and the endings of its host say nothing; its site name and path do.
_URL = re.compile(r"https?://(\S+)", re.I)
_HOST_ENDINGS = frozenset("www com org net gov edu co io au uk nz ca us html htm php aspx".split())


def plain_links(text: str) -> str:
    """`text` with each address cut to its telling words: "https://www.ato.gov.au/calculators" is "ato calculators"."""
    return _URL.sub(lambda m: " ".join(w for w in re.split(r"[^A-Za-z0-9]+", m.group(1)) if w.lower() not in _HOST_ENDINGS), text)


_ITEM_LINK = re.compile(r"\[([^\]\n]+)\]\(#/(?!notes/\d)[^)\s]+\)")


def items_unlinked(text: str) -> str:
    """An answer as it was written, before the app linked the reminders, people and boards it names
    (`api/chat_named_links.py`): "“[Water the plants](#/reminders/1)”" is "“Water the plants”"."""
    return _ITEM_LINK.sub(r"\1", text or "")


#: "book the ryokan", "Book a table", "book before the prices rise": the verb, said before an article or a time. "A book of poems" and "Book club" are the noun.
_BOOK_VERB = re.compile(r"\bbook(?=\s+(?:the|a|an|my|our|your|it|them|us|before|by|early|ahead|now|online|tickets?|flights?|hotels?|trains?)\b)", re.I)
#: "Quote from Ali 18,500", "get two other quotes": a price asked for, not a saying kept.
_QUOTE_PRICE = re.compile(
    r"\bquotes?(?=\s+(?:from|by|for)\s+(?:\w+\s+){1,3}?[£$€]?\d)|(?<=\btwo )quotes\b|(?<=\bthree )quotes\b|(?<=\bother )quotes?\b"
    r"|(?<=\banother )quote\b|(?<=\bmore )quotes\b",
    re.I,
)
#: A tax return's own name, not a course's assessment.
_SELF_ASSESSMENT = re.compile(r"\bself[- ]assessment\b", re.I)
#: "250 a night", "180 dollars per night": the price of a stay, not a night.
_PRICE_NIGHT = re.compile(r"(?<=\d)(\s?(?:dollars|bucks|aud|usd)?\s?)(?:a|per)\s+night\b", re.I)
#: "Run the numbers", "runs out of memory", "ran the meeting", "running late": doing or lasting, never exercise.
#: "Ran the parkrun", "a run in the park" and "running shoes" keep the word.
_RUN_VERB = re.compile(
    r"(?<!\ba )\b(?:run|runs|ran|running)(?=\s+(?:out|low|late|into|away|"
    r"(?:the|a|an|my|our|some|this|that)\s+(?:numbers?|figures?|meetings?|tests?|reports?|scripts?|errands?|risk|bath|check|query|"
    r"migration|build|app|server|update|backup|workshop|session|shop|stall|business|team|project|cost|dishwasher|washing)|"
    r"(?:a|an|the|my|our)\s+(?:\w+\s+)?(?:club|company|charity|service|class|course|programme|cafe|caf\u00e9))\b)",
    re.I,
)
#: "A tutoring service run by two students", "the bakery is run by Sam": managed. "I ran by the lake" keeps the word.
_RUN_BY = re.compile(
    r"(\b(?:is|are|was|were|be|been|being|service|club|charity|business|company|shop|cafe|class|course|programme|group)"
    r"\s+)run(?=\s+by\b)",
    re.I,
)
#: "Reading is a town", "the train to Reading": a capital word said as a place names no category or tag of that name.
_PLACE = re.compile(
    r"\b[A-Z][a-z]+(?=\s+is\s+a\s+(?:\w+\s+)?(?:town|city|village|suburb|place|river|county|island)\b)"
    r"|(?<=\bin )[A-Z][a-z]+ing\b|(?<=\bto )[A-Z][a-z]+ing\b|(?<=\bnear )[A-Z][a-z]+ing\b|(?<=\bfrom )[A-Z][a-z]+ing\b"
)


#: The stocks of a feedback loop and the triage of a ticket queue: neither is money or a hospital.
_WORK_SENSE = re.compile(r"\bstocks?(?=\s+and\s+flows?\b)|\b(?:backlog|tickets?|support|bugs?|issues?|inbox) triage\b|\btriage(?=\s+(?:the\s+)?(?:backlog|tickets?|bugs?|issues?|inbox)\b)", re.I)


#: "Mum shares her recipes", "the shop stocks our jam": the verb, said before what is shared, never an investment.
#: "Shares in BHP", "bought shares with the bonus" keep the word.
_SHARES_VERB = re.compile(r"(?<!\bmy )(?<!\bour )(?<!\bhis )(?<!\bher )\b(?:shares|stocks)(?=\s+(?:the|a|an|my|our|your|her|his|their|its|it|them|this|that|these|those)\b)", re.I)
#: "the shares", "200 shares", "BHP shares": what is owned, whatever word follows it ("Sold 200 shares the day before").
#: Both read text whose trailing space is already off: `\s+$` tried again at every space of a long run.
_SHARES_OWNED = re.compile(r"(?:\b(?:the|these|those|some|any|more|all|of|other)|\d[,.]*%?)$", re.I)
_TICKER = re.compile(r"\b[A-Z][A-Z0-9.]{1,5}$")
#: A sentence that buys, sells or prices speaks of money, so its shares are money too: a doubt keeps the hold.
_MONEY_SENTENCE = re.compile(r"\b(?:buy|buying|bought|sell|selling|sold|own|owns|owned|trade[ds]?|trading|dividends?|invest\w*|portfolio|price[ds]?|worth|market|transfer\w*)\b", re.I)


def _without_shared(text: str) -> str:
    """`text` less the verbs "shares" and "stocks", where nothing near them says they are money."""

    def verb(found: re.Match) -> str:
        start = max(text.rfind(stop, 0, found.start()) for stop in ".!?\n") + 1
        ends = [at for stop in ".!?\n" if (at := text.find(stop, found.end())) >= 0]
        before = text[start:found.start()]
        near = before.rstrip()
        owned = near != before and (_SHARES_OWNED.search(near) or _TICKER.search(near))
        money = owned or _MONEY_SENTENCE.search(text[start:min(ends, default=len(text))])
        return found.group() if money else " "

    return _SHARES_VERB.sub(verb, text)


def without_places(text: str) -> str:
    """`text` less a word of it said as a place's name (`_PLACE`)."""
    return _PLACE.sub(" ", text)


def without_senses(text: str) -> str:
    """`text` with words said in another sense taken out: the verb "book", the "a night" of a price, "run" that is not
    exercise, the verb "shares", the quote that is a price, the self assessment that is tax, the stocks of a loop, the triage of tickets and a place named like a subject (L-general-1001; audit 2026-12-22). None of them says what the note is about."""
    #: Each rule below runs only where a word it cannot match without is there: `GET /entries` read the reasons of a
    #: page of notes through all nine, about a third of its cold second on 2,000 notes (L-general-5706).
    said = text.casefold()
    if "self" in said:
        text = _SELF_ASSESSMENT.sub("tax return", text)
    if "stock" in said or "triage" in said:
        text = _WORK_SENSE.sub(" ", text)
    if "quote" in said:
        text = _QUOTE_PRICE.sub(" ", text)
    if "is" in said or "ing" in said:
        text = without_places(text)
    if "run" in said or "ran" in said:
        text = _RUN_VERB.sub(" ", _RUN_BY.sub(r"\1", text))
    if "share" in said or "stock" in said:
        text = _without_shared(text)
    if "book" in said:
        text = _BOOK_VERB.sub(" ", text)
    return _PRICE_NIGHT.sub(r"\1", text) if "night" in said else text


@functools.lru_cache(maxsize=65536)  # pure; a long note repeats a few thousand words (L-general-2066)
def is_noise(word: str) -> bool:
    return word in NOISE or word.isdigit() or bool(_CLOCK.match(word))


#: A capitalised word that does not open a sentence or a line, said as a person: after "with", "call",
#: "ask" and the like, before "said", "called", "mobile", or owning something ("Raj's"). A title or a
#: place ("Finished Piranesi", "Shot 91 at Riverside") is what its note is about and stays evidence.
_NAME = r"[A-Z][a-z]+"
_PERSON = re.compile(
    rf"(?<![.!?:\n]\s)(?<!^)(?:\b(?:with|from|call|called|ring|rang|text|texted|email|emailed|ask|asked|tell|told|meet|met|and)\s+({_NAME})\b"
    rf"|\b({_NAME})(?:'s\b|\s+(?:said|says|called|rang|texted|wants|mobile|phone|number)\b))"
)


def proper_names(text: str) -> set[str]:
    """The people the note names, folded as `tokens` folds ("Dinner with Raj", "Raj mobile", "Mum said"),
    everyday words left out. A person's name the notebook shares says who, not what the note is about (L-general-873)."""
    from tessellate.ai import common_words

    found = {(m.group(1) or m.group(2)).lower() for m in _PERSON.finditer(text.strip())}
    return {fold(word) for word in found if word not in common_words.WORDS and not is_noise(word)}


@functools.lru_cache(maxsize=65536)
def fold(word: str) -> str:
    """A light plural and past-tense fold: "squats" is "squat", "rostered" is "roster"."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    if len(word) > 6 and word.endswith("ed") and not word.endswith("eed"):
        return word[:-2]
    return word


#: Two notes are worth linking when they share at least this many telling words: one uncommon word in two
#: short notes ("fridge" in a wifi password and a bin day) says nothing about both (audit 2026-12-22, b1).
PAIR_WORDS = 2
_ENDS_A_SENTENCE = frozenset(".!?:\n")
#: How much of something, never what: "square metre beds" and "two squares of chocolate" share no subject.
_MEASURE = frozenset("square metre meter gram kilo litre liter cup spoon inch foot feet mile pound dozen".split())


def telling_shared(one, other) -> list[str]:  # noqa: ANN001
    """The words two notes share that say what a note is about, in `one`'s order: no everyday word and no number."""
    return [word for word in dict.fromkeys(one) if word in other and len(word) > 2 and word.isalpha() and word not in plain_words.EVERYDAY and word not in _MEASURE]


def said_as(word: str, text: str) -> str:
    """`word` (folded, lower case) in the spelling `text` uses most: "tomatoe" is no word, and "Harbor" is a name.
    A capital that only opens a line or a sentence is not kept."""
    forms = Counter()
    for found in re.finditer(r"[^\W\d_]+", text):
        form = found.group()
        if word in (form.lower(), fold(form.lower())):
            before = text[max(0, found.start() - 8) : found.start()]
            gap = re.split(r"[^\W_]", before)[-1]  # the marks and spaces right before it
            opens = gap == before or not _ENDS_A_SENTENCE.isdisjoint(gap)
            forms[form.lower() if opens and form[1:].islower() else form] += 1
    return max(forms, key=lambda form: (forms[form], form != form.lower()), default=word)
