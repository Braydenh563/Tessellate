"""When a thing in one's life happened, told by the notes: "when did we move house", "how long have I had the dog".

The app shows and does not claim. A sentence can doubt, plan, joke, copy or be put right by a later one in more ways than
rules can list, so nothing here says on which day a thing happened: it gives the note's own words, the day that note was
written and how long ago that was, and the notes that speak of one thing stand together in date order. It is asked only
where no reader of dates has the day (`told_days.leaves_open`)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Container
from dataclasses import dataclass, replace
from datetime import datetime

from tessellate.ai import factgraph, promises_deeds, promises_read, realise, study, variants
from tessellate.ai.told_days import HALF, NAMED, NEAR, ON_THE_DAY, TELLS, Told, as_told, chosen, say, sentences, still_open
from tessellate.core import text_memo
from tessellate.core.calendar_words import MONTHS, WEEKDAYS
from tessellate.core.lazyre import lazy_compile

_WORD = lazy_compile(r"[^\W_]+(?:'[^\W\d_]+)?")
_TOLD = r"(?:(?:please )?(?:can you |could you )?(?:tell me |remind me |do you (?:know|remember) ))"
_LEAD = lazy_compile(r"^(?:(?:and|but|so|ok|okay|hey|hi|hello|well|oh|um|also),? )+", re.I)
_LOOSELY = lazy_compile(r"^(.*?\b(?:when|ago|date|day|month|year|since))\b,? (?:exactly|precisely|roughly|approximately|about|abouts|on earth)\b,?", re.I)
_POINTS = lazy_compile(r"\b(?:he|him|his|she|her|hers|they|them|their)\b", re.I)
_LONG = r"how (?:long|many (?:days|weeks|months|years))"
_WHEN = lazy_compile(
    rf"^(?P<told>{_TOLD})?(?:(?P<bare>when)|(?:on |in )?(?:what|which)(?: (?:was|is) the)? (?:exact )?(?:day|date|month|year)|{_LONG} ago)(?P<it> was it(?: that| when)?)?"
    rf"(?: that)?(?: (?P<aux>did|was|were|had|have|has))? (?P<did>.+)$"
    rf"|^{_TOLD}?{_LONG}(?: is it| has it been| was it)? since (?P<since>.+)$"
    rf"|^{_TOLD}?{_LONG} have (?:i|we) (?P<have>had|owned|known|lived|worked|been)(?: (?:at|in|with|together))* ?(?P<what>.*)$", re.I)
_LAST_TIME = lazy_compile(r"^(?P<told>.*?)(?:(?:when(?:'?s| is| was) )?(?:the )?(?P<which>last|first) time) (?:that )?(?P<did>.+)$", re.I)
#: Two words that are one doing, and a noun that tells of a doing, read as its verb; and the words a note is searched for.
_AS_VERB = tuple((lazy_compile(rf"\b(?:{said})\b", re.I), verb, tuple(search.split())) for said, verb, search in (
    ("pass(?:ed|es)? away|passing away", "died", "pass"), ("pick(?:ed|ing)? (?:up|out)", "got", "pick"),
    ("last (?:day|shift)|(?:handed in|gave) my notice", "left", "last notice"), ("first day", "started", "first"),
    ("(?:broke|break|split) up", "separated", "broke break split")))
#: Doings said by more than one word. A question of one is answered by a note of any.
_SAME = (
    "move relocate", "get buy adopt collect receive bring deliver", "die death dead", "leave quit resign", "start begin join", "finish complete", "sell",
    "marry wed wedding anniversary", "engage engagement propose", "divorce separate separation", "born birth", "graduate graduation", "retire retirement",
    "go fly visit travel arrive land", "see meet visit", "call phone ring text message", "break fracture", "operate operation surgery")
#: "How long have I had ...": how it began and how it ended.
_HELD = {
    "had": ("get start", "sell die give steal lose return rehome"), "owned": ("get", "sell give steal lose"),
    "known": ("meet know", ""), "lived": ("move live", "leave"), "worked": ("start work", "leave retire"), "been": ("start", "leave retire"),
    "married": ("marry", "divorce separate"), "engaged": ("engage", "marry separate"), "retired": ("retire", "")}
#: Words that name no one thing: the doing alone, or the home a move is always of.
_SMALL = study.STOP | frozenset(
    "first last new old own actually finally ever just up off out into onto down back over away get got go went have had been did was were do does with at in "
    "to of on for from then again long ago since still today together here there task tasks have having his her their".split())
#: What may follow a thing's name and leave it the thing: "walked the dog twice", never "the dog walker" or "the wedding photos".
_AFTER = _SMALL | frozenset("around round after along past near next twice before during until till while because without tonight yesterday tomorrow this that".split())
_HOME = frozenset("house home flat place apartment houses".split())
_OCCASIONS = frozenset("wedding funeral surgery operation interview graduation party honeymoon move holiday birthday baby exam race concert".split())
#: Asked of the notebook itself, or of what an answer just named: other readers' questions.
_NOT_LIFE = lazy_compile(
    r"\b(?:it|this|that|these|those|one|ones|you|note|notes|notebook|reminder|board|map|document|file|chat|diagram|write|wrote|written|writing|mention\w*|make|"
    r"made|creat\w+|edit(?:s|ed|ing)?|updat\w+|back(?:ed)? ?up|backup|sav\w+|add|added|come up|came up|happen\w*|"
    r"fastest|slowest|longest|shortest|highest|lowest|best|worst|most|least)\b|\d", re.I)
#: A sentence that puts another right, or speaks of a thing as past: shown beside the note it speaks of.
_TURN = lazy_compile(
    r"\b(?:actually|correction|wrong|mis(?:took|taken?|read|remember\w*|dated|typed)|mistakes?|turn(?:s|ed) out|kidding|joke|meant|wasn't|didn't|"
    r"took\b.{1,40}\bback|(?:weeks?|months?|years?|days?) ago)\b", re.I)
_LASTED = lazy_compile(
    r"\b(?:have|has|had|'ve)\b.*\b(?:since|for \w+ (?:days?|weeks?|months?|years?))\b|\bin a row\b|\b(?:day|week|month) \w+ of\b", re.I)
#: Said of a doing not done, or not yet, in its own clause. It only orders the notes: each is shown in its own words.
_NOT_DONE = lazy_compile(
    r"\b(?:not|never|no|nobody|cannot|dream(?:t|ed|ing)?|imagin\w+|pretend\w*|\w+n't|nearly|almost|forgot|missed|cancell?ed|thinking (?:of|about)|next (?:week|month|year)|if|hop(?:e|ing)|must|need\w*|should|would|could|will(?! \w+ed\b)|might|want\w*|plan(?:s|ned|ning)?|tomorrow|yet"
    r"|(?:have|has|time|got|remember) to)\b|\?", re.I)
#: A sum of doings ("Ran twice", in a week's review) is not the day of one, unless it says so.
_TALLY = lazy_compile(r"\b(?:twice|times)\b", re.I)
_CLAUSE = lazy_compile(r"[,;:]\s|\s(?:but|and|then)\s")
_IS_MY = lazy_compile(
    r"\b(?P<name>[A-Z][\w'-]{1,24}) (?:is|was) (?:my|our) (?:\w+ ){0,2}?(?P<kind>[a-z]{2,20})\b(?=[^\w ]| \w+ (?:is|was)|$| and| who| an? )")
_DAY = "|".join((*WEEKDAYS, *MONTHS))
_STATED = lazy_compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)? (?:{'|'.join(MONTHS)})\b", re.I)
_MOVED_THERE = lazy_compile(
    r"\b(?:our|the|my) mov(?:e|ing)\b|"
    rf"\bmov(?:ed?|ing) (?:(?:back |over )?(?:in|out|into|to) (?!(?:the )?(?:{_DAY}|\d)\w)|again\b)|\bwe moved(?=[,.;!?]|$)", re.I)
_SOMEBODY = frozenset(("he she they his her their you mum mom dad sister brother son daughter friend friends neighbour neighbours door parents who "
                       "cousin aunt uncle gran nan grandma grandpa boss colleague flatmate").split())
_BETWEEN = {*"have has had just got then also all both today yesterday now already we i morning afternoon evening".split(), *map(str.lower, WEEKDAYS)}
_WHOSE = lazy_compile(r"'s$|^(?:his|her|their|your)$", re.I)
#: An apostrophe that owns nothing: "today's dog walk", "here's the van".
_NO_OWNER = frozenset("today's yesterday's tonight's it's that's here's there's let's what's".split())
#: With no thing named a state is told by what says it in so many words: "Started the washing machine and left for
#: work" starts no job and ends no home, and "Booked the venue for the wedding" is no wedding.
_ITSELF = {
    "married": lazy_compile(r"\b(?:got married|been married|married (?:today|yesterday|this|last|in|on|to|at|for|since)|our wedding (?:day|was)|wedding day|the wedding was (?:today|yesterday)|wed (?:today|yesterday)|(?:our|my) (?:wedding )?anniversary|years? married)\b", re.I),
    "engaged": lazy_compile(r"\b(?:got engaged|engaged (?:today|yesterday|this|last|to|since)|proposed)\b", re.I),
    "worked": lazy_compile(
        r"\b(?:(?:started|beg[au]n|joined) (?:(?:at|my|the|a|new) )*(?:job|work(?:ing)?(?! (?:on|out|through|from)\b))|first day (?:at|in|as|of work)|started (?:at|as) (?!\d|the (?:top|bottom|end)\b))\b", re.I)}
_ENDED = {
    "married": lazy_compile(r"\b(?:divorc\w+|(?:we|i)(?:'ve| have)? separated(?! the)\b)", re.I),
    "engaged": lazy_compile(r"\b(?:broke up|(?:we|i) got married)\b", re.I),
    "worked": lazy_compile(r"\b(?:left (?:my |the )?job|resigned|retired|last (?:day|shift) at)\b", re.I)}
#: "Got annoyed about the printer", "the printer got jammed", "started the washing machine": it was had already.
_HAD_ALREADY = lazy_compile(
    r"\b(?:got|gets?|getting) (?!(?:delivered|installed|adopted|fitted|home with|back with)\b)(?:\w+ed\b(?! (?:a|an|the|our|my|some|\d))|(?:\w+ )?(?:about|at|with|by|of|for|on|to)\b)"
    r"|\bstart(?:s|ed|ing)? (?:the|my|our) (?!(?:new|job|role|course)\b)", re.I)
#: The most notes read word by word: a dog walked daily for years is counted, not read whole.
_READ = 300


@dataclass(frozen=True)
class Ask:
    """A question of a doing (`acts`) and what it was done to (`thing`), as word keys. `ends`: what the thing's story ends by."""

    acts: frozenset[str]
    thing: tuple[str, ...]
    ends: frozenset[str] = frozenset()
    mine: bool = False  #: the person's own doing, so "Beth moved house" does not answer it
    last: bool = False
    began: bool = False
    whose: bool = True  #: "the wedding" may be anybody's; "my wedding" and "Gran" are one person's
    typed: tuple[str, ...] = ()  #: the question's own words, which a note may spell as they do
    who: tuple[str, ...] = ()  #: somebody asked about ("my dad break his wrist"): my own wrist is no part of it
    counted: bool = False  #: "how many days since the exam": a day the note states is counted by the calculator
    state: str = ""  #: "married", "worked": what `ends` is the end of, with no thing named
    so_long: bool = False  #: "how long have I been married": told by the state's own words (`_ITSELF`)
    unit: str = ""  #: "how many months": what the count is asked in


