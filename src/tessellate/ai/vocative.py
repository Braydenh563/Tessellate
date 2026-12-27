"""What the person calls the assistant, taken off before the question is read.

The owner, 2026-10-11: "what if I call the composer lil bro, brotato, broski
or smth like that?? can it infer anything I call it is like a name or
nickname I feel like calling it at the time yk??", and "what if I make up
smth random like brotatockiibidyrizzler yk??".

A name is found by where it stands and how it is shaped, not by a list of
names: after a greeting ("hey lil bro, ..."), set off by a comma ("...,
broski"), alone before the question ("brotato what's on today") or after it
("what's due this week brotatockiibidyrizzler"). What may be a name is a word
people call each other by (`ADDRESS`), a "lil", "big" or "my" with one, a
"bro" word the dictionary does not hold ("broski", "brotato"), or any word
that is in no dictionary and none of the person's notes (an invented one).
At the bare start or end, where a typo of a real word also stands, an
invented word must also be one the speller cannot place. The same words
after "about", "find", "tagged", "see" and their kind are the question's
object and stay (`OBJECT_HEADS`): "what did I say about Bro the dog".

A message that is only a name, or a greeting and a name, is a call
(`Address.call`): the app answers it, it never searches it.
"""

from __future__ import annotations

import contextvars
import re
from dataclasses import dataclass, field

from tessellate.ai import question_noise, spelling
from tessellate.ai.recognise_holidays import HOLIDAYS

