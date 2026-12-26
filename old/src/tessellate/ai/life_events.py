"""Whether a question names a thing in somebody's life, and whether a note says that thing happened on its day.

`life_times` dates a question by a note, so a wrong reading here is a wrong date said as a fact. Two rules follow.

- **The question** must name a life, not the world: something "I" or "we" did, something a named person did, or a life's own
  event (a wedding, a move, surgery). "The French Revolution" is neither, and goes to whoever answers general knowledge.
- **The note** must say so itself: a past verb with the right subject, a day named as the day ("First day at Halden"), or
  the event and "today". A plan, a doubt, a dream, a denial, somebody else's news, another day's event and a page of
  study all hold the same words and date nothing.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache

from tessellate.ai import note_rank
from tessellate.core import calendar_words
from tessellate.core.lazyre import lazy_compile

_I = re.IGNORECASE
_WORD = lazy_compile(r"[^\W_]+(?:'[^\W\d_]+)?")


@dataclass(frozen=True)
class Event:
    """One kind of happening, in the forms it is written in."""

    name: str
    base: frozenset[str] = frozenset()
    past: frozenset[str] = frozenset()
    ing: frozenset[str] = frozenset()
    nouns: frozenset[str] = frozenset()


def _event(name: str, base: str = "", past: str = "", ing: str = "", nouns: str = "") -> Event:
    return Event(name, *(frozenset(forms.split()) for forms in (base, past, ing, nouns)))


#: "broken" is no past verb here ("a broken wrist" may be years old); `_broken_since` reads it.
_EVENTS = (
    _event("move", "move", "moved", "moving", "move"),
    _event("start", "start begin join", "started began joined", "starting beginning joining"),
    _event("leave", "leave quit resign", "left quit resigned", "leaving quitting resigning", "resignation"),
    _event("marry", "marry wed", "married wed", "marrying", "wedding"),
    _event("engage", "propose", "engaged proposed", "proposing", "engagement"),
    _event("divorce", "divorce separate", "divorced separated", "divorcing", "divorce breakup separation"),
    _event("break", "break fracture", "broke fractured", "breaking"),
    _event("fall", "fall slip trip", "fell slipped tripped", "falling"),
    _event("crash", "crash", "crashed", "crashing", "crash accident"),
    _event("die", "die", "died", "dying", "death"),
    _event("born", "", "born", "", "birth"),
    _event("graduate", "graduate", "graduated", "graduating", "graduation"),
    _event("retire", "retire", "retired", "retiring", "retirement"),
    _event("run", "run", "ran", "running", "race marathon halfmarathon 5k 10k triathlon parkrun"),
    _event("climb", "climb hike", "climbed hiked", "climbing hiking", "climb hike"),
    _event("finish", "finish complete", "finished completed", "finishing completing"),
    _event("buy", "buy", "bought", "buying"),
    _event("sell", "sell", "sold", "selling"),
    _event("adopt", "adopt", "adopted", "adopting", "adoption"),
    _event("meet", "meet", "met"),
    _event("pass", "pass", "passed", "passing"),
    _event("fail", "fail", "failed", "failing"),
    _event("win", "win", "won", "winning"),
    _event("lose", "lose", "lost", "losing", "redundancy"),
    _event("read", "read", "read finished", "reading"),
    _event("study", "study", "studied", "studying"),
    _event("go", "go fly visit arrive land", "went flew visited arrived landed", "going flying visiting", "trip holiday honeymoon visit"),
    _event("have", "have get", "had got", "having getting"),
    _event("occasion", nouns="funeral surgery operation interview exam party birthday christening reunion concert festival diagnosis"),
)
_NAMED = {e.name: e for e in _EVENTS}
#: Verbs that say nothing alone: "when I started" and "after I joined" name no one thing.
_NEEDS_MORE = frozenset("start leave finish buy sell meet pass fail win lose read study go have run climb adopt break".split())
_SAID_EXACTLY = frozenset({"run", "occasion"})
_TRIP = frozenset("trip holiday honeymoon visit break weekend".split())
#: A birth or a death dates by whose it was.
_NEEDS_WHO = frozenset({"die", "born"})

_KIN = frozenset(
    "mum mom mam dad mother father sister brother wife husband partner son daughter gran grandma granny grandad grandpa grandfather grandmother nan nana aunt auntie uncle "
    "cousin niece nephew girlfriend boyfriend fiance fiancee friend boss parents baby dog cat puppy kitten kids".split())
#: "When the boiler broke": the few things a home says "the" of.
_HOUSEHOLD = frozenset("baby dog cat puppy kitten car boiler roof washing-machine fridge oven kids".split())
_ME = frozenset("i we i've we've i'm we're my our".split())
_I_OR_WE = frozenset({"i", "we", "i'm", "we're"})
_BEFORE_A_VERB = frozenset("was were is are am been day long big great yesterday this morning afternoon evening".split())
_DETERMINERS = frozenset("the a an my our her his their this that".split())
_NO_NAME = frozenset(
    "i we he she they it you people everyone everybody someone somebody nobody who what which there this that these those the a an his her their its your when while "
    "all some any many not to for of in on at".split())
_AUX = frozenset("have has 've just finally all both officially then now today actually already also and so well yay got get did we've i've".split())
#: "I was moved by it" is no move; "was born", "were married" are the thing itself.
_WITH_WAS = frozenset({"born", "marry", "engage"})
_SMALL = frozenset(
    "a an the i we he she they it you me us my our his her their your its and or of in on at to from with by for up out as into was were is are am be been did do had have has "
    "got get went go going when while that this there then all first last just time back day days own new very big little".split())
_HOME_WORDS = frozenset("house home flat place apartment".split())
_JOB_WORDS = frozenset("job work role company office".split())
#: "Left work" is every evening.
_JOB_SAID = frozenset({"job", "role"})
_STREET = frozenset("road street lane avenue".split())
_ALONE_THEN = frozenset("today tonight this yesterday last at from in on to with off down over out and finally of".split())
_OF_A_HOME = _HOME_WORDS | _STREET | frozenset("moving keys van boxes rent landlord kitchen".split())
_MOVED_ON = frozenset("house home flat in into out to today yesterday this last from back here".split())
#: "Read half of it".
_PART_OF = frozenset("half most rest finally".split())
_STUDY_SHELVES = frozenset(
    "study studies history reading books book school course courses lecture lectures revision learning university uni research article articles quotes quote film films tv dreams dream "
    "fiction writing stories story podcasts".split())
_PEOPLE_SHELVES = frozenset("people family friends contacts".split())

#: --- what a sentence may not say ---------------------------------------------------------------------------------
NEGATED = lazy_compile(r"\b(?:not|no|never|nearly|almost|without|instead|neither|nor|can(?:no|')t|\w+n't)\b", _I)
MODAL = lazy_compile(r"\b(?:might|could|would|should|will|shall|must|can|maybe|perhaps|possibly|probably|hopefully|supposed|meant to|(?-i:may))\b|'(?:ll|d)\b", _I)
#: The whole sentence is in doubt, looks back, or is what somebody else says.
UNSURE = lazy_compile(
    r"\b(?:if|unless|whether|wish\w*|hop(?:e|es|ed|ing)|imagin\w+|pretend\w*|suppose|as though|like we|say|says|said|told|tells|thinks?|thought|reckons?|heard|apparently|rumou?r\w*|news|or (?:will|would|not|maybe|so|rather))\b", _I)
LOOKS_BACK = lazy_compile(
    r"\b(?:cost|from the|since|after|before|until|till|when|once|remember\w*|anniversary|photos?|pictures|thank\w*|in the end|used to|back in|the (?:day|week|year|night|time) (?:we|i)|again)\b", _I)
PLANNED = lazy_compile(
    r"\b(?:book(?:ed|ing)|schedul\w+|arrang\w+|confirm\w*|pack(?:ing)|plan\w*|going to|gonna|(?:are|is|am|'re|'m|'s) (?:getting|moving|leaving|starting|having|running)\b(?!.*\btoday\b)|decid\w+|"
    r"sign(?:ed|ing)? up|choosing|list|need\w*|want\w*|next|offer\w*|ideas?|ready|prep\w*|practi\w+|rehears\w+|invit\w+|tickets?|deposit|quotes?|countdown|to go|due|reminder|"
    r"to-?do|save the date|try(?:ing)?|tried|about to|looking (?:at|for|forward)|consider\w*|thinking)\b", _I)
OTHER_DAY = lazy_compile(
    r"\b(?:tomorrow|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|(?:1[0-9]|20)\d\d|ago|(?:last|this) (?:week\w*|month|year|spring|summer|autumn|fall|winter|time)|later|soon|the other day|"
    r"\d{1,2}(?:st|nd|rd|th)|years?|twice|times|always|often|usually|every|each|in (?:a|an|one|two|three|four|five|six|\d+) (?:days?|weeks?|months?))\b"
    r"|\b(?-i:" + "|".join(m.capitalize() for m in calendar_words.MONTH_ALT_LOWER.split("|")) + r")\b", _I)
STUDIED = lazy_compile(
    r"\b(?:stud(?:y|ied|ying)|revis\w+|chapter|lectures?|lessons?|textbook|essay|history|read(?:ing)?|documentary|learn\w*|podcast|article|novel|film|movie|episode|watch\w*|century|war|quiz|poem about)\b", _I)
#: Said anywhere, these undo the whole note.
UNREAL = lazy_compile(r"\b(?:dream(?:t|ed|ing|s)?|nightmares?)\b(?! (?:home|house|flat|job|place))|\b(?:fiction|short story|character|plot|scene)\b|\bin (?:my|the|a) (?:[^\W_]+ )?game\b|\bsims\b|\b(?:wrote|writ(?:e|ing)|draft\w*) (?:a |my |the )?(?:[^\W_]+ )?story\b", _I)
CANCELLED = lazy_compile(r"\b(?:fell through|called off|cancel\w*|postpon\w+|reschedul\w+|put (?:back|off)|delayed|just kidding|joking)\b", _I)
BOX = lazy_compile(r"^\s*[-*] \[[ xX]\]", re.M)

_TODAY = lazy_compile(r"\b(?:today|tonight|this (?:morning|afternoon|evening|lunchtime))\b", _I)
_YESTERDAY = lazy_compile(r"\b(?:yesterday|last night)\b", _I)
_CLAUSE = lazy_compile(r"[,;:()]|\s[-–\u2014]\s|\u2014|\s(?:but|so|because)\s|\s(?:and|then)\s(?=(?:i|we)\b)", _I)
#: A day named as the day of it. Said of oneself: "Mum's first day" does not start with it.
_THE_DAY = lazy_compile(r"^\W*(?:my |our |the |it's |(?:today|this) (?:is|was) )?(?:(?P<first>(?:very )?first day (?:at|in|of|as)|day one (?:at|in|of))|(?P<last>last day (?:at|in|of))|(?P<move>moving day))\b(?P<rest>.*)$", _I)
_FOR_SOMEBODY = lazy_compile(r"\bfor (?-i:[A-Z])|\bfor (?:my|our|the)\b")
_ATTENDED = lazy_compile(r"\b(?:(?:went|been|drove|came|made it|got) to|(?:was|were) at|^at|had(?! to\b)|did|ran|finished|completed|sat|survived|climbed|went on) (?P<whose>(?:[^\W_]+(?:'s)? ){0,4})$", _I)
#: After the event's noun these go on about it; any other word makes it part of another thing ("wedding dress").
_GOES_ON = frozenset(
    "today tonight this yesterday last was is went in at on with and day done finally over to of up up' together complete survived".split())
_ABOUT = frozenset("for about re of before after from to on".split())
#: Getting ready is written in the past tense too.
_GOT_READY = lazy_compile(
    r"\b(?:bought|ordered|booked|chose|picked|sent|paid|asked|invited|tried|arranged|found|trained|practised|practiced|planned|researched|looked|called|emailed|rang|texted|talked|spoke|discussed|decided|"
    r"wrote|drafted|collected|printed|agreed|made|started|need\w*)\b", _I)
_PAST_VERB = lazy_compile(
    r"\b(?:(?!(?:tired|need|speed|seed|feed|indeed|hundred|sacred|naked|wicked|kindred|red|shed|bed)\b)[a-z]{2,}ed|began|broke|came|cried|danced|did|drank|drove|ate|fell|felt|flew|gave|got|had|held|knew|laid|"
    r"laughed|left|lost|met|ran|read|rose|sang|sat|saw|slept|spent|stood|swam|told|took|went|woke|won|wore|was|were)\b", _I)


@dataclass(frozen=True)
class Thing:
    """What a question dates itself by: the kind of event, whose, and the words a note must hold besides."""

    event: Event | None
    words: tuple[str, ...]
    people: frozenset[str]
    mine: bool
    #: The words may be only a name ("before Snowdon"), which a day out or a trip is called by.
    trip: bool = False
    #: "When I started my new job": the job is said in the note, in any of its words.
    job: bool = False


_ANYTHING_OF_MINE = Thing(None, (), frozenset(), True)


@lru_cache(maxsize=20_000)
def stem(word: str) -> str:
    """The composer's stem, kept: a question reads the same few thousand words in every note."""
    return note_rank.word_keys([word])[0]