def _plain(text: str) -> str:
    """Without accents: "José" is found by "jose"."""
    return text if text.isascii() else "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


@text_memo.lru(8192)  # a notebook says the same words over and over
def _key(word: str) -> str:
    """The one form a word is matched on: "retired", "retiring" and "retire" are one."""
    low = _plain(word).lower().removesuffix("'s")
    return promises_read._stem(variants.canonical(promises_deeds.plain(low))).removesuffix("e")  # noqa: SLF001


def _family(words: str) -> frozenset[str]:
    keys = {_key(w) for w in words.split()}
    return frozenset(keys.union(*(same for group in _SAME if (same := {_key(w) for w in group.split()}) & keys)))


#: A thing's own nouns ("the wedding", "Gran's death") are what is asked of, not a doing.
_DOINGS = {_key(w) for group in _SAME for w in group.split()} - {_key(w) for w in "wedding anniversary death birth surgery operation graduation".split()}
_STATES = frozenset("married engaged divorced separated born".split())
#: Doings by which a thing comes to be one's own.
_CHANGES_HANDS = _family("get") | _family("inherit take keep foster")
#: Doings that say too little with nothing after them: "when did we meet", "when did I start".
_VAGUE = _family("have do be make take put set see start finish leave go get come give")


_ANY_AS_VERB = lazy_compile("|".join(pattern.pattern for pattern, _, _ in _AS_VERB), re.I)


