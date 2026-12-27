"""What a later sentence says of a plan: OFF, MOVED, BACK ON, or UNSURE, and of nothing else.

Each of the first three hides or restores a day, so it is only read off a sentence made of words this module knows:
a subject, what happened to it, and when. A word it does not know is taken to be part of the thing's name, and whoever
pairs the sentence with a plan (`ai/moved_on.py`) holds the plan unless every such word is the plan's own. Everything
else that names a thing with a word of moving or cancelling is UNSURE: shown beside the plan, never taking it.

`asserted` is the other, looser question (denied, wished, supposed) that a sum paid back and a colour ask."""

from __future__ import annotations

import re
from dataclasses import dataclass

from tessellate.core.calendar_words import MONTHS_LOWER, WEEKDAYS_LOWER
from tessellate.ai import study
from tessellate.core import text_memo

#: A clause ends at these; a denial or a "might" belongs to its own clause.
_BREAK = re.compile(r"[,;:()]|\s[-\u2013\u2014]\s|\b(?:but|so|because|since|though|although|and)\b", re.I)
_FILLER = r"(?:\s+(?:been|be|being|yet|actually|going|gonna|to|get|getting|got|ever|definitely|now|on|back|due|being))*"
_NOT = re.compile(rf"(?:\b(?:not|never|cannot|no)\b|n't\b){_FILLER}\s*$", re.I)
_NOBODY = re.compile(r"^\W*(?:no|none|nothing|nobody)\b(?! longer)", re.I)
_UNSURE = re.compile(
    r"\b(?:might|maybe|perhaps|could|would|should|hopefully|possibly|probably|likely|apparently|supposedly|seems?|can|may (?:be|have|not|get|well|end)"
    r"|i (?:think|reckon|guess|bet|suspect)|think(?:ing)? (?:of|about)|consider(?:ing)?|wish(?:es|ed)?|want(?:s|ed)?|'d (?:like|love)|hop(?:e|es|ed|ing)"
    r"|ask(?:s|ed|ing)?|suggest\w*|propos\w*|request\w*|worried|afraid|tempted|need(?:s|ed)? to|let's|don't let|do not let|please (?:don't|do not)"
    #: A rule, a habit or another time says nothing of this one.
    r"|often|sometimes|usually|always|whenever|every time|used to|last (?:year|week|month|term|time|season|summer|winter|spring|autumn)|\d+ (?:weeks|months|years) ago"
    r"|(?:cancell?ed|off|moved) (?:\w+ )?when)\b|(?<![\d] )\bmay\b(?= (?:not|be|get|have)\b)",
    re.I)
#: Said anywhere in the sentence these undo all of it.
_DEPENDS = re.compile(r"\?\s*$|\b(?:if|why|how|find out|see if|whether|unless|in case|provided|as long as|not true|false alarm|as a joke|rumou?r|it (?:is|was)(?: not|n't))\b", re.I)


def _quoted(sentence: str, at: int) -> bool:
    before = sentence[:at]
    return before.count('"') % 2 == 1 or before.count("\u201c") > before.count("\u201d")


def asserted(sentence: str, at: int = 0, *, any_denial: bool = False) -> bool:
    """Whether what `sentence` says from `at` on is said as so. `any_denial`: a "not" anywhere earlier in the clause
    counts ("has not brought it back"), where one must otherwise stand right before the words."""
    if _DEPENDS.search(sentence) or _quoted(sentence, at):
        return False
    start = max((m.end() for m in _BREAK.finditer(sentence, 0, at)), default=0)
    end = next((m.start() for m in _BREAK.finditer(sentence, at + 1)), len(sentence))
    before = sentence[start:at]
    if _UNSURE.search(sentence[start:end]) or _NOBODY.search(sentence[start:end]):
        return False
    return not (re.search(r"\b(?:not|never|cannot)\b|n't\b", before, re.I) if any_denial else _NOT.search(before))


OFF, MOVED, BACK, UNSURE = "off", "moved", "back", "unsure"
#: Without one of these no words say any of them: the notes not worth reading for it.
MAY = re.compile(
    r"\b(?:cancel\w*|scrapp?\w*|axed|binned|off|postpon\w+|mov(?:e|es|ed|ing)|push(?:ed|es)?|shift(?:s|ed)?|reschedul\w+|chang(?:e|es|ed|ing)|delay(?:s|ed)?"
    r"|slipp?\w*|br(?:ought|ing)|put|now|instead|new date|happen(?:s|ing)?|running|taking place|ahead|reinstated|fell|back|still|again|(?:is|are)(?:n't)?(?: not| definitely| actually| now)? on|no|after all|as (?:before|originally|planned))\b", re.I)