def plain(text: str) -> str:
    """The text with one kind of apostrophe and "half marathon" as the one word it is: it is no marathon."""
    return re.sub(r"\bhalf[ -]marathon\b", "halfmarathon", str(text or "").replace("’", "'"), flags=_I)


def tokens(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(plain(text))]


def _bare(word: str) -> str:
    return re.sub(r"'s$", "", word)


def stems(text: str) -> set[str]:
    return {stem(_bare(w)) for w in tokens(text)}


# --- the question ----------------------------------------------------------------------------------------------------
def thing(said: str, *, personal: bool) -> Thing | None:
    """The happening `said` names, or None when it is no life's: `personal` when the question asks about "I" or "we"."""
    words = tokens(re.sub(r"^(?:that |when |(?:the )?(?:day|time) (?:that |when )?)+", "", said.strip(" ?.!,"), flags=_I))
    if not words or len(words) > 9 or words[0] in ("his", "her", "their"):
        return None
    return _was_there(words) or _by_day(words) or _clause(words, personal) or _doing(words) or _noun(words) or _by_name(words, personal)


def _made(event: Event | None, words: list[str], people: frozenset[str] = frozenset(), *, mine: bool = False, trip: bool = False) -> Thing | None:
    job = bool(event and event.name in ("start", "leave", "lose") and _JOB_WORDS & {*words})
    kept = _kept(event, words, people, job)
    #: "When I started" and "after I joined" name nothing yet.
    enough = kept or job or event is not None and event.name not in _NEEDS_MORE or people and not mine
    return Thing(event, kept, people, mine, trip, job) if enough and len(kept) <= 4 else None