def _words(text: str) -> list[str]:
    text = text.replace("’", "'")
    for pattern, verb, _ in _AS_VERB if _ANY_AS_VERB.search(text) else ():
        text = pattern.sub(verb, text)
    return _WORD.findall(text)


_SINCE_WHEN = lazy_compile(r"^(?P<lead>.{0,60}?)\bsince when (?:have|'ve) (?P<who>i|we) (?=(?:had|owned|known|lived|worked|been(?! (?:writing|noting|keeping)\b))\b)", re.I)


def as_how_long(question: str) -> str:
    """"Since when have I had a job" is "how long have I had a job", to every reader."""
    return _SINCE_WHEN.sub(r"\g<lead>how long have \g<who> ", question)


_COUNTED_IN = lazy_compile(r"\bhow many (days|weeks|months|years)\b", re.I)
_HABIT = lazy_compile(rf"^{_TOLD}?{_LONG}? ?(?:how long )?have (?:i|we) been (?P<doing>\w+ing)\b", re.I)


def habit(question: str) -> Ask | None:
    """"How long have I been running": no date to tell, but a note may say it has not begun."""
    found = _HABIT.match(_LEAD.sub("", " ".join(str(question or "").split())))
    return Ask(frozenset(), (_key(found["doing"]),), mine=True) if found else None


def _asked(question: str) -> tuple[re.Match[str] | None, str]:
    """The question taken apart, and as typed."""
    plain = " ".join(str(question or "").replace("’", "'").split())
    text = _LOOSELY.sub(r"\1", _LEAD.sub("", re.sub(r"^((?:\w+,? )?when)'d\b", r"\1 did", re.sub(r"^since when", "how long", plain, flags=re.I), flags=re.I)).rstrip(" ?.!"))
    return _WHEN.match(_LAST_TIME.sub(r"\g<told>when did \g<did> \g<which>", text)) if len(text) < 200 else None, plain


def _only_told(asked: re.Match[str], words: list[str], plain: str) -> bool:
    """"When we moved house the van broke" is told, not asked, and "when I get paid" is to come."""
    if not asked["did"] or asked["aux"]:
        return False
    return not any(_past(w) for w in words) or bool(asked["bare"]) and not (asked["told"] or asked["it"] or "?" in plain)


def _said(asked: re.Match[str]) -> str:
    """What is asked of. "This cough" is a thing; "this" alone is what was just said."""
    return re.sub(r"^(?:this|that|these|those) (?=\w+ \w)" if asked["did"] else r"^this (?=\w)", "", (asked["did"] or asked["since"] or asked["what"]).lower())


