"""A long message read once, sentence by sentence (the owner, 2026-12-07:
"how does the composer handle longer queries and mini paragraphs or
paragraphs or entries with quotes etc??").

Measured before this: "So I've been really tired lately and my partner said
... What did I note about it?" was answered "Your notes don't mention
“partner”", and a tip-of-the-tongue paragraph ending "Who owns the press
release?" was answered about "I'm". Every word of the paragraph was a
subject term. Now:

- the message is cut into sentences (`units`): newlines and list bullets end
  one, so do `.`, `!`, `?` and an ellipsis, but not one inside quotes, after
  "Dr." or "e.g.", or in "3.5";
- the asking sentences are found (`_asks`): a question word, a question mark
  on something that is not a hedge ("It was about a launch, maybe January?"),
  or an ask ("tell me", "I want to know");
- only they are answered; the rest is context, which gives an ask only what
  it lacks: the thing "it" or "this" stands for (`_topic`), or the word
  before a term the ask shares with it ("the service" after "the boiler
  service" is the boiler service);
- reported speech ('my mum said "you never go to the dentist"') is never the
  subject, unless the ask points at it ("what did I write about that?");
- a message with no ask that reads as an entry ("Had a long day at work
  today. ...") is a statement (`Reading.statement`), answered in kind with
  an offer to keep it as a note, never searched for and missed.

The same reading feeds the model's retrieval (`focus`, CHAT_PLAN decision 75):
the notes searched for are the asking sentence's, with a model up or down.
A message of one sentence is left exactly as typed.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from tessellate.ai import toolwords
from tessellate.ai.composer_act_verbs import _lead_act_verb
from tessellate.core.lazyre import lazy_compile

#: The fixed wording a statement is answered with, one closed set the
#: traceability check reads (`composer_phrases` takes them in).
PHRASES: dict[str, str] = {
    "long_tired": "That sounds like a draining day.",
    "long_good": "That sounds like a good day.",
    "long_hard": "That sounds like a lot.",
    "long_plain": "Thanks for telling me.",
    "long_save_a": " It reads like an entry rather than a question, so I have not searched your notes for it. Save it as a note?",
    "long_save_b": " That reads like a journal entry, not a question. Want it kept as a note?",
    "long_save_pro": " This reads as an entry rather than a question. Save it as a note?",
    "long_left_one": "One more question was left out; ask it again on its own.",
    "long_left_two": "Two more questions were left out; ask them again on their own.",
    "long_left_three": "Three more questions were left out; ask them again on their own.",
    "long_left_many": "Several more questions were left out; ask them again a few at a time.",
    "long_save_label": "Save as a note",
}

#: Words a period follows without ending a sentence ("Dr. Patel", "approx. 3").
_ABBREVIATIONS = frozenset("dr mr mrs ms mx st prof sr jr vs etc eg ie approx fig vol cf inc ltd co mt ave rd dept est min max".split())
_CLOSERS = {'"': '"', "“": "”", "‘": "’"}
_BULLET = lazy_compile(r"^\s*(?:[-*•+>]|\d{1,2}[.)])\s+")
_STOPS = ".!?…"

#: Openers that carry nothing: "so", "ok so", "anyway", "quick question:".
_FILLER = lazy_compile(
    r"^[-–:;,\s]*(?:(?:so|ok|okay|and|also|plus|but|anyway|anyways|hey|hi|hello|um+|uh+|erm|well|lol|btw|oh|right|then|like|"
    r"quick (?:one|question)|one more thing|last thing|question|actually|honestly)\b[,:;.!-]*\s*)*",
    re.I,
)
_WH = r"what|whats|what's|when|whens|when's|where|wheres|where's|who|whos|who's|whom|whose|why|how|hows|how's|which"
_AUX = (
    r"is|are|am|was|were|do|does|did|can|could|should|will|would|have|has|had|shall|may|might|"
    r"isn't|aren't|didn't|don't|doesn't|won't|wasn't|haven't|hasn't|can't"
)
#: After a question word, a subject and no question mark is a clause of a
#: story ("when I got home, I made tea"), not a question.
_WH_CLAUSE = lazy_compile(rf"^(?:{_WH})\s+(?:i|we|he|she|they|you|my|our|his|her|their)\b", re.I)
_WH_START = lazy_compile(rf"^(?:{_WH})\b", re.I)
_AUX_ASK = lazy_compile(
    rf"^(?:{_AUX})\s+(?:i|you|we|there|it|my|the|any|anything|anyone|he|she|they|this|that|these|those)\b",
    re.I,
)
_AUX_START = lazy_compile(rf"^(?:{_AUX})\b", re.I)
_PAST_AUX = lazy_compile(r"^(?:was|were|had)\s+(?!i\b|there\b|it\b|we\b|you\b)", re.I)
_ASK_VERB = lazy_compile(
    r"^(?:tell me|show me|find|search|look up|list|give me|remind me (?:what|when|where|who|how|which|about|of)|"
    r"summari[sz]e|explain|help me (?:find|remember)|any idea|anything (?:on|about)|pull up|bring up|recall|"
    r"i (?:want|need|'d like|would like) to (?:know|find|see|check)|i(?:'m| am| was|'ve been| have been)? wondering|i wonder|do you (?:know|remember)|"
    r"can you (?:tell|find|show|remind|look|check|remember)|could you (?:tell|find|show|remind|look|check))\b",
    re.I,
)
#: A question mark on a hedge is not a question: "It was about a launch, maybe January?".
_HEDGE = lazy_compile(r"^(?:it|it's|its|it was|that|that's|this|there|there's|i|i'm|im|i've|i think|maybe|probably|perhaps|or|not sure|something)\b", re.I)

#: A clause after a comma that asks: "I was on about the launch, who owns the landing page".
_TRAILING_ASK = lazy_compile(rf",\s+(?=(?:{_WH})\s+(?:{_AUX}|owns|owned|said|wrote|has|helped|booked|did|does)\b)", re.I)

#: The sides a "which" asks between: "A or B", "A, B or C", "A vs B".
_CHOICES = lazy_compile(r"\b(?:or|vs|versus)\b", re.I)

#: Someone else's words: 'mum said "..."', 'Sam keeps saying “...”'.
_REPORTED = lazy_compile(
    r"\b(?:said|says|saying|told me|tells me|asked|asks|reckons|texted|wrote|goes|was like|is like)\b,?\s*(?:that\s+)?"
    r"(?:\"[^\"\n]*\"|“[^”\n]*”|‘[^’\n]*’)(?:\s*(?:lol|haha+|lmao|ha)\b)?[\s.!,]*",
    re.I,
)
#: Any quoted span: straight or curly double quotes, curly single, or a
#: straight single quote that is not an apostrophe ("didn't", "Sam's").
_QUOTED = lazy_compile(r"\"([^\"\n]+)\"|“([^”\n]+)”|‘([^’\n]+)’|(?<![\w'])'((?:[^'\n]|'(?=\w))+?)'(?![\w'])")

#: A topic named in context: "what I wrote down about sleep a while back".
_ABOUT = lazy_compile(r"\b(?:about|on|regarding|re)\s+(?:the|my|a|an|some|that|this|our|those)?\s*([a-z][\w'-]*(?:\s+[a-z][\w'-]*){0,3})", re.I)
_TOPIC_STOP = frozenset(
    "a an the and but or so i we you he she it they which that because from in on at for with too also while back ago last "
    "lately yesterday today recently earlier before after then when if was were is are be been there here maybe".split()
)
#: Words that stand for something said before, at the end of an ask.
_POINTER = lazy_compile(r"\b(it|that|this|them|those|these)(?=[\s?.!]*$)", re.I)
_VAGUE = frozenset("something stuff thing things lately really pretty honestly someone somebody anything everything bit lot kind sort way".split())

#: An entry about the writer's day: first person or a past verb.
_NARRATIVE = lazy_compile(r"\b(?:i|i'm|im|i've|i'd|we|my|me|today|tonight|yesterday|feeling|felt|had|was|went|got|made|took|spent|\w{3,}ed)\b", re.I)
_TIRED = lazy_compile(r"\b(?:tired|drained|exhausted|knackered|shattered|wiped|worn out|burnt out|burned out|sleepy|stressed|overwhelmed)\b", re.I)
_GOOD = lazy_compile(r"\b(?:great|good|lovely|amazing|brilliant|happy|fun|wonderful|productive|proud|excited)\b", re.I)
_HARD = lazy_compile(r"\b(?:awful|terrible|horrible|bad|sad|rough|hard|tough|upset|annoyed|angry|frustrat\w*|worried|anxious)\b", re.I)
_NOT = lazy_compile(r"\b(?:not|never|no|isn't|wasn't|didn't)\s+(?:\w+\s+)?$", re.I)

#: The longest message read whole; the rest is a paste the composer plans over a prefix of anyway.
READ_CHARS = 6000


@dataclass
class Reading:
    """What a message is: its sentences, the asking ones, the context, and
    the question the composer answers (`question`), which is the message as
    typed when it is one sentence or has nothing to ask."""

    text: str
    units: list[str] = field(default_factory=list)
    asks: list[str] = field(default_factory=list)
    context: list[str] = field(default_factory=list)
    statement: bool = False
    question: str = ""

    @property
    def engaged(self) -> bool:
        return self.question != self.text


# --- sentences -----------------------------------------------------------------------------------


def _closes(line: str, at: int, mark: str) -> int:
    """Where the quote opened at `at` closes, or -1: a quote with no close is a stray mark, not a quote."""
    if mark == "'":
        found = re.search(r"'(?![\w])", line[at + 1 :])
        return at + 1 + found.start() if found else -1
    if mark == "’":
        found = re.search(r"’(?![\w])", line[at + 1 :])
        return at + 1 + found.start() if found else -1
    return line.find(mark, at + 1)


def _opens(line: str, at: int) -> str:
    """The closing mark of a quote opening at `at`, or "" when the character opens none."""
    char = line[at]
    if char in _CLOSERS:
        return _CLOSERS[char]
    before = line[at - 1] if at else " "
    after = line[at + 1] if at + 1 < len(line) else " "
    return "'" if char == "'" and not before.isalnum() and after.isalnum() else ""


def _abbreviated(line: str, at: int) -> bool:
    """Whether the period at `at` ends an abbreviation or an initial, not a sentence."""
    start = at
    while start and (line[start - 1].isalpha() or line[start - 1] == "."):
        start -= 1
    word = line[start:at].replace(".", "").lower()
    if word in _ABBREVIATIONS or (len(word) == 1 and word.isalpha()):
        return True
    #: "No. 5" numbers; "I said no. When ..." ends.
    return word == "no" and bool(re.match(r"\s*\d", line[at + 1 :]))


def _quote_closed(line: str, at: int, closer: str) -> bool:
    """Whether the character at `at` closes the open quote (an apostrophe inside a word does not)."""
    return line[at] == closer and (closer not in "'’" or not line[at + 1 : at + 2].isalnum())


def _stop_run(line: str, at: int) -> tuple[int, bool]:
    """The last stop of the run starting at `at` ("?!", "..."), and whether a sentence ends there."""
    end = at
    while end + 1 < len(line) and line[end + 1] in _STOPS:
        end += 1
    ends = end + 1 >= len(line) or line[end + 1].isspace()
    return end, ends and not (line[at] == "." and end == at and _abbreviated(line, at))


def _split_line(line: str) -> list[str]:
    """One line's sentences: a stop ends one only outside quotes."""
    out: list[str] = []
    start, at, closer = 0, 0, ""
    while at < len(line):
        if closer:
            if _quote_closed(line, at, closer):
                closer = ""
                #: '"Go now." Who owns it?' ends at the quote; '"Go now." and left' goes on.
                if line[at - 1 : at] in tuple(_STOPS) and re.match(r"\s+[A-Z]", line[at + 1 :]):
                    out.append(line[start : at + 1])
                    start = at + 1
        elif (mark := _opens(line, at)) and _closes(line, at, mark) != -1:
            closer = mark
        elif line[at] in _STOPS:
            end, ends = _stop_run(line, at)
            if ends:
                out.append(line[start : end + 1])
                start = end + 1
            at = end
        at += 1
    out.append(line[start:])
    return [s.strip() for s in out if s.strip(" \t.,;:-")]