def _kept(event: Event | None, words: list[str], people: frozenset[str], job: bool) -> tuple[str, ...]:
    """The stems a note must hold beside the event itself."""
    said = event.base | event.past | event.ing | event.nouns if event else frozenset()
    left_out = said | _SMALL | _TRIP | people | (_JOB_WORDS if job else frozenset()) | (_HOME_WORDS if event and event.name == "move" else frozenset())
    #: Of an event with several nouns the one asked for is kept: a 10k is no marathon.
    exact = [w for w in words if event and event.name in _SAID_EXACTLY and w in event.nouns]
    return tuple(dict.fromkeys(stem(w) for w in [*(_bare(w) for w in words if _bare(w) not in left_out), *exact]))


def _was_there(words: list[str]) -> Thing | None:
    """"(While) I was in Lisbon", "we were moving house"."""
    if len(words) < 3 or words[0] not in ("i", "we") or words[1] not in ("was", "were"):
        return None
    if words[2] in ("in", "at", "on", "away"):
        return _made(None, words[3:], mine=True, trip=True)
    return _doing(words[2:])


def _by_day(words: list[str]) -> Thing | None:
    """"My first day at Halden"."""
    line = " ".join(words)
    if (m := re.match(r"(?:my |our |the )?(first|last) day (?:at|in|of|as) (.+)", line)) is None:
        return None
    return _made(_NAMED["start" if m[1] == "first" else "leave"], m[2].split(), mine=True)