def read(question: str) -> Ask | None:
    """What `question` asks the day or the length of, or None: another reader's question."""
    asked, plain = _asked(question)
    said = _said(asked) if asked else ""
    if asked is None or _NOT_LIFE.search(said):
        return None
    words = _words(said)
    if asked["have"]:
        ask = _held(asked["have"].lower(), words)
    else:
        if _only_told(asked, words, plain):
            return None
        ask = _done(words, (asked["aux"] or "").lower())
        ask = ask and replace(ask, last="last" in words, began=_key("start") in ask.acts or "first" in words,
                              counted=bool(asked["since"]) and said.startswith(("the ", "my ", "our ")))
    counted_in = _COUNTED_IN.search(plain)
    return ask and replace(_of_whom(ask, words), unit=counted_in[1].lower() if counted_in else "")


_ARTICLES = (["the"], ["a"], ["an"])


def _of_whom(ask: Ask, words: list[str]) -> Ask:
    """The question's words kept, and whose the thing is."""
    head = next((i for i, w in enumerate(words) if _key(w) in ask.thing), 0)
    return replace(ask, typed=tuple(words), whose=words[head - 1:head] not in _ARTICLES, who=_who(ask, words))


def alone(asked: str, widened: str) -> str:
    """The question to read: as typed, unless "her" or "they" needs the turn before, which `widened` carries
    ("when did we move house about the dog" is that turn put where it does not belong)."""
    return asked if asked and not _POINTS.search(asked) and read(asked) else widened


def _done(words: list[str], aux: str = "") -> Ask | None:
    """"We moved house", "the dog died", "my surgery"."""
    mine = words[:1] in (["i"], ["we"])
    at = _verb_at(words, mine and aux not in ("was", "were"))
    if at is None and aux == "did":  # "the tomatoes ripen"
        at = next((i for i in range(len(words) - 1, 0, -1) if words[i] not in _SMALL), None)
    if at is None:
        return _made(frozenset(), words) if mine or _is_named(words) else None
    #: "Have a haircut" says no more than "a haircut", and "go to a wedding" than "a wedding".
    acts = frozenset() if _only_been(words[at], words) else _family(words[at] + (" born" if "baby" in words else ""))
    ask = _made(acts, words[:at] + words[at + 1:])
    return ask and _ending(ask, mine)


def _ending(ask: Ask, mine: bool) -> Ask:
    """What the thing's story ends by, from the doing that began it."""
    state, ends = next(((state, ended) for state, (began, ended) in _HELD.items() if _family(began.split()[0]) & ask.acts), ("", ""))
    return replace(ask, ends=_family(ends), mine=mine, state="" if ask.thing else state)


def _who(ask: Ask, words: list[str]) -> tuple[str, ...]:
    """The people or owners the question names beside the thing: "my dad" before the verb, "my sister's" anywhere. "The
    kitchen tap" is one thing."""
    at = 0 if words[:1] in (["i"], ["we"], *_ARTICLES) else next((i for i, w in enumerate(words) if _key(w) in ask.acts or w in ("have", "had")), 0)
    #: The doer's own word, not what describes them: "my little brother" is a brother.
    doer = [w for w in words[:at] if w not in _SMALL and not w.endswith("ly")][-1:]
    named = (_key(w) for w in (*doer, *(w for w in words if w.endswith("'s"))))
    return tuple(dict.fromkeys(k for k in named if k in ask.thing[:-1]))


def _is_named(words: list[str]) -> bool:
    return bool({"my", "our"} & {*words} or _OCCASIONS & {*words}) or any(w.endswith("'s") for w in words)


def _only_been(verb: str, words: list[str]) -> bool:
    if verb in ("have", "had"):
        return "baby" not in words
    return _key("go") in _family(verb) and bool(_OCCASIONS & {*words})


def _verb_at(words: list[str], mine: bool) -> int | None:
    """Where the doing stands. "Got engaged", "had surgery", "get rid": what follows says it better than the first verb."""
    found = [i for i, w in enumerate(words) if i and (factgraph.is_verb(promises_deeds.plain(w)) or _key(w) in _DOINGS)]  # noqa: SLF001
    if mine:
        first = next((i for i, w in enumerate(words) if i and w not in _SMALL and not w.endswith("ly")), 0)
        found = sorted({*found, first} - {0})
    return next((i for i in found if words[i] in _STATES), found[0] if found else None)


def _of_home(verb: str, still: bool, what: list[str]) -> bool:
    return (still or verb == "lived") and bool({"here", *_HOME} & {*what})


def _held(verb: str, what: list[str]) -> Ask | None:
    state = next(filter(_HELD.__contains__, what), "") if verb == "been" else ""
    still = verb == "been" and not state
    if still and any(w.endswith("ing") for w in what):
        return None  # "been learning Spanish": a habit, not a thing one has
    home = _of_home(verb, still, what)
    began_in = "lived" if home else state or {"worked": verb}.get(verb, "")
    began, ended = _HELD[began_in or verb]
    ask = _made(_family(began), [w for w in what if w != state])
    if not (ask and (ask.thing or began_in)):
        return None
    #: A home is told by a move (`_names_it`), the other states only by what says them.
    itself = {(False, ()): began_in}.get((home, ask.thing), "")
    return replace(ask, ends=_family(ended), mine=True, state=itself, so_long=bool(itself))