def units(text: str) -> list[str]:
    """The message's sentences, in order: each line (a list bullet's marker
    dropped) cut at its stops; a reported quote with more after it ends one
    too ('mum said "..." lol. when is ...')."""
    out: list[str] = []
    for line in str(text or "")[:READ_CHARS].splitlines():
        line = _BULLET.sub("", line).strip()
        for sentence in _split_line(line):
            out.extend(_after_reported(sentence))
    return out


def _after_reported(sentence: str) -> list[str]:
    found = _REPORTED.search(sentence)
    if not found or not _asks(sentence[found.end() :]):
        return [sentence]
    return [sentence[: found.end()].strip(), sentence[found.end() :].strip()]


# --- asking --------------------------------------------------------------------------------------


def unfilled(sentence: str) -> str:
    """The sentence without its opening filler ("So,", "And", "Quick question:")."""
    bare = _FILLER.sub("", sentence.strip())
    return bare if bare.strip(" ?.!") else sentence.strip()


def _asks(sentence: str) -> bool:
    """Whether a sentence asks for something."""
    bare = unfilled(_without_reported(sentence))
    marked = bare.rstrip().endswith("?")
    if _ASK_VERB.match(bare):
        return True
    if _WH_START.match(bare):
        return marked or not _WH_CLAUSE.match(bare)
    if _AUX_START.match(bare):
        return marked or (bool(_AUX_ASK.match(bare)) and not _PAST_AUX.match(bare))
    return marked and not _HEDGE.match(bare)