#: Nouns that stand for the thing without naming it: "pilates class", "rang the vet, appointment moved".
GENERIC = frozenset(study.content_stems("class lesson session appointment visit booking meeting call event slot"))
#: Every word a plain statement may hold besides the thing's name and its days.
_PLAIN = frozenset(
    "the a an our my your their his her its it that this these those they we i you he she them us me and or of on in at to for from by with "
    "is are was were has have had be been being am will now just also definitely officially already actually again still yet back then going gone "
    "get gets got sorry unfortunately sadly oh ok okay yes no not after all instead instead for good ahead happening running taking place "
    "heard news good bad correction mistake update fyi heads up ignore scratch running rang phoned called call emailed texted messaged text message "
    "email day date time out fly flying leave leaving until till normal definitely happen new original originally planned before as one next week morning afternoon evening night "
    "cancelled canceled cancels scrapped axed binned off postponed moved moves moving move pushed shifted rescheduled changed delayed slipped "
    "brought put forward reinstated on through fell due".split()
)
#: What happened, and whether these words are a plain statement of it.
_OFF_WORDS = frozenset("cancelled canceled cancels scrapped axed binned off postponed".split())
_MOVE_WORDS = frozenset("moved moves moving pushed shifted rescheduled changed delayed slipped brought put postponed".split())
#: A wish, a job or a topic: "cancel pilates", "cancellation policy", "move it to the 5th".
_BARE = re.compile(r"\b(?:cancel|cancell?ing|cancell?ations?|move|reschedule|postpone)\b")
_ASKS_FIRST = frozenset("has have had is are was were did do does can could will would should shall may might am why when what who how where if".split())
_SPLIT = re.compile(r"[,;()!.]|:(?=\s|$)|\s[-\u2013\u2014]\s|\b(?:because|so|but|since)\b")
_WORD = re.compile(r"@\d+|\d{1,2}(?:st|nd|rd|th)\b|\d{1,2}[:.]\d\d(?:[ap]m)?|[^\W_]+(?:'[a-z]+)?")
#: "this week" and "today" are when, and the second two only of that day.
_SOON = re.compile(r"\b(?:this (?:week|morning|afternoon|evening|time)|(?P<today>today|tonight)|(?P<next>tomorrow))\b")
_CLOCK = re.compile(r"\bat \d{1,2}(?:[:.]\d\d)?\s*(?:[ap]m\b)?|\b\d{1,2}\s?[ap]m\b")
#: "Pilates's been moved" is "has", "Ines's pilates" is whose.
_IS = re.compile(r"\b(\w+)'s(?= (?:been|now|off|on|not|back|going|still|cancell?ed|moved|happening|postponed|scrapped|actually)\b)")
_SHORT = (("won't", "will not"), ("wont", "will not"), ("can't", "cannot"), ("isn't", "is not"), ("isnt", "is not"), ("aren't", "are not"),
          ("wasn't", "was not"), ("hasn't", "has not"), ("haven't", "have not"), ("it's", "it is"), ("that's", "that is"),
          ("they've", "they have"), ("we've", "we have"))


@dataclass(frozen=True)
class Said:
    kind: str
    #: The stems of the words that name what it is said of; empty for "it is not cancelled".
    thing: frozenset[str] = frozenset()
    #: The days it names as the thing's old or only one: a date phrase, ("weekday"|"day"|"month", number), ("in", days from writing).
    days: tuple = ()
    #: The date phrase it moves to.
    to: str = ""


_UNDOES = re.compile(r"\b(?:false alarm|not true|it (?:is|was)(?: not|n't))\b", re.I)


def _marked(sentence: str, phrases: tuple[str, ...]) -> tuple[str, list]:
    """The sentence in small words with each date phrase as `@n`, the days said as "today", and what was held."""
    text = " ".join(sentence.lower().replace("\u2019", "'").split())
    soon = [("in", 0 if m.group("today") else 1) for m in _SOON.finditer(text) if m.group("today") or m.group("next")]
    text = _SOON.sub(" ", text)
    for n, phrase in enumerate(phrases):
        text = text.replace(phrase.lower().replace("\u2019", "'"), f" @{n} ")
    text = _CLOCK.sub(" ", text)
    text = _IS.sub(r"\1 is", text)
    for short, long in _SHORT:
        text = re.sub(rf"\b{short}\b", long, text)
    return text, soon