def _made(acts: frozenset[str], words: list[str]) -> Ask | None:
    homes = _HOME if _key("move") in acts else frozenset()
    thing = tuple(dict.fromkeys(_key(w) for w in words if w not in _SMALL and w not in homes and w not in _STATES))
    return Ask(acts, thing) if (thing or acts - _VAGUE) and len(thing) < 5 else None


def probes(ask: Ask) -> tuple[str, ...]:
    """The letters a note must hold one of to be worth reading: the thing's name as typed and in its other spellings, or
    each form of a doing with none."""
    keys = ask.thing[-1:] or sorted(ask.acts | ask.ends)
    #: An irregular past has none of its verb's letters: "Ran" is read for "running".
    forms = [form for form, lemma in promises_deeds.PAST.items() if _key(lemma) in keys]
    forms += [form for w in ask.typed if _key(w) in keys for form in (w.removesuffix("'s"), *variants.forms(w))]
    forms += [word for _, verb, search in _AS_VERB if _key(verb) in keys for word in search]
    for key in keys:
        #: "marry" and "married" both open with "marr", "knife" and "knives" with "kni".
        forms.append(key[:-1] if key.endswith(("y", "f")) and len(key) > 3 else key)
    return tuple(dict.fromkeys(forms))


#: "Ran", "came" and "became" tell of it; these are as often a plan or a noun.
_EITHER = frozenset("run come become".split())


def _past(word: str) -> bool:
    """Whether a word tells of a doing as done: "ran", "moved", "cut". "Saturday long run" does not."""
    return word.lower() not in _EITHER and (word.lower() in promises_deeds.PAST or promises_deeds.plain(word) != word.lower())


#: A box ticked is a thing done and finished.
_TICKED = (frozenset(), _family("finish do"))


#: What follows "gave me", up to the word that puts it somewhere else: "a lesson on the guitar" is a lesson.
_GAVE = lazy_compile(r"\b(?:gave|given|left) (?:me|us) (?=(?P<what>(?:(?!(?:on|about|of|in|for|to|with|from|at|by|and)\b)[\w'’-]+ ?){1,5}))", re.I)


def _as_got(ask: Ask, sentence: str) -> str:
    """"Priya gave me an orchid" is how I got it; "gave me a lift in the car" gave me no car."""
    given = _GAVE.search(sentence)
    if not (given and ask.thing and any(_key(w) == ask.thing[-1] and not w.endswith(("'s", "’s")) for w in given["what"].split())):
        return sentence
    return f"{sentence[:given.start()]}I got {sentence[given.end():]}"


def _fit(ask: Ask, sentence: str, box: str = "") -> tuple[int, int] | None:
    """How surely one sentence tells of it (`TELLS` to `NAMED`) and its turn (`Told.turn`), or None when it does not name
    the thing. `box`: "x" for a to-do ticked, " " for one that is not."""
    sentence = _as_got(ask, sentence)
    words = _words(sentence)
    held = {*map(_key, words)} | _TICKED[box.lower() == "x"]
    named = _names_it(ask, sentence, words, held)
    ended = 2 if _ends_it(ask, sentence, held, named) else 0
    if not (named or ended):
        return None
    turn = ended or int(_TURN.search(sentence) is not None)
    if _LASTED.search(sentence) and (ask.ends or ask.began):
        return TELLS, turn
    if held.issuperset(ask.thing) and not (ask.acts and ask.acts.isdisjoint(held)):
        return _level(ask, sentence, words, box.lower()), turn
    return NEAR if ended or _comes_near(ask, sentence, words, held) else NAMED, turn


def _ends_it(ask: Ask, sentence: str, held: set[str], named: bool) -> bool:
    """Whether the sentence ends the thing's story; with no thing named, only in the state's own words."""
    if ask.thing:
        return named and bool(ask.ends & held)
    return ask.state in _ENDED and _ENDED[ask.state].search(sentence) is not None


def _thing_keys(ask: Ask, words: list[str]) -> set[str]:
    """The keys of the words that can name the thing: "Mum rang" is no ring, a past form names a verb unless typed."""
    return {_key(w) for w in words if w.lower() in ask.typed or promises_deeds.PAST.get(w.lower(), w.lower()) == w.lower()}


def only_a_verb(question: str, texts: list[str]) -> str:
    """The thing asked about where `texts` have it only as a verb's past ("Mum rang" for "when did I lose my ring"), else ""."""
    ask = read(question)
    if ask is None or not ask.thing:
        return ""
    words = [_words(t[:40_000]) for t in texts]
    held = any(ask.thing[-1] in {_key(w) for w in ws} for ws in words)
    return ask.typed[-1] if held and not any(ask.thing[-1] in _thing_keys(ask, ws) for ws in words) else ""


def _names_it(ask: Ask, sentence: str, words: list[str], held: set[str]) -> bool:
    if ask.thing:
        return ask.thing[-1] in _thing_keys(ask, words) and not _is_anothers_own(ask, sentence)
    if ask.so_long and ask.state in _ITSELF:
        return _ITSELF[ask.state].search(sentence) is not None
    #: "We moved the piano" is no move of ours.
    moved = _key("move") not in ask.acts or _HOME & {w.lower() for w in words} or _MOVED_THERE.search(sentence)
    return bool(ask.acts & held and moved)