def _without_reported(sentence: str) -> str:
    """The sentence with someone else's quoted words, and the clause that reports them, taken out."""
    found = _REPORTED.search(sentence)
    if not found:
        return sentence
    cut = max(sentence.rfind(",", 0, found.start()), sentence.rfind(";", 0, found.start()))
    return (sentence[: cut + 1 if cut >= 0 else 0] + " " + sentence[found.end() :]).strip(" ,")


#: A first-person lead-in, then a comma and the question that ends the message ("i need to plan my week, what
#: exams are coming up?"): the last clause is the question (L-chat-949), though no auxiliary follows the wh-word.
_LAST_CLAUSE = lazy_compile(rf",\s+(?=(?:{_WH})\b[^,?]*\?\s*$)", re.I)


def _last_clause_ask(sentence: str):
    return _LAST_CLAUSE.search(sentence) if sentence.rstrip().endswith("?") and _HEDGE.match(sentence.strip()) else None


def _split_trailing(sentence: str) -> list[str]:
    """A sentence that tells, then asks after a comma, as its two halves."""
    if _asks(sentence):
        return [sentence]
    found = _TRAILING_ASK.search(sentence) or _last_clause_ask(sentence)
    #: "Lisbon or Tokyo, which is cheaper": the half before the comma is the choice the ask is between, not a
    #: thing told; split, the ask lost its sides to "which is cheaper about lisbon tokyo" (z58, 1031, 1108).
    if found and _CHOICES.search(sentence[: found.start()]):
        return [sentence]
    return [sentence[: found.start()], sentence[found.end() :]] if found else [sentence]