def _verb_at(words: list[str]) -> tuple[int, Event] | None:
    """The verb of a clause: a past one, or the plain one that follows "did"."""
    found = [(i, e) for i, w in enumerate(words[:5]) if i for e in _EVENTS if w in e.past or w in e.base]
    #: "Got married", "had surgery": the thing is what follows.
    strong = [f for f in found if f[1].name != "have"]
    return strong[0] if strong and (not found or strong[0][0] <= found[0][0] + 1) else found[0] if found else None


def _clause(words: list[str], personal: bool) -> Thing | None:
    """"We moved house", "Mum broke her wrist", "the dog died"."""
    if (at := _verb_at(words)) is None:
        return None
    where, event = at
    who = [w for w in words[:where] if w not in _AUX and w not in ("was", "were", "had", "first")]
    rest = words[where:]
    if not who or any("'" in w and w not in _ME for w in who):
        return None
    if who in (["i"], ["we"]) or "i" in who and "and" in who:
        return _made(_what_was_had(event, rest[1:]), rest, mine=True)
    people = _named(who, personal)
    return _made(event, rest, people) if people else None


def _what_was_had(event: Event, rest: list[str]) -> Event:
    """"Had surgery", "went to the funeral", "ran the 10k": the thing is the noun, whatever the verb."""
    noun = next((e for e in _EVENTS for w in rest if w in e.nouns), event)
    return noun if event.name in ("have", "go", "run", "finish") else event


def _named(who: list[str], personal: bool) -> frozenset[str]:
    """Who did it: "my sister", "Tom and Hannah", and "the boiler" in a question about oneself; empty for anybody else."""
    if len(who) == 2 and (who[0] in ("my", "our") or who[0] == "the" and personal and who[1] in _HOUSEHOLD):
        return frozenset(who[1:])
    return frozenset() if len(who) > 3 or {*who} & _NO_NAME else frozenset(who) - {"and"}