def _comes_near(ask: Ask, sentence: str, words: list[str], held: set[str]) -> bool:
    """Whether a sentence without all that was asked still bears on it: the doing alone, or that it was not done."""
    if ask.acts & held or ask.last and _NOT_DONE.search(sentence):
        return True
    return ask.began and held.issuperset(ask.thing) and any(_past(w) and _key(w) == ask.thing[-1] for w in words)


def _was_had(ask: Ask, clause: str) -> bool:
    return bool(ask.thing) and _key("get") in ask.acts and _HAD_ALREADY.search(clause) is not None


#: "Got a quote for the boiler" got a quote: what follows one of these is no longer what was got.
_PUTS_ELSEWHERE = frozenset("for about of from on with at to in into by".split())
#: "A pair of skis" and "the keys to the house" are the skis and the house.
_STILL_THE_THING = frozenset((("pair", "of"), ("set", "of"), ("couple", "of"), ("hold", "of"), ("delivery", "of"), ("keys", "to"), ("key", "to"), ("home", "with"), ("back", "with")))
#: "Got the kettle descaled": something done to what was had, unless it is how it arrived.
_ARRIVED = frozenset("delivered installed adopted fitted named called used".split())


def _got_something_else(ask: Ask, clause: str) -> bool:
    """Whether every "got" or "bought" of the clause takes something other than the thing."""
    if not (ask.thing and _key("get") in ask.acts):
        return False
    words = _words(clause)
    keys = [*map(_key, words)]
    getting = [i for i, k in enumerate(keys) if k in _family("get") and k != ask.thing[-1]]
    #: "The sofa we got" names it first.
    if not getting or ask.thing[-1] in keys[: getting[0]]:
        return False
    return not any(_takes(ask, words, i) for i in getting)


def _takes(ask: Ask, words: list[str], verb: int) -> bool:
    before = words[verb].lower()
    for i in range(verb + 1, len(words)):
        low = words[i].lower()
        if low in _PUTS_ELSEWHERE and (before, low) not in _STILL_THE_THING:
            return False
        if _key(low) == ask.thing[-1]:
            after = words[i + 1].lower() if i + 1 < len(words) else ""
            return not (after.endswith("ed") and after not in _ARRIVED)
        before = low
    return False


def _not_done(ask: Ask, clause: str, box: str) -> bool:
    """A box not ticked, or a word of a thing not done that the question did not say itself."""
    return box == " " or any(_key(m[0]) not in ask.acts and m[0].lower() not in ask.typed for m in _NOT_DONE.finditer(clause))


def _level(ask: Ask, sentence: str, words: list[str], box: str) -> int:
    """How surely a sentence that has the thing and the doing tells of it."""
    clause = next((c for c in _CLAUSE.split(sentence) if {_key(w) for w in _words(c)} & (ask.acts or {*ask.thing})), sentence)
    if _anothers(ask, words, _words(clause)):
        return NEAR
    if _was_had(ask, clause) or _got_something_else(ask, clause):
        return NEAR
    if _part_of(ask, sentence):
        return HALF if ask.acts and ask.thing else NEAR
    if _not_done(ask, clause, box):
        return NEAR
    return TELLS if box == "x" or _as_done(ask, sentence, words, clause) else HALF


def _as_done(ask: Ask, sentence: str, words: list[str], clause: str) -> bool:
    if not ask.acts:
        #: "Dentist on 9 January" has the thing and a day named for it: no telling that it was.
        return not _STATED.search(sentence)
    said = [w for w in words if _key(w) in ask.acts]
    if ON_THE_DAY.search(clause):
        return any(_past(w) or w.lower() in _EITHER for w in said)
    return any(map(_past, said)) and not _TALLY.search(clause)


#: "We got a dog three days ago": a count of days is when, no other thing's name.
_SPAN = lazy_compile(rf"\b(?:\d+|{'|'.join(realise.NUMBERS[2:])}|a|one|few|couple of|several) (?=(?:days?|weeks?|months?|years?)\b)", re.I)


def _part_of(ask: Ask, sentence: str) -> bool:
    """Whether the thing's name only opens another's: "the wedding photos", "house plants", "the dog walker"."""
    pairs = [(m[1], m[2]) for m in re.finditer(r"(?=\b([\w']+) ([\w']+))", _SPAN.sub("this ", sentence))
             if _key(m[1]) in (ask.thing[-1:] or ask.acts) and (ask.thing or not _past(m[1]))]
    mine = {*ask.thing, *ask.acts}
    return any(not (after.lower() in _AFTER or after.lower() in _BETWEEN or _key(after) in mine or _past(after) or after.endswith("ly") or not after.islower()
                    or before.endswith("'s")) for before, after in pairs[:1])


def _opens_on_somebody(clause: list[str]) -> bool:
    return any(w in _SOMEBODY for w in [w.lower() for w in clause[:3] if w.lower() not in ("my", "our", "the")][:1])