def quoted(text: str) -> list[str]:
    """The quoted spans of `text` that are not reported speech, as typed:
    "Why We Sleep" in 'What did I write about "Why We Sleep"?'."""
    plain = _without_reported(str(text or ""))
    return [next(g for g in m.groups() if g).strip() for m in _QUOTED.finditer(plain) if any(m.groups())]


# --- the subject from context --------------------------------------------------------------------


def _terms(text: str) -> list[str]:
    from tessellate.ai.composer_ask import subject_terms

    return [t for t in subject_terms(text) if t.lower() not in _VAGUE and t.lower() not in _TOPIC_STOP]


def _about(sentence: str) -> str:
    """The topic a sentence names after "about": "sleep" in "what I wrote down about sleep a while back"."""
    for found in _ABOUT.finditer(sentence):
        words: list[str] = []
        for word in found.group(1).split():
            if word.lower() in _TOPIC_STOP or word.lower() in _VAGUE:
                break
            words.append(word)
        if words:
            return " ".join(words)
    return ""


def _topic(context: list[str], quotes: list[str]) -> str:
    """What "it" or "this" stands for: a quote the ask points at, else the
    nearest "about X" in context, else the context's most repeated terms."""
    if quotes:
        return quotes[-1]
    told = [_without_reported(s) for s in reversed(context)]
    for sentence in told:
        if about := _about(sentence):
            return about
    counts: dict[str, int] = {}
    for sentence in reversed(told):
        for term in _terms(sentence):
            counts[term.lower()] = counts.get(term.lower(), 0) + 1
    ranked = sorted(counts, key=lambda t: -counts[t])
    return " ".join(ranked[:3])