def _doing(words: list[str]) -> Thing | None:
    """"Moving", "starting at Halden", "getting married"."""
    event = next((e for e in _EVENTS if words[0] in e.ing), None)
    if event is not None and event.name == "have":
        event = next((e for e in _EVENTS for w in words[1:] if w in e.past or w in e.nouns), event)
    return _made(event, words, mine=True) if event else None


def _noun(words: list[str]) -> Thing | None:
    """"Tom's wedding", "the 10k", "my surgery", "the Lisbon trip"."""
    trip = any(w in _TRIP for w in words)
    event = next((e for e in _EVENTS for w in words if w in e.nouns), _NAMED["go"] if trip else None)
    if event is None:
        return None
    people = frozenset(_bare(w) for w in words if w.endswith("'s") or w in _KIN)
    if event.name in _NEEDS_WHO and not people:
        return None
    return _made(event, words, people, mine=words[0] in ("my", "our") and not people, trip=trip)


def _by_name(words: list[str], personal: bool) -> Thing | None:
    """"Before Snowdon": only a name, so only in a question about oneself."""
    if not personal or len(words) > 3 or any(w in _NO_NAME for w in words):
        return None
    return _made(None, words, trip=True)


# --- the note --------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Page:
    title: str
    sentences: tuple[str, ...]
    shelves: frozenset[str]
    tags: frozenset[str]
    day: date


def _own_day_off(text: str, day: date) -> str:
    """The note's own date written in it ("14 February: moved in") is no other day."""
    if not re.search(r"\d", text):
        return text
    month = f"(?:{day:%B}|{day:%b})"
    return re.sub(rf"\b(?:{day.day}(?:st|nd|rd|th)? {month}|{month} {day.day}(?:st|nd|rd|th)?|{day.isoformat()})\b(?:,? {day.year}\b)?", "", text, flags=_I)


def page(note: dict) -> _Page:
    lines = [line.strip() for line in plain(_own_day_off(note["content"], note["created_at"].date())).splitlines() if line.strip()]
    title = lines.pop(0).lstrip("# ").strip() if lines and lines[0].startswith("#") else ""
    said = [s.strip() for line in lines for s in re.split(r"(?<=[.!?])\s+", re.sub(r"^(?:#+|[-*>]|\d+\.)\s+", "", line)) if s.strip()]
    tags = {str(t).lower() for t in note.get("tags") or ()}
    return _Page(title, tuple(said[:8]), frozenset({*tokens(note.get("category") or ""), *tags}), frozenset(s for t in tags for s in stems(t)), note["created_at"].date())


def sound(sentence: str, *, study: bool = False) -> bool:
    """Whether a sentence can say that something happened on its day at all."""
    if sentence.rstrip(" *_)").endswith("?") or not study and STUDIED.search(sentence):
        return False
    return not (UNSURE.search(sentence) or LOOKS_BACK.search(sentence) or PLANNED.search(sentence) or OTHER_DAY.search(sentence))


def _studies(asked: Thing) -> bool:
    return bool(asked.event and asked.event.name in ("read", "study"))


def happened(note: dict, asked: Thing) -> tuple[int, date] | None:
    """How plainly a note says `asked` happened, and on which day; None when it does not say so."""
    if asked.event and not _names(asked.event).search(note["content"]) or undone(note["content"]):
        return None
    read = page(note)
    if not _studies(asked) and read.shelves & _STUDY_SHELVES or not _holds_all(read, note, asked):
        return None
    if read.title and (day := _titled(read, asked)) is not None:
        return 3, day
    day = _said_so(read, asked) or _broken_since(read, asked)
    return (2, day) if day is not None else None


@lru_cache(maxsize=64)
def _names(event: Event) -> re.Pattern[str]:
    """Any word that could say the event, so a notebook of thousands is read closely only where one stands."""
    forms = event.past | event.ing | event.nouns | {"first day", "last day", "moving day", "day one", "half.marathon"}
    #: "Mum fell. Broken wrist" (`_broken_since`).
    return re.compile(rf"\b(?:{'|'.join(sorted(forms | (_NAMED['fall'].past if event.name == 'break' else frozenset())))})\b", _I)


def undone(text: str) -> bool:
    """A list of things to do, a dream, a story or a thing called off: nothing in it dates anything."""
    return bool(BOX.search(text) or UNREAL.search(text) or CANCELLED.search(text))


def _holds_all(read: _Page, note: dict, asked: Thing) -> bool:
    wanted = (*asked.words, *map(stem, asked.people))
    return (not wanted or (stems(f"{note['content']} {note.get('category') or ''}") | read.tags).issuperset(wanted)) and (not asked.job or _names_a_job(read, note["content"]))