def _anothers(ask: Ask, words: list[str], clause: list[str]) -> bool:
    """Whether the doing or the thing is said to be somebody else's: "Beth moved house", "Ollie's mum", "Femi's boss quit"."""
    if _is_owned(ask, words):
        return True
    keys = [*map(_key, clause)]
    at = [keys.index(k) for k in ask.acts if k in keys]
    before = {*map(str.lower, clause[:min(at, default=0)])}
    if not ask.mine or before & {"i", "we", "i've", "we've"}:
        return False
    if not at:  # "My mum had surgery": no doing to stand before, so whoever the sentence opens on
        return _opens_on_somebody(clause)
    #: "The lab ran over" is no run of ours.
    if before & _SOMEBODY or not ask.thing and len(before) > 1 and clause[0].lower() == "the":
        return True
    #: "Quit smoking", "Finished painting": the word that opens on an "-ing" doing is a verb, whatever its capital.
    opener = len(before) == 1 and clause[at[0]].lower().endswith("ing") and _past(clause[0])
    return not opener and _named_before(clause[:len(before)])


def _named_before(before: list[str]) -> bool:
    """Whether the word that does it is a name: "Beth moved house"."""
    named = [w for w in before if w.lower() not in _BETWEEN | {"our", "my"} and not w.endswith("ly")][-1:]
    return any(w[:1].isupper() and w.lower() not in _SMALL for w in named)


#: "The Smiths' dog": the owner's apostrophe stands after the s.
_PLURAL_OWN = lazy_compile(r"(?<=s)['’](?!\w)")
#: A word that ends the thing's own phrase: what stands before it owns something else, or nothing.
_PHRASE_ENDS = frozenset("a an the and or but with to of for from in on at my our".split())


def _owner_at(words: list[str], at: int) -> int | None:
    """Where the thing's owner stands, past its describing words: "Sam's poor old dog"."""
    for i in range(at - 1, max(at - 4, -1), -1):
        low = words[i].lower()
        if _WHOSE.search(words[i]) and low not in _NO_OWNER:
            return i
        if low in _PHRASE_ENDS:
            break
    return None


def _came_to_me(ask: Ask, before: list[str]) -> bool:
    """Whether what stands before an owner says it came to me or left me: "We got Nan's dog", "Sold Sam's car"."""
    at = next((i for i, w in enumerate(before) if _key(w) in _CHANGES_HANDS | ask.ends), None)
    if at is None:
        return False
    lead = {w.lower() for w in before[:at]}
    return bool(lead & {"i", "we", "i've", "we've"}) or all(w in _BETWEEN or w.endswith("ly") for w in lead)


def _is_anothers_own(ask: Ask, sentence: str) -> bool:
    """Whether a thing I have had is only spoken of as somebody else's: "Sam's old dog died" is no end of my dog."""
    if not (ask.mine and ask.ends):
        return False
    words = _words(_PLURAL_OWN.sub("'s", sentence))
    if {"ours", "mine"} & {w.lower() for w in words}:
        return False
    owners = [_owner_at(words, i) for i, w in enumerate(words) if _key(w) == ask.thing[-1]]
    return bool(owners) and all(at is not None and not _came_to_me(ask, words[:at]) for at in owners)


def _is_owned(ask: Ask, words: list[str]) -> bool:
    """Whether the thing is somebody's ("Ollie's mum"), or something else is the thing's ("Femi's boss")."""
    keys = [_key(w) for w in words]
    at = next((i for i, k in enumerate(keys) if k in ask.thing[:1]), None)
    if at is None:
        return False
    if ask.whose and at and _WHOSE.search(words[at - 1]) and not (ask.ends and _came_to_me(ask, words[:at - 1])):
        return True
    owned = words[at + 1:at + 3] if words[at].endswith("'s") else []
    if not owned or owned[0].lower() in _SMALL or _key(owned[0]) in ask.acts:
        return False
    return not {_key(w) for w in owned} & {*ask.thing} - {keys[at]}


def never_told(ask: Ask, rows: list[dict]) -> tuple[Told, bool] | None:
    """The note to show when every word `rows` have on it is of a thing not done, or of somebody else's ("My brother got
    married" is no wedding of mine), and whether it is all somebody else's. None when a note may tell of it."""
    of_it = {*(ask.thing[-1:] or ask.acts)}
    said = []
    for row in rows:
        lines = list(sentences(str(row["content"] or "")))
        said += [(row, lines, i) for i, (_, _, s, _) in enumerate(lines) if of_it & (_thing_keys(ask, _words(s)) if ask.thing else {*map(_key, _words(s))})]
    why = [_why_untold(ask, of_it, lines[i][2], lines[i][3]) for _, lines, i in said]
    if not (why and all(map(any, why))):
        return None
    row, lines, i = said[0]
    return as_told(row, lines, i, NEAR), all(other for other, _ in why) and not all(unmade for _, unmade in why)


def _why_untold(ask: Ask, of_it: set[str], sentence: str, box: str) -> tuple[bool, bool]:
    """Whether a sentence speaks of somebody else's, and whether of a thing not done."""
    clause = next((c for c in _CLAUSE.split(sentence) if of_it & {*map(_key, _words(c))}), sentence)
    words = _words(sentence)
    #: "Mum gave me her watch" has me in it, whoever opens it.
    other = ask.mine and _anothers(ask, words, words) and not {w.lower() for w in words} & {"i", "we", "me", "us"}
    return other, _not_done(ask, clause, box.lower())


def _speaks_of(ask: Ask, text: str) -> bool:
    """Whether every person asked about is in `text`."""
    return {*ask.who} <= {*map(_key, _words(text[:40_000]))}