def _resolved(ask: str, context: list[str]) -> str:
    """The ask with what it points at named: "What did I note about it?" after
    "... what I wrote down about sleep ..." is "What did I note about sleep?"."""
    if _terms(ask):
        return _widened(ask, context)
    reported = [next(g for g in q.groups() if g) for s in context if (m := _REPORTED.search(s)) for q in _QUOTED.finditer(m.group(0))]
    topic = _topic(context, reported)
    if not topic:
        return ask
    pointer = _POINTER.search(ask)
    if pointer:
        return ask[: pointer.start()] + topic + ask[pointer.end() :]
    stop = len(ask.rstrip(" ?.!"))
    return f"{ask[:stop]} about {topic}{ask[stop:]}"


def _widened(ask: str, context: list[str]) -> str:
    """The light boost context gives a term the ask shares with it: the word
    before it there ("boiler" before "service"), so the ask names the thing whole."""
    told = " ".join(_without_reported(s) for s in context)
    out = ask
    for term in _terms(ask):
        found = re.search(rf"\b([a-z]{{3,}})\s+{re.escape(term)}\b", told, re.I)
        if not found:
            continue
        before = found.group(1)
        if before.lower() in _TOPIC_STOP or before.lower() in _VAGUE or re.search(rf"\b{re.escape(before)}\b", out, re.I):
            continue
        if not _terms(before):
            continue
        out = re.sub(rf"\b(?:the |my |a )?{re.escape(term)}\b", lambda m: m.group(0).replace(term, f"{before} {term}"), out, count=1, flags=re.I)
    return out


# --- the reading ---------------------------------------------------------------------------------


#: "I think I wrote something about the boiler": a search said as a statement, not an entry.
_RECALLS = lazy_compile(r"\b(?:wrote|written|write|note|notes|noted|saved|jotted|notebook|remember|remind)\b", re.I)


def _is_statement(text: str, sentences: list[str]) -> bool:
    """An entry about the writer's day, with nothing asked and no act ordered."""
    words = len(text.split())
    if not sentences or words < 8 or (len(sentences) < 2 and words < 15) or _RECALLS.search(text):
        return False
    if _lead_act_verb(sentences[0]) is not None or _ASK_VERB.match(unfilled(sentences[0])):
        return False
    return sum(bool(_NARRATIVE.search(s)) for s in sentences) * 2 >= len(sentences)


def _asked(ask: str) -> str:
    """An ask as the composer reads it: no filler, and a question mark to end it, so parts split."""
    bare = unfilled(_without_reported(ask)).rstrip(" .!,;:")
    return bare if bare.endswith("?") else bare + "?"


#: "or the week before?" after an ask is that ask's other half, not something told.
_ALTERNATIVE = lazy_compile(r"^(?:or|and)\b[^.!]*\?$", re.I)


def _joined_alternatives(sentences: list[str]) -> list[str]:
    """"What did I do last week? or the week before?" as one ask: split, the second week was lost to context
    (two windows, 1206)."""
    out: list[str] = []
    for s in sentences:
        if out and _ALTERNATIVE.match(s.strip()) and not _asks(s) and _asks(out[-1]):
            out[-1] = f"{out[-1]} {s.strip()}"
        else:
            out.append(s)
    return out