def _day_word(word: str, phrases: tuple[str, ...]) -> object:
    if word[0] == "@":
        return phrases[int(word[1:])]
    if word in WEEKDAYS_LOWER:
        return ("weekday", WEEKDAYS_LOWER.index(word))
    if word in MONTHS_LOWER and word != "may":
        return ("month", MONTHS_LOWER.index(word) + 1)
    if word[0].isdigit() and word[-2:] in ("st", "nd", "rd", "th"):
        return ("day", int(word[:-2]))
    return None


def _denied(words: list[str], at: int) -> bool:
    """Whether a "not" stands before the word at `at`, past "been going to be"."""
    at -= 1
    while at >= 0 and words[at] in ("been", "be", "being", "going", "to", "actually", "now", "yet", "called", "back"):
        at -= 1
    return at >= 0 and words[at] == "not"


def _said_to(words: list[str], at: int) -> str:
    """The verb before the word at `at`, past the words that only colour it."""
    at -= 1
    while at >= 0 and words[at] in ("not", "definitely", "actually", "now"):
        at -= 1
    return words[at] if at >= 0 else ""


def _still_runs(words: list[str], n: int) -> bool:
    if words[n] in ("happen", "going") and _said_to(words, n) not in ("will", "still"):
        return False
    #: "Still going ahead" is read at "ahead".
    return words[n + 1 : n + 2] != ["ahead"]


def _back_to_a_day(words: list[str], n: int) -> bool:
    """"Put back to the 8th" is a move; "back to the 6th" an old day taken up again."""
    return words[n - 1 : n] not in (["put"], ["pushed"]) and words[n + 1 : n + 2] == ["to"] and any(w.startswith("@") for w in words[n + 2 : n + 3])


def _back(words: list[str], n: int) -> bool:
    """Whether the word at `n` says the thing stands: "back on", "on again", "still on", "going ahead", "is on"."""
    word, before, after = words[n], words[n - 1] if n else "", words[n + 1] if n + 1 < len(words) else ""
    if word in ("happening", "running", "happen", "going") or (word == "place" and before == "taking"):
        return _still_runs(words, n)
    if word == "on":
        return before in ("back", "still") or after == "again" or (_said_to(words, n) in ("is", "are") and after in ("", "after", "this"))
    if word == "back":
        return _back_to_a_day(words, n)
    if word == "ahead":
        return before == "going"
    return word == "reinstated" or (word in ("before", "originally", "planned") and before in ("as", "originally"))


def _says_new_day(words: list[str], n: int) -> bool:
    """"Launch is now 26 January", "23 February, not 2 March": a move said by its day alone."""
    if words[n] == "not":
        return words[n + 1 : n + 2] != [] and words[n + 1][0] == "@"
    return words[n] in ("now", "instead") or words[n : n + 2] == ["new", "date"]


def _kind_at(words: list[str], n: int, had: str) -> str:
    """What the word at `n` says happened, after `had`; "" for nothing."""
    word = words[n]
    if _back(words, n):
        kind = BACK
    elif word in _OFF_WORDS or (word == "through" and words[n - 1 : n] == ["fell"]):
        kind = OFF
    elif word in _MOVE_WORDS:
        kind = MOVED
    else:
        return _by_day(words, n, had)
    if not _denied(words, n):
        return kind
    #: "Not cancelled" and "not moved" stand; "not going ahead" does not.
    return OFF if kind == BACK else BACK


def _by_day(words: list[str], n: int, had: str) -> str:
    """A move said by its day alone, or "after all" with nothing else said."""
    if _says_new_day(words, n):
        return MOVED if had not in (OFF, BACK) and any(w[0] == "@" for w in words) else ""
    return BACK if not had and words[n] == "all" and words[n - 1 : n] == ["after"] else ""


def _verb(words: list[str]) -> tuple[str, int]:
    """The last thing said to have happened in these words, and where; ("", -1) for nothing."""
    found = ("", -1)
    for n in range(len(words)):
        if kind := _kind_at(words, n, found[0]):
            found = (kind, n)
    return found