def _theirs(ask: Ask, content: str, lines: list[tuple[int, bool, str, str]]) -> Container[int]:
    """The sentences that can speak of the person asked about: of somebody else's doing, one that neither names them nor
    points ("she") is mine or anybody's, unless the note is headed by their name."""
    every = range(len(lines))
    if not ask.who:
        return every
    if not _speaks_of(ask, content):
        return ()
    if lines and lines[0][1] and _speaks_of(ask, lines[0][2]):
        return every
    return {i for i, (_, _, s, _) in enumerate(lines) if _POINTS.search(s) or _speaks_of(ask, s)}


def told(ask: Ask, note: dict) -> Told | None:
    """The note's best words on it, or None."""
    lines = list(sentences(str(note["content"] or "")))
    #: A log's first dated line ("Running log", then "3 October: 5 km") is where "when did I start running" begins.
    log = ask.began and bool(lines) and lines[0][1] and _fit(ask, lines[0][2]) is not None
    theirs = _theirs(ask, str(note["content"] or ""), lines)
    ranked = [(*fit, ON_THE_DAY.search(s) is not None, not heading, -i) for i, (_, heading, s, box) in enumerate(lines)
              if i in theirs and (fit := (TELLS, 0) if log and _STATED.match(s) else _fit(ask, s, box))]
    if not ranked:
        return None
    level, turn, _, _, back = max(ranked)
    return as_told(note, lines, -back, level, turn)


def could_tell(ask: Ask, notes: list[dict]) -> bool:
    """Whether any note could tell of it as done, by its doing's words alone: no "called" or "rang" anywhere, and no
    "call" is one. A doing with an end, a beginning or none is left to the reading."""
    if not ask.acts or ask.ends or ask.began:
        return True
    doing = re.compile(rf"\b(?:{'|'.join(map(re.escape, probes(replace(ask, thing=()))))})[\w']*", re.I)
    return any("[x]" in text or "[X]" in text or any(_past(w) or ON_THE_DAY.search(text) for w in doing.findall(text))
               for text in (str(n["content"] or "") for n in notes))


def also_called(ask: Ask, notes: list[dict]) -> list[Ask]:
    """The same question of the thing's other name, where a note gives it: "Biscuit is my dog"."""
    if len(ask.thing) != 1:
        return []
    pairs = {(_key(m["name"]), _key(m["kind"])) for n in notes for m in _IS_MY.finditer(str(n["content"] or "")[:40_000])}
    return [replace(ask, thing=(other,)) for pair in sorted(pairs) for own, other in (pair, pair[::-1]) if own == ask.thing[0]][:2]


def subject(ask: Ask, question: str) -> str:
    """What a follow-on's "it" is about, in the question's own words."""
    return " ".join(w for w in _WORD.findall(question) if _key(w) in (ask.thing or ask.acts))


def _to_read(ask: Ask, notes: list[dict]) -> tuple[list[dict], int]:
    """The notes worth reading word by word, those with the doing first, and how many more only hold the name."""
    named = re.compile(rf"\b(?:{'|'.join(map(re.escape, map(_plain, probes(ask))))})", re.I)
    notes = sorted((n for n in notes if named.search(_plain(str(n["content"] or "")))), key=lambda n: (n["created_at"], n["id"]))
    if len(notes) <= _READ:
        return notes, 0
    doing = re.compile(rf"\b(?:{'|'.join(map(re.escape, probes(replace(ask, thing=()))))})", re.I)
    acted = [n for n in notes if doing.search(n["content"])] if ask.acts or ask.ends else notes
    kept = acted[-_READ:] if ask.last else [*acted[:_READ // 2], *acted[_READ // 2:][-_READ // 2:]]
    return kept or notes[-_READ:], len(notes) - len(kept or notes[-_READ:])


def _since_it_ended(ask: Ask, found: list[Told]) -> list[Told]:
    """A bike given away and another bought: the one still had is the one spoken of."""
    ended = max((t.day for t in found if t.turn == 2), default=None) if ask.ends and not ask.last else None
    after = [t for t in found if ended and t.day > ended and t.level == TELLS and t.turn != 2]
    return after or found


def answer(asks: list[Ask], notes: list[dict], now: datetime) -> tuple[str, list[dict]] | None:
    """The words of the answer and the rows it cites, or None when no note names the thing. No words: the calculator's to answer."""
    ask, today = asks[0], now.date()
    rows, unread = _to_read(ask, notes) if len(asks) == 1 else (notes[-_READ:], 0)
    best = (max((t for a in asks if (t := told(a, n))), key=lambda t: t.level, default=None) for n in rows)
    found = sorted((t for t in best if t), key=lambda t: (t.day, t.note["id"]))
    if not found:
        return None
    if all(t.words.startswith("☐") for t in found):
        return still_open(found[-1], today)
    story, beside = chosen(_since_it_ended(ask, found), ask.last)
    if ask.counted and len(story) == 1 and _STATED.search(story[0].title + " " + story[0].words):
        return "", []
    return say(story, beside, len(found) + unread - len(story) - len(beside), today, says=max(t.level for t in story) >= HALF, first=ask.began, unit=ask.unit,
               doubted=_NOT_DONE.search if ask.last else None)