def read(text: str) -> Reading:
    """The message read once: its sentences, its asks, its context and the question answered."""
    flat = str(text or "")
    reading = Reading(text=flat, question=flat)
    sentences = [half for s in units(flat) for half in _split_trailing(s) if half.strip()]
    sentences = _joined_alternatives(sentences)
    reading.units = sentences
    reading.asks = [s for s in sentences if _asks(s)]
    reading.context = [s for s in sentences if s not in reading.asks]
    if not reading.asks:
        reading.statement = _is_statement(flat, sentences)
        return reading
    if len(sentences) < 2:
        reading.asks, reading.context = [], []
        return reading
    asked: list[str] = []
    for ask in reading.asks:
        before = [s for s in sentences[: sentences.index(ask)] if s in reading.context] or reading.context
        asked.append(_asked(_resolved(ask, before)))
    reading.question = " ".join(asked)
    return reading


def focus(text: str) -> str:
    """What to search the notes for: the asking sentences of a long message,
    the message itself otherwise. The model's retrieval reads this, so a
    model up and a model down search for the same thing (decision 75)."""
    return read(text).question


# --- the reply to a statement --------------------------------------------------------------------


def _feeling(text: str) -> str:
    """The key of the line a statement is met with, from its last feeling word."""
    found = [(m.start(), key) for key, pattern in (("long_tired", _TIRED), ("long_good", _GOOD), ("long_hard", _HARD)) for m in pattern.finditer(text)]
    found = [(at, key) for at, key in found if not _NOT.search(text[:at])]
    return max(found)[1] if found else "long_plain"


def statement_parts(text: str, *, voice: str = "natural", seed: str = "") -> tuple[list[tuple], dict]:
    """`(parts, offer)` for an entry: a line in kind, then the offer to keep it as a note."""
    if voice == "professional":
        save = "long_save_pro"
    else:
        save = ("long_save_a", "long_save_b")[int(hashlib.sha256(f"{seed}:{text}".encode()).hexdigest(), 16) % 2]
    parts = [("template", PHRASES[_feeling(text)]), ("template", PHRASES[save])]
    offer = {"kind": "note", "label": PHRASES["long_save_label"], "text": text.strip()}
    return parts, offer


def left_line(count: int) -> str:
    """The line after a message's answered parts when more were asked than are answered."""
    if count <= 0:
        return ""
    return PHRASES[{1: "long_left_one", 2: "long_left_two", 3: "long_left_three"}.get(count, "long_left_many")]


# --- a message of several questions -------------------------------------------

#: Where one ask ends and the next begins inside one message (L-chat-632, the
#: owner 2026-12-13: "what are my notebook statistics and can you show me the
#: last 12 notes I wrote"): a question mark with more after it, or "and",
#: "also", "plus", "then" or a comma before an ask word, a question word or an
#: asking verb ("and list my goals"). "Salt and pepper", "pros and cons" and
#: "Raj and Dana" have no ask word after the "and", so they stay one ask.
#: `asked_parts` collapses whitespace first, so one space is the break; `\s+`
#: here was quadratic on a run of whitespace (CodeQL).
_PART_BREAK = lazy_compile(r"(?<=\?) ")
_ASK_WORD = (r"what|what's|whats|when|who|where|why|how|which|is|are|do|does|did|can|could|should|will|would|"
             r"show|list|give|tell|find|count|summari[sz]e|i want|i'd like")