def _moved_days(words: list[str], phrases: tuple[str, ...]) -> tuple[list, str]:
    """A move's old days and its new one: "from 2 March to 9 March", "moved to the 9th", "23 February, not 2 March"."""
    old, new = [], []
    for n, word in enumerate(words):
        if (day := _day_word(word, phrases)) is None:
            continue
        before = words[max(n - 2, 0) : n]
        away = "from" in before or "not" in before or "than" in before or "of" in before[-1:]
        (old if away or word[0] != "@" else new).append(day)
    if not new:
        return old, ""
    return [*old, *new[:-1]], new[-1]


def _clause(words: list[str], phrases: tuple[str, ...]) -> tuple[str, list, str]:
    """What one clause says happened, with its old days and new one."""
    kind, at = _verb(words)
    if not kind:
        if words[:1] == ["no"] and len(words) > 1:
            #: "No pilates this week".
            return OFF, [d for w in words if (d := _day_word(w, phrases)) is not None], ""
        return "", [], ""
    days = [d for w in words if (d := _day_word(w, phrases)) is not None]
    if kind == MOVED or (kind == OFF and words[at] == "postponed"):
        old, to = _moved_days(words, phrases)
        #: Moved with no day to go to is off, when the word is "postponed", and in doubt for any other.
        return (MOVED, old, to) if to else (OFF if words[at] == "postponed" else UNSURE, old, "")
    return kind, days, ""


def _named(words: list[str]) -> frozenset[str]:
    """The stems of the words that are nobody's but the thing's."""
    left = [w for n, w in enumerate(words) if w not in _PLAIN and w[0] not in "@0123456789" and w not in WEEKDAYS_LOWER and (w not in MONTHS_LOWER or w == "may")
            and not (n + 1 < len(words) and words[n + 1] in ("says", "said") or w in ("says", "said") or (n and words[n - 1] == "from"))]
    #: A word the stemmer drops as small ("might", "never") still narrows what is said.
    return frozenset(stem for w in left for stem in (study.content_stems(w) or [w]))


def _joined(found: Said | None, clause: tuple, words: list[str], before: list[str], soon: list) -> Said:
    """What has been said once this clause's `(kind, days, new day)` is added to `found`."""
    kind, days, to = clause
    if kind == UNSURE and found and found.kind == MOVED:
        #: "Now the 8th, not the 30th": the second half says which day it left.
        return Said(MOVED, found.thing, (*found.days, *days), found.to)
    #: "No pilates was cancelled" denies it, and does not plainly.
    if words[0] == "no" and len(words) > 2 and kind == OFF and words[-1] in _OFF_WORDS:
        kind = UNSURE
    thing = _named(words)
    if found:
        #: "The trip has moved: we now fly out on the 9th" is one thing said of.
        thing |= found.thing
    if not thing - GENERIC:
        thing |= _named(before)
    return Said(kind, thing, (*days, *soon), to)


def _walked(clauses: list[list[str]], phrases: tuple[str, ...], every: frozenset[str], soon: list) -> Said | None:
    found: Said | None = None
    before: list[str] = []
    for words in clauses:
        clause = _clause(words, phrases)
        if clause[0]:
            found = _joined(found, clause, words, before, soon)
        elif found and words[0] in ("only", "except", "unless", "for", "just", "until"):
            #: "Cancelled, only for beginners": what follows may narrow it.
            return Said(UNSURE, every, found.days)
        before += words
    return found


@text_memo.lru(8192)
def read(sentence: str, phrases: tuple[str, ...] = ()) -> Said | None:
    """What `sentence` says happened to something, None when it says nothing of the kind. `phrases` are its date words."""
    text, soon = _marked(sentence, phrases)
    asks = sentence.rstrip().endswith("?") or _DEPENDS.search(sentence)
    clauses = [w for part in _SPLIT.split(text) if (w := _WORD.findall(part))]
    if not clauses:
        return None
    every = _named([w for words in clauses for w in words])
    found = _walked(clauses, phrases, every, soon)
    bare = _BARE.search(text)
    if found is None:
        return Said(UNSURE, every) if bare else None
    #: "False alarm, it is on" doubts the calling off, not what it says.
    if found.kind == BACK and not sentence.rstrip().endswith("?"):
        asks = _DEPENDS.search(_UNDOES.sub(" ", sentence))
    if asks or bare or clauses[0][0] in _ASKS_FIRST or _quoted(sentence, len(sentence)):
        return Said(UNSURE, every, found.days)
    return found