#: Words people call each other by. Every other name is found by its shape.
ADDRESS = frozenset(
    """bro brother bruh bruv brah dude mate matey buddy bud pal man fam legend
    boss chief champ king queen homie homey dawg guy sis sir mister captain
    cap atlas composer assistant bot robot friend fella boi kiddo sport
    lad""".split()
)
#: The words that make a name of the next word: "lil bro", "big man", "my guy".
_PRE = frozenset("lil little big my ol".split())
#: Greetings that call: with a name and nothing else, the message is a call.
HAILS = frozenset("hey heya hi hiya hello yo oi sup howdy gm morning evening afternoon".split())
#: Greetings that answer: "thanks legend" is thanks, "ok mate" is ok.
_ACKS = frozenset("ok okay k kk thanks thank thx ty tysm cheers cool nice night bye gn cya later".split())
_TWO_WORD = {"hey there", "hi there", "hello there", "good morning", "good evening", "good afternoon", "thank you", "good night"}
#: The words a question starts with, after a bare name ("brotato what's on").
ASK_START = frozenset(
    """what what's whats when when's whens where where's wheres who who's whos
    whose how how's hows why which can could would will should shall is isnt
    isn't are am do does did any anything anyone show find list tell give open
    take remind add make set search look help i i'm im please pls""".split()
)
#: Words a name after them is the object of: "notes about brotato", "find
#: zorgblat", "tagged broski", "when did I last see sarah".
OBJECT_HEADS = frozenset(
    """about on for of with from to by at in into under onto over below beside near inside within towards toward than regarding re called named
    titled tagged like as the a an my our your his her their this that these
    those see saw seen meet met call text texted email emailed ask asked tell
    told lend lent give gave send sent find search show open visit remind message pay paid owe thank invite
    help mention mentioned add remove delete tag file read watch buy bought
    get got need want use is was are were be am has have had do did does
    know knew love like hate say said write wrote and or than vs versus against""".split()
)
#: Whether a word is in the person's notes, for the length of one `split`.
_IN_NOTES: contextvars.ContextVar = contextvars.ContextVar("vocative_in_notes", default=None)
#: Letters of any alphabet: "café" was read as "caf" and called a nickname (audit 1222).
_WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|['-])*")
_HOLIDAY_WORDS = frozenset(word for name in HOLIDAYS for word in name.split())
_BRO = re.compile(r"^br[ou]h?[a-z]*$")


@dataclass
class Address:
    """`question` is the message as it is read; `names` what it called the
    assistant, as typed; `call` whether the message was only that."""

    question: str
    names: list[str] = field(default_factory=list)
    call: bool = False
    greeting: str = ""


def _common() -> frozenset:
    from tessellate.ai.common_words import WORDS

    return WORDS


def _invented(word: str, known, strong: bool) -> bool:  # noqa: ANN001
    """In no dictionary, none of the person's words and none of their notes:
    "brotatockiibidyrizzler", not "isekai" in a notebook that has it."""
    low = word.lower()
    #: The word lists hold English alone, so a word with an accent or in another script missing from them says nothing.
    if not low.isalpha() or not low.isascii() or len(low) < 3 or low in known:
        return False
    #: A holiday's word is the day asked about: "due christmas eve" was read as "due christmas", said to Eve.
    if low in _HOLIDAY_WORDS or low in question_noise.SLANG or low in question_noise.SOCIAL or low in ASK_START or low in OBJECT_HEADS:
        return False
    if spelling.is_word(low):
        return False
    if question_noise.nearest(low, question_noise.VOCABULARY) is not None:
        return False
    #: At the bare start or end a typo stands where a name would: a word the
    #: speller can place is that word misspelt, not a name.
    if not strong and spelling.fix(low, distance=question_noise.distance) is not None:
        return False
    in_notes = _IN_NOTES.get()
    return not (in_notes and in_notes(low))


def _one(word: str, known, strong: bool) -> bool:  # noqa: ANN001
    low = word.lower()
    if low in ADDRESS:
        return True
    #: Against the English lists alone: the app's own help names "broski"
    #: as an example, which makes it one of the speller's words.
    if _BRO.match(low) and low not in spelling.english() and low not in _common():
        return True
    return _invented(word, known, strong)


def _name(words: list[str], known, strong: bool) -> bool:  # noqa: ANN001
    """Whether `words` (one, or a "lil" and one) are a name."""
    if len(words) == 1:
        return _one(words[0], known, strong)
    return len(words) == 2 and words[0].lower() in _PRE and _one(words[1], known, True)


def _tokens(text: str) -> list[re.Match]:
    return list(_WORD.finditer(text))


def _greeting(tokens: list[re.Match]) -> tuple[int, str]:
    """How many tokens the greeting at the start takes, and its kind."""
    i, kind = 0, ""
    while i < len(tokens):
        pair = " ".join(t.group(0).lower() for t in tokens[i : i + 2])
        word = tokens[i].group(0).lower()
        if pair in _TWO_WORD:
            kind = kind or ("ack" if pair.startswith(("thank", "good night")) else "hail")
            i += 2
        elif word in HAILS:
            kind = kind or "hail"
            i += 1
        elif word in _ACKS:
            kind = kind or "ack"
            i += 1
        else:
            break
    return i, kind


def _head(text: str, tokens: list[re.Match], known) -> Address | None:  # noqa: ANN001
    start, kind = _greeting(tokens)
    for size in (2, 1):
        end = start + size
        if end > len(tokens):
            continue
        words = [t.group(0) for t in tokens[start:end]]
        after = text[tokens[end - 1].end() :]
        alone = not _WORD.search(after)
        if _bare_proper(words[-1], kind, after) or not _named_here(words, tokens, end, after, known, kind):
            continue
        greeting = text[: tokens[start].start()].strip(" ,") if start else ""
        return _addressed(" ".join(words), greeting, after, alone, kind)
    return None


def _named_here(words: list[str], tokens: list[re.Match], end: int, after: str, known, kind: str | None) -> bool:  # noqa: ANN001
    """Whether `words` at the head are a name: set off by a comma, alone, or
    before a question word; and a name, or after a hail and nothing else any
    word not in the notes ("hey potato")."""
    comma = after.lstrip().startswith(",")
    alone = not _WORD.search(after)
    next_word = tokens[end].group(0).lower() if end < len(tokens) else ""
    asks = next_word in ASK_START or (next_word and question_noise.nearest(next_word, ASK_START) is not None)
    if not (comma or alone or asks):
        return False
    if _name(words, known, bool(kind) or comma):
        return True
    return kind == "hail" and alone and len(words) == 1 and words[0].lower() not in known and words[0].isalpha()


def _bare_proper(word: str, kind: str | None, after: str) -> bool:
    """A capitalised word standing bare, with no greeting or comma to make it
    a call, is a thing asked about: "Zotero", "Tesco", "Spotify please"
    were answered "That's me" (deep audit 1212 AI row 1). A word people call
    each other by and a "bro" word stay names however they are typed."""
    if kind or after.lstrip().startswith(","):
        return False
    low = word.lower()
    return word[:1].isupper() and low not in ADDRESS and not _BRO.match(low)


def _addressed(name: str, greeting: str, after: str, alone: bool, kind: str | None) -> Address:
    if alone:
        if kind == "ack":
            return Address(question=(greeting + after.strip(" ,")).strip(), names=[name], greeting=greeting)
        return Address(question=greeting or "hi", names=[name], call=True, greeting=greeting)
    question = after.lstrip().lstrip(", ").strip()
    if kind == "ack":
        question = f"{greeting}, {question}"
    return Address(question=question, names=[name], greeting=greeting)


#: The words a subject follows, and the endings of a subject's own word
#: ("chromodynamics", "photosynthesis", "ecology"), which no nickname has.
_SUBJECT_HEADS = frozenset(("about", "regarding", "re", "on", "of"))
_SUBJECT_ENDING = ("ics", "sis", "tion", "sion", "ology", "ism", "ment", "ness", "ity", "ance", "ence", "ure", "ship")


def _tail_is_the_question(tokens: list[re.Match], size: int, words: list[str], known) -> bool:  # noqa: ANN001
    """Whether the last `size` words, with no comma before them, are the
    question's own (an object, a title, a subject, someone talked about) and
    so no name for the assistant."""
    previous = tokens[-size - 1].group(0).lower()
    if previous in OBJECT_HEADS or len(tokens) - size < 2:
        return True
    #: A head typed with a slip ("abuot lisbn", "abot tokio") still has an object after it (round 3, R3-17).
    if len(previous) >= 3 and question_noise.repair(previous).lower() in OBJECT_HEADS:
        return True
    #: "tell me about project atlas": the two words end a title the
    #: notes hold, so "atlas" is the thing, not the assistant called
    #: at the end (audit 1030 A17).
    held = _IN_NOTES.get()
    if size == 1 and held and held(f"{previous} {words[-1].lower()}"):
        return True
    #: "about quantum chromodynamics": a subject two words long, not
    #: "quantum" and a nickname (INBOX 1357, class H).
    if (len(tokens) - size >= 2 and tokens[-size - 2].group(0).lower() in _SUBJECT_HEADS
            and words[-1].lower().endswith(_SUBJECT_ENDING)):
        return True
    #: A capital mid-sentence is someone talked about ("when did I
    #: meet Zorgblat"); a nickname is typed as it is said.
    if words[-1][0].isupper() and words[-1].lower() not in ADDRESS:
        return True
    return not _name(words, known, False)


def _tail(text: str, tokens: list[re.Match], known) -> Address | None:  # noqa: ANN001
    stripped = text.rstrip(" ?!.")
    mark = text[len(stripped) :].strip()
    for size in (2, 1):
        if len(tokens) <= size:
            continue
        last = tokens[-size:]
        if last[-1].end() != len(stripped):
            continue
        words = [t.group(0) for t in last]
        before = stripped[: last[0].start()]
        comma = before.rstrip().endswith(",")
        if comma:
            if not _name(words, known, True):
                continue
            head = before.rstrip()[:-1].rstrip()
        else:
            if _tail_is_the_question(tokens, size, words, known):
                continue
            head = before.rstrip()
        return Address(question=f"{head}{mark}", names=[" ".join(words)])
    return None


def split(text: str, known=frozenset(), in_notes=None) -> Address:  # noqa: ANN001
    """`text` with what it called the assistant taken off. `known` is the
    person's own words (note titles, tags, people), and `in_notes(word)`
    says whether any note holds a word: neither is ever an invented name.
    Asked only of a word that is otherwise invented, so it is rarely run."""
    token = _IN_NOTES.set(in_notes)
    try:
        return _split(text, known)
    finally:
        _IN_NOTES.reset(token)


#: A face typed after the words: "hey :D" is a greeting, not a call to "D"
#: (the owner, 2026-10-12: the reply was "Ha, D.").
_EMOTICON = re.compile(r"(?:(?<=\s)|^)(?:[:;=8xX][-o^']?[)(DPpOo3/\\|*]+|<3|\^[_.]?\^|[xX]D+|[:;]'?[()])(?=\s|$|[.,!?])")


#: A call is a few words. Past this it is a message, and a 3,000-character
#: run of letters is not a name for the assistant (audit 1031 AI8: it was
#: greeted "Right here. What's up?").
CALL_MAX_CHARS = 120


def _split(text: str, known) -> Address:  # noqa: ANN001
    raw = _EMOTICON.sub("", text or "").strip()
    tokens = _tokens(raw)
    if not tokens or len(raw) > CALL_MAX_CHARS:
        return Address(question=raw)
    known = frozenset(w.lower() for w in known)
    found = _head(raw, tokens, known)
    if found is None:
        found = _tail(raw, tokens, known)
    elif not found.call:
        more = _tail(found.question, _tokens(found.question), known)
        if more is not None:
            found = Address(question=more.question, names=found.names + more.names, greeting=found.greeting)
    return found or Address(question=raw)