_PART_AND = lazy_compile(
    rf"(?:,? (?:and|also|plus)(?: then| also)?|,? then|,|;) (?=(?:{_ASK_WORD})\b)",
    re.I,
)
#: A piece opens with an ask of its own: "Lisbon, Tokyo or Porto, which is the cheapest" and "right, I need
#: to do my tax return, should probs set a reminder" are one ask whose comma comes before an ask word.
_OPENS_ASK = lazy_compile(rf"^(?:{_ASK_WORD})\b", re.I)
#: "what did I do last week? or the week before?": an "or" offers another window of the same ask.
_OR_ELSE = lazy_compile(r"^or\b", re.I)
#: A part's own leading joiner, dropped: "also show me my last 5 notes".
_LEADING = lazy_compile(r"^(?:and|also|plus|then|and then|and also)\b[ ,]*", re.I)
#: A part that only points back at the one before ("and how?", "and what about it").
_LEANS = lazy_compile(r"\b(?:it|them|that|those|this|these|one|ones)\b", re.I)
#: "And how many words" after "when is the history essay due": a measure with nothing to measure leans on the ask
#: before it (the essay's 2000 words), never the notebook's word count (E15). "And how hot" after "how long do I bake the
#: focaccia" is the same: asked alone, a 1.5B model gave the temperature of the Sun (2026-12-26).
_BARE_MEASURE = lazy_compile(r"^how (?:(?:many|much|long) (?:words?|characters?|letters?|sentences?|pages?)|\w+)\W*$", re.I)
#: The most parts one message is answered in; past it, how many were left is said.
MAX_PARTS = 5


def _own_ask(part: str) -> bool:
    """A part asks about something of its own: a subject, or four or more
    words that point back at nothing ("how many notes do I have")."""
    from tessellate.ai.composer_ask import subject_terms

    if _BARE_MEASURE.match(part):
        return False
    return bool(subject_terms(part)) or (len(part.split()) >= 4 and not _LEANS.search(part))


#: "When is my physio": the one thing the ask is about, which "and what do I pay" and "and when does it open" go on about.
_ASKED_OF = lazy_compile(r"^(?:when|where|who|what|which)(?:'s|’s| is| are| was| were) (?P<x>(?:my|the|our) [\w'’-]+(?: (?!(?:on|at|in|for|with|to|of|from|like|called|about|due)\b)[\w'’-]+){0,3})\W*$", re.I)
_OF_IT = lazy_compile(r"^(?P<a>(?:what|when|where|who|how(?: \w+)?) (?:is|was|does|did|will|can) )(?:it|he|she)\b", re.I)
_OPEN_PAY = lazy_compile(r"^(?:what|how much) (?:do|did|will|should|am) i (?:have to )?(?:pay|paying|owe|spend)\W*$", re.I)


def _carried_on(pieces: list[str]) -> list[str]:
    """Each piece with the thing the piece before it is about, where it names none: apart, "what do I pay" is about nothing."""
    thing, out = "", []
    for piece in pieces:
        if m := _ASKED_OF.match(piece):
            thing = m["x"]
        elif thing and _OPEN_PAY.match(piece):
            piece = f"{piece.rstrip(' ?.!')} for {thing}"
        elif thing and (m := _OF_IT.match(piece)):
            piece = f"{m['a']}{thing}{piece[m.end():]}"
        out.append(piece)
    return out


def asked_parts(question: str) -> list[str]:
    """Every ask one message makes, each less its leading "and" or
    "also" and with what it goes on about named, in the order asked; or the one. A comparison is one question
    however many "and"s it has."""
    from tessellate.ai.composer_ask import _SHAPE_RULES

    text = " ".join((question or "").split())
    if not text or _SHAPE_RULES[0][1].search(text) or toolwords.asks(text):
        return [text]
    pieces = _pieces(text)
    #: Each piece opens with an ask of its own: "date distance and time" after "what runs have I done?" says how to answer it.
    if len(pieces) < 2 or not all(_OPENS_ASK.match(p) and _own_ask(p) for p in pieces):
        return [text]
    return _carried_on(pieces)


def _pieces(text: str) -> list[str]:
    """The message cut at its breaks and its "and"s, each less its joiner; one piece when an "or" offers
    another window of the ask before it."""
    pieces: list[str] = []
    for chunk in _PART_BREAK.split(text):
        pieces.extend(p for p in _PART_AND.split(chunk) if p.strip())
    if any(_OR_ELSE.match(p.strip(" ,;")) for p in pieces[1:]):
        return [text]
    return [p for p in (unfilled(_LEADING.sub("", p.strip(" ,;")).strip(" ,;")) for p in pieces) if p]


def split_parts(question: str) -> list[str]:
    """The questions answered of one message: at most `MAX_PARTS`."""
    return asked_parts(question)[:MAX_PARTS]