def _names_a_job(read: _Page, text: str) -> bool:
    return bool(_JOB_WORDS & ({*tokens(text)} | read.shelves)) or bool(re.search(r"\b(?:first|last) day at\b", text, _I))


def _day_of(sentence: str, day: date) -> date | None:
    before, now = _YESTERDAY.search(sentence), _TODAY.search(sentence)
    return None if before and now else day - timedelta(days=1) if before else day


def _clauses(sentence: str) -> Iterator[tuple[str, str]]:
    """Each clause that is neither denied nor in doubt, with what stands before it."""
    start = 0
    for m in [*_CLAUSE.finditer(sentence), None]:
        end = m.start() if m else len(sentence)
        clause = sentence[start:end].strip()
        if clause and not NEGATED.search(clause) and not MODAL.search(clause):
            yield clause, sentence[:start]
        start = m.end() if m else end


def _said_so(read: _Page, asked: Thing) -> date | None:
    """The day of the first sentence that says it happened."""
    if asked.event is None:
        return None
    for at, sentence in enumerate(read.sentences):
        if not _names(asked.event).search(sentence):
            continue
        near = " ".join((read.title, sentence, *read.sentences[at + 1: at + 2]))
        if not sound(sentence, study=_studies(asked)) or asked.words and not (stems(near) | read.tags).issuperset(asked.words):
            continue
        so_far = " ".join((read.title, *read.sentences[:at]))
        for clause, before in _clauses(sentence):
            if _the_day(clause, asked) or _verb_says(clause, f"{so_far} {before}", read, asked, sentence) or _noun_says(clause, asked, read):
                return _day_of(sentence, read.day)
    return None


def _the_day(clause: str, asked: Thing) -> bool:
    """"First day at Halden." "Moving day." Not "Moving day is close"."""
    if asked.event is None or asked.people or (m := _THE_DAY.match(clause)) is None or _FOR_SOMEBODY.search(clause):
        return False
    kind = "start" if m["first"] else "leave" if m["last"] else "move"
    return kind == asked.event.name and not re.search(r"\b(?:is|will|minus|eve)\b" + (r"|^\s*(?:at|in)\b" if kind == "move" else ""), m["rest"], _I)


def _verb_says(clause: str, before: str, read: _Page, asked: Thing, sentence: str) -> bool:
    """A past verb of the event, or one going on "today", with the subject the question gave it."""
    if asked.event is None:
        return False
    words = tokens(clause)
    today = bool(_TODAY.search(sentence))
    for at, word in enumerate(words):
        going_on = today and word in asked.event.ing
        if word not in asked.event.past and not going_on or not _makes_sense(asked, clause, at, read):
            continue
        if _subject_is(words[:at], clause, before, read, asked, dated=today or bool(_YESTERDAY.search(sentence))):
            return True
    return False


def _makes_sense(asked: Thing, clause: str, at: int, read: _Page) -> bool:
    """Whether what follows the verb is what the question said: "bought the car", not "bought tyres for the car"; "left
    my job", not "left work early"; "moved into the flat", not "moved the sofa"."""
    after = tokens(clause)[at + 1:]
    if asked.job:
        return _is_of(after, lambda w: w in _JOB_SAID)
    if asked.words:
        return _is_of(after, lambda w: stem(_bare(w)) in asked.words)
    if asked.event is None or asked.event.name != "move":
        return _is_alone(after, clause, asked)
    return _is_a_move(after, clause, read, asked)


def _is_of(after: list[str], held: Callable[[str], bool]) -> bool:
    """The first words with any meaning after a verb are the ones asked for, whole ("the job", not "the job
    application"); or there are none, and the note says them beside it."""
    said = [w for w in after if w not in _PART_OF]
    first = next((i for i, w in enumerate(said) if held(w) or w not in _SMALL and not _TODAY.search(w)), None)
    if first is None:
        return True
    if not held(said[first]):
        return False
    rest = said[max(i for i, w in enumerate(said) if held(w)) + 1:]
    return not rest or rest[0] in _GOES_ON


def _is_alone(after: list[str], clause: str, asked: Thing) -> bool:
    """A verb asked for by itself says it by itself: "retired today", not "retired the old laptop", "fell asleep"."""
    if not after or asked.event is None:
        return True
    if asked.event.name == "marry" and re.search(rf"\b{re.escape(after[0].capitalize())}\b", clause):
        return True  # "married Jo"
    return after[0] in _ALONE_THEN and not (after[0] in ("in", "on") and asked.event.name in ("engage", "crash"))


def _is_a_move(after: list[str], clause: str, read: _Page, asked: Thing) -> bool:
    """A bare "moved" is of a home: into one, to an address or to a town. The writer's own needs something of a home in
    the note as well, for "we moved to Postgres" is written the same."""
    town = bool(re.search(r"\b(?:to|into) [A-Z]", clause))
    if after and not (after[0] in _MOVED_ON and _is_somewhere_to_live(after, town)):
        return False
    held = {*tokens(" ".join((read.title, *read.sentences)))} - {"home"} | read.shelves
    return after == ["in"] or bool(asked.people) and town or "home" in after[:1] or bool(held & _OF_A_HOME)


def _is_somewhere_to_live(after: list[str], town: bool) -> bool:
    """"House", "into the flat", "to Leeds"; not "house listings into a folder", "out of the way"."""
    if after[0] in _HOME_WORDS:
        return not after[1:] or after[1] in _GOES_ON
    if after[0] in ("to", "into", "from", "out", "back"):
        return town or bool({*after[1:6]} & {*_HOME_WORDS, *_STREET} or {*after[1:2]} & {"today", "here"})
    return True


def _subject_is(lead: list[str], clause: str, before: str, read: _Page, asked: Thing, *, dated: bool) -> bool:
    """Whether the words before the verb name the one the question is about. "Sam moved" is not "we moved"."""
    passive = {"was", "were", "be", "been", "being", "got", "get"} & {*lead}
    if "had" in lead or lead[-1:] == ["to"] or passive and asked.event and asked.event.name not in _WITH_WAS:
        return False
    who = [w for w in lead if w not in _AUX and w not in _BEFORE_A_VERB]
    if asked.people:
        return _is_them(who, clause, read, asked, dated)
    if who:
        return who[-1] in _I_OR_WE and (who[0] in _I_OR_WE or "and" in lead)
    return bool({"i've", "we've"} & {*lead}) or _is_ones_own(before, read)


def _is_them(who: list[str], clause: str, read: _Page, asked: Thing, dated: bool) -> bool:
    """Only the people asked about, by name: "Dad's car" is not Dad. A name that is no relation's is known to be in this
    life, and no page of history, when it is filed with people or the line says "today"."""
    if any(w.endswith("'s") for w in who) or not {*who} & asked.people:
        return False
    plain_words = _KIN | _HOUSEHOLD | {"my", "our", "the", "and"}
    if not all(w in plain_words or re.search(rf"\b{re.escape(w.capitalize())}\b", clause) for w in who):
        return False
    return dated or bool(asked.people & _KIN or read.shelves & _PEOPLE_SHELVES)


def _is_ones_own(before: str, read: _Page) -> bool:
    """A verb with no subject ("Moved in today") is the writer's, unless somebody else was just named."""
    if read.shelves & _PEOPLE_SHELVES:
        return False
    named = re.search(r"(?<![.!?:] )(?<!^)\b(?!I\b)[A-Z][a-z]+|(?:^|[.!?:] )(?!We\b)[A-Z][a-z]+(?= [a-z]+(?:ed|s)\b)", before.strip())
    return not named and not {*tokens(before)} & (_KIN | {"he", "she", "they"}) and not re.fullmatch(r"[A-Z][a-z]+(?: [A-Z][a-z]+)?", before.strip())


def _noun_at(text: str, asked: Thing, *, title: bool = False) -> re.Match[str] | None:
    """The event's noun standing as itself: "wedding", not "wedding dress"; and nobody else's when one's own is asked."""
    nouns = asked.event.nouns if asked.event else frozenset(n for e in _EVENTS for n in e.nouns)
    if asked.event and asked.event.name in _SAID_EXACTLY and (exact := frozenset(n for n in nouns if stem(n) in asked.words)):
        nouns = exact
    for m in _WORD.finditer(text):
        lead = tokens(text[: m.start()])
        if _bare(m[0].lower()) in nouns and _stands_alone(text[m.end():], asked) and _is_whose(lead, asked) and not (title and _ABOUT & {*lead}):
            return m
    return None


def _stands_alone(rest: str, asked: Thing) -> bool:
    after = tokens(rest)[:1]
    return not after or rest[0] in ",.!:;" or after[0] in _GOES_ON and after[0] != "on" or stem(after[0]) in asked.words


def _is_whose(lead: list[str], asked: Thing) -> bool:
    others = {_bare(w) for w in lead if w.endswith("'s") or w in _KIN}
    return not others or not asked.mine and (not asked.people or bool(others & asked.people))



def _noun_says(clause: str, asked: Thing, read: _Page) -> bool:
    """"Tom's wedding today", "went to the funeral", "ran the 10k"."""
    if asked.event is None or (m := _noun_at(clause, asked)) is None:
        return False
    lead = clause[: m.start()]
    if asked.people and not {_bare(w) for w in tokens(lead)} & asked.people:
        return False
    if (went := _ATTENDED.search(lead)) is not None:
        by, between = tokens(lead[: went.start()]), _WORD.findall(lead[went.start("whose"):])
        if not all(w[0].isupper() or _leads_to_it(w.lower(), asked) for w in between):
            return False  # "did a mock interview"
        return bool(asked.people & {*by}) or _subject_is(by, clause, "", read, _ANYTHING_OF_MINE, dated=True)
    return all(_leads_to_it(w, asked) for w in tokens(lead)) and bool(_TODAY.search(clause) or _YESTERDAY.search(clause))


def _leads_to_it(word: str, asked: Thing) -> bool:
    return word in _DETERMINERS | _KIN | _AUX | {"day", "big", "first", "last", "second", "own"} or word.endswith("'s") or stem(word) in asked.words


def _titled(read: _Page, asked: Thing) -> date | None:
    """A note called by the event, whose body tells it: "# Tom's wedding", then what happened there."""
    title = read.title
    if not sound(title, study=_studies(asked)) or NEGATED.search(title) or MODAL.search(title) or read.sentences and not sound(read.sentences[0]):
        return None
    if not (stems(title) | read.tags).issuperset((*asked.words, *map(stem, asked.people))):
        return None
    if _the_day(title, asked):
        return None if read.sentences and _is_not_the_day(read.sentences[0]) else _day_of(title, read.day)
    if _noun_at(title, asked, title=True) is None:
        return None
    return next((_day_of(s, read.day) for s in read.sentences if _tells(s)), None)


def _is_not_the_day(sentence: str) -> bool:
    """"Van at 9am, keys at noon", "Pack the kettle": the day as it is to be. "Mum's, not mine": somebody else's."""
    if re.match(r"(?!(?:it|that|there|here|what|let|today)'s)\w+'s\b", sentence, _I):
        return True
    clocked = re.search(r"\b\d{1,2}(?::\d\d)?\s?(?:am|pm)\b|\bat \d", sentence)
    return bool(clocked and not _PAST_VERB.search(sentence)) or bool(re.match(r"(?:get|pack|call|buy|take|label|ring|collect|check|book)\b", sentence, _I))


def _tells(sentence: str) -> bool:
    """A sentence of somebody who was there: past, their own, and not of getting ready for it."""
    if not sound(sentence) or _GOT_READY.search(sentence):
        return False
    for clause, _before in _clauses(sentence):
        if (m := _PAST_VERB.search(clause)) is None:
            continue
        who = [w for w in tokens(clause[: m.start()]) if w not in _AUX]
        if not who and m[0].lower() not in ("was", "were") or who and who[-1] in ("i", "we") or _TODAY.search(clause):
            return True
    return False


def _broken_since(read: _Page, asked: Thing) -> date | None:
    """"Mum fell on the back step. Broken wrist": the fall is the day it broke."""
    if asked.event is None or asked.event.name != "break" or not asked.words or not read.sentences:
        return None
    fell = Thing(_NAMED["fall"], (), asked.people, asked.mine)
    opening = " ".join(read.sentences[:3])
    first = read.sentences[0]
    broken = any(re.search(r"\b(?:broken|fractured|broke)\b", c, _I) and all(w in stems(c) for w in asked.words) for s in read.sentences[:3] if sound(s) for c, _ in _clauses(s))
    if not broken or not sound(first) or not opening:
        return None
    return _day_of(first, read.day) if any(_verb_says(c, before, read, fell, first) for c, before in _clauses(first)) else None


def is_ones_own_day(note: dict, pattern: re.Pattern[str]) -> bool:
    """Whether a note says in its own right that a journey began or ended ("Landed at noon", "Last day in Lisbon")."""
    if not pattern.search(note["content"]) or undone(note["content"]):
        return False
    read = page(note)
    if read.shelves & _STUDY_SHELVES:
        return False
    before = ""
    for sentence in filter(None, (read.title, *read.sentences)):
        if sound(sentence) and any(_is_my_own(clause, f"{before} {earlier}", read, pattern) for clause, earlier in _clauses(sentence)):
            return True
        before = f"{before} {sentence}" if sentence != read.title else ""
    return False


def _is_my_own(clause: str, before: str, read: _Page, pattern: re.Pattern[str]) -> bool:
    if (m := pattern.search(clause)) is None:
        return False
    lead = tokens(clause[: m.start()])
    if "day" in m[0].lower():
        return not any(w.endswith("'s") for w in lead)
    return _subject_is(lead, clause, before, read, _ANYTHING_OF_MINE, dated=True)