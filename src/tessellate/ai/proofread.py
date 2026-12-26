"""Proofreading with no model (O7; INBOX 904 B33, the owner: "Can the
composer do these ai actions well and just as good?? And they arent ai
actions if the composer does them when the ai isnt available").

What the app can do itself, and only that: misspelt words read as the word
they are near (`spelling.fix`, the speller the composer reads questions
with), a missing apostrophe, a short word typed twice, "could of", the "a"
before a word that was put right, a lone "i" as "I", the first letter of each sentence raised, runs of
spaces closed and a space put after a comma or full stop typed without one. Words in quotes are somebody's, and stay as typed.
It never rewords, reorders or shortens: that is writing, and writing needs a
model, which the Improve sheet says. The result says what it changed, so the
before and after the sheet shows are honest about who did it.
"""

from __future__ import annotations

import functools
import re

from tessellate.ai import recognise_questions
from tessellate.ai.chat_directives_render import WORD
from tessellate.core.listing import listed
from tessellate.core.sentence_end import SENTENCE_END


_LONE_I = re.compile(r"(?<![\w'])i(?=(?:'m|'ve|'ll|'d)?(?![\w']))")
_SPACES = re.compile(r"[ \t]{2,}")
_TIGHT = re.compile(r"(?<=[a-z])([,.])(?=[A-Za-z]{2,})")
#: Kept as typed: a URL, an address, code, a tag or a [[link]]. The runs are
#: bounded so a long line of one repeated character stays linear (CodeQL).
#: The same for a quotation, in straight or curly double quotes on one line.
QUOTED = r"\"[^\"\n]{1,500}\"|“[^”\n]{1,500}”"
QUOTED_RE = re.compile(QUOTED)
_UNTOUCHED = re.compile(rf"(https?://\S+|\S{{1,100}}@\S{{1,255}}|`[^`]{{0,500}}`|#\w+|\[\[[^\]]{{0,200}}\]\]|{QUOTED})")

#: A contraction typed without its apostrophe. "ill", "well", "its", "were"
#: and "id" are words of their own and are never touched.
_APOSTROPHES = {
    "dont": "don't", "doesnt": "doesn't", "didnt": "didn't", "isnt": "isn't", "arent": "aren't", "wasnt": "wasn't",
    "werent": "weren't", "cant": "can't", "wont": "won't", "couldnt": "couldn't", "wouldnt": "wouldn't",
    "shouldnt": "shouldn't", "havent": "haven't", "hasnt": "hasn't", "hadnt": "hadn't", "im": "I'm", "ive": "I've",
    "youre": "you're", "theyre": "they're", "thats": "that's", "whats": "what's", "theres": "there's",
    "youve": "you've", "weve": "we've", "theyve": "they've", "youll": "you'll", "theyll": "they'll",
    "mustnt": "mustn't", "neednt": "needn't", "aint": "ain't", "itll": "it'll", "thatll": "that'll",
    "wholl": "who'll", "heres": "here's", "whos": "who's", "wouldve": "would've", "couldve": "could've",
    "shouldve": "should've", "mightve": "might've", "mustve": "must've", "youd": "you'd", "theyd": "they'd",
}
_APOSTROPHE_RE = re.compile(r"(?<![\w'])(" + "|".join(_APOSTROPHES) + r")(?![\w'])", re.I)
#: Short words typed twice. Not "had had", "that that", "is is", "in in",
#: "her her" or "will will", which are each right somewhere.
_TWICE = r"the|an?|and|or|of|to|at|for|with|my|our|your|this|we|they|by|from|if|but|because|when"
_TWICE_RE = re.compile(rf"\b({_TWICE})((?: \1)+)\b", re.I)
#: "Very very" is a way of speaking: only a pass that shortens takes one out.
_TWICE_OR_STRESSED_RE = re.compile(rf"\b({_TWICE}|very|really)((?: \1)+)\b", re.I)
#: "Could of gone": only before a verb's past form, so "could of course" stays.
_COULD_OF = re.compile(
    r"\b((?:could|would|should|might|must)(?:n['’]t)?) of(?= (?:been|gone|done|had|made|seen|known|taken|got|given|come|said|told|"
    r"thought|found|left|kept|brought|written|met|put|lost|paid|sent|spent|sold|won|eaten|fallen|driven|chosen|broken|spoken|felt|held|"
    r"heard|built|bought|caught|taught|become|forgotten|stolen|thrown|worn|slept|[a-z]{2,15}ed)\b)",
    re.I,
)



@functools.lru_cache(maxsize=1)
def _participles() -> dict[str, str]:
    """"went" to "gone": each irregular past that has/have never takes, from the one table of them (`factgraph`). A past that
    is a participle too ("got"), or a word in its own right after "have" ("rose bushes", "bit parts"), is left."""
    from tessellate.ai import factgraph

    return {past: participle for lemma, pasts, participle in factgraph._IRREGULAR for past in pasts.split()  # noqa: SLF001
            if past not in (participle, lemma) and lemma not in ("get", "rise", "bite")}


#: Words of their own that look like an irregular verb given "-ed".
_OWN_WORDS = frozenset("leaded leaved hanged putted ringed singed waked quitted lighted slided teared seed".split())


@functools.lru_cache(maxsize=1)
def _regularised() -> dict[str, tuple[str, str]]:
    """"buyed" to ("bought", "bought"): an irregular verb given "-ed", from the same table (L-chat-3665)."""
    from tessellate.ai import factgraph

    out = {}
    for lemma, pasts, participle in factgraph._IRREGULAR:  # noqa: SLF001
        if lemma in ("be", "have"):
            continue
        ends = [lemma + ("d" if lemma.endswith("e") else "ed")]
        if re.fullmatch(r"[^aeiou]*[aeiou][bdgmnpt]", lemma):
            ends.append(lemma + lemma[-1] + "ed")
        for made in ends:
            if made not in _OWN_WORDS and made not in pasts.split():
                out[made] = (pasts.split()[0], participle)
    return out


#: Every "-ed" word once; the table says which are wrong. The "have" before one is read behind it.
_ED_WORD = re.compile(r"(?<![\w'’-])[a-z]{2,14}ed(?![\w'’-])", re.I)
_AFTER_HAVE = re.compile(r"(?:\b(?:has|have|had)(?:n['’]t)?|['’]ve) (?:(?:not|never|already|just|also|always|only|finally|since|ever|recently) )?$", re.I)
#: How far back and on a sentence is read: a long paste stays linear.
_REACH = 200


#: A time that is over: "I have gone yesterday" is not English. "since last week" still runs.
_OVER = re.compile(
    r"(?<!since )(?<!before )(?<!by )\b(?:yesterday|last (?:night|week|weekend|month|year|(?:mon|tues|wednes|thurs|fri|satur|sun)day)"
    r"|(?:\d+|an?|one|two|three|four|five|six|a few|a couple of) (?:minute|hour|day|week|month|year)s? ago)\b",
    re.I,
)
#: The "has", "have" or "'ve" in front of the verb, dropped when the time is over: "I went yesterday".
_DROPPED = re.compile(r"(?: ?\b(?:has|have)|['’]ve)(?= )", re.I)
_MODAL_HAVE = re.compile(r"\b(?:could|would|should|might|must|may|will)(?:n['’]t| not)? (?:have )?$", re.I)


def _simple_past(m: re.Match) -> str | None:
    """"I has went to town yesterday" is "I went to town yesterday": the lead without its "have", else None. A
    question ("have you went"), a modal ("should have went") and a sentence with no finished time keep it."""
    head = m.string[max(0, m.start() - _REACH) : m.start()]
    opened = re.split(r"[.!?\n]", head)[-1]
    sentence = opened + re.split(r"[.!?\n]", m.string[m.start() : m.start() + _REACH], maxsplit=1)[0]
    if not _OVER.search(sentence) or _MODAL_HAVE.search(head) or _MODAL_HAVE.search(head + m["lead"]):
        return None
    if not opened.strip() and re.match(r"(?:has|have)\b", m["lead"].lstrip(), re.I):
        return None
    dropped = _DROPPED.sub("", m["lead"], count=1).lstrip(" ")
    return dropped if dropped != m["lead"] else None


#: Where a clause starts: "The car I had broke down" is right as it stands, so "I had" counts only at a clause's own start.
_CLAUSE = rf"(?:^|{SENTENCE_END}|(?<=[,;:(\n])|\b(?:and|but|so|or|because|if|when|since|think|hope|sure|before|after|although|though|says?|said))[ \t]*"
_WHO_HAS = r"(?:i|you|we|they|he|she|it|(?:(?:the|my|our|his|her|their|your) )?(?!(?:what|who|that|which|all|everything|have|has|had)\b)[a-z]+)"
_BETWEEN = r"(?:(?:not|never|already|just|also|always|only|finally|since|ever|recently) )?"
_HAS = r"(?:has|have|had|hasn['’]t|haven['’]t|hadn['’]t)"


@functools.lru_cache(maxsize=1)
def _went_after_have() -> re.Pattern:
    """"I had went", "has already came", "I've did", "should have went", "have you ever saw"."""
    lead = (rf"{_CLAUSE}(?:{_WHO_HAS} {_HAS}|{_HAS} (?:i|you|we|they|he|she|it))|\b(?:i|you|we|they)['’]ve|\bhas|\b(?:hasn|haven|hadn)['’]t"
            r"|\b(?:could|would|should|might|must|may|will)(?:n['’]t| not)? have")
    return re.compile(rf"(?P<lead>(?:{lead}) {_BETWEEN})(?P<past>{'|'.join(_participles())})\b(?! (?:blades?|horses?|mills?)\b)", re.I)


#: "I has", "we has": have. "One of you has" is right, so only "I" counts away from a clause's start.
_I_HAS = re.compile(rf"(?P<lead>\bi |{_CLAUSE}(?:you|we|they) )has(?P<not>n['’]t)?\b", re.I)


def _verbs(text: str, changes: list) -> str:
    """The verb after have or has, and the has after "I", put right (L-chat-3403)."""
    def put(m: re.Match, right: str, typed: str) -> str:
        changes.append((typed, right))
        return m["lead"] + right

    def regular(m: re.Match) -> str:
        forms = _regularised().get(m[0].lower())
        if forms is None:
            return m[0]
        right = forms[1] if _AFTER_HAVE.search(m.string, max(0, m.start() - 24), m.start()) else forms[0]
        right = right.capitalize() if m[0][:1].isupper() else right
        changes.append((m[0], right))
        return right

    text = _ED_WORD.sub(regular, text)
    text = _I_HAS.sub(lambda m: put(m, "have" + (m["not"] or ""), "has" + (m["not"] or "")), text)
    def after_have(m: re.Match) -> str:
        lead = _simple_past(m)
        if lead is None:
            return put(m, _participles()[m["past"].lower()], m["past"])
        changes.append((f"have {m['past']}", m["past"]))
        return lead + m["past"]

    return _went_after_have().sub(after_have, text)


def around(kept: re.Pattern, text: str, change) -> str:  # noqa: ANN001
    """`change(text)` with every match of `kept` out of its reach."""
    held: list[str] = []

    def hold(m: re.Match) -> str:
        held.append(m.group(0))
        return "\ue000"

    out = change(re.sub(rf"\ue000|{kept.pattern}", hold, text, flags=kept.flags))
    back = iter(held)
    return re.sub("\ue000", lambda _m: next(back), out)


def _sentence_opens(text: str, at: int) -> bool:
    return not text[:at].strip(" *_") or bool(re.search(r"[.!?:\n][\s*_]{0,8}$", text[max(0, at - 10) : at]))


def undoubled(text: str, stressed: bool = False) -> str:
    """A short word typed twice, once; a name ("The The") is left."""

    def once(m: re.Match) -> str:
        typed = m.group(1)
        return typed if m.group(2).islower() and (typed.islower() or _sentence_opens(text, m.start())) else m.group(0)

    return (_TWICE_OR_STRESSED_RE if stressed else _TWICE_RE).sub(once, text)


#: How much of a note is proofread: the speller costs about 0.4 ms a
#: character, so a 40,000-character note took 14 to 21 s. The rest of a longer
#: note is returned as typed, and the result says so (`said`).
PROOFREAD_CHARS = 4000


#: What `changes` holds for a word that was typed twice.
DOUBLED = ("doubled word", "")


def covered(text: str) -> int:
    """How many leading characters of `text` `proofread` reads: all of a short
    text, else up to the last line (or word) break inside `PROOFREAD_CHARS`."""
    if len(text) <= PROOFREAD_CHARS:
        return len(text)
    cut = text.rfind("\n", 0, PROOFREAD_CHARS)
    if cut < 1:
        cut = text.rfind(" ", 0, PROOFREAD_CHARS)
    return cut + 1 if cut > 0 else PROOFREAD_CHARS


def proofread(text: str, known=frozenset()) -> tuple[str, list[tuple[str, str]]]:  # noqa: ANN001
    """`(proofread text, [(typed, made)])`. `known` are words of the
    person's own (their notes'), never changed. Only the first `covered(text)`
    characters are read; the rest is returned exactly as typed."""
    text = text or ""
    head, rest = text[: covered(text)], text[covered(text) :]
    improved, changes = _proofread_head(head, known)
    return improved + rest, changes


def _raise_sentences(text: str) -> str:
    """Each sentence and line's first letter as a capital: `text` opens one, as does what follows a stop or a new line."""
    words = re.split(r"(\s+)", text)
    for n in range(0, len(words), 2):
        opens = n == 0 or "\n" in words[n - 1] or words[n - 2][-1:] in (".", "!", "?")
        if opens and "a" <= words[n][:1] <= "z":
            words[n] = words[n][0].upper() + words[n][1:]
    return "".join(words)


def _proofread_head(text: str, known) -> tuple[str, list[tuple[str, str]]]:  # noqa: ANN001
    changes: list[tuple[str, str]] = []
    pieces = _UNTOUCHED.split(text)
    out = []
    for n, piece in enumerate(pieces):
        out.append(piece if n % 2 else _proofread_plain(piece, known, changes))
    said = "".join(out)
    raised = around(_UNTOUCHED, said, _raise_sentences)
    if raised != said:
        changes.append(("sentence starts", "capitals"))
    return raised, changes


def _proofread_plain(text: str, known, changes: list) -> str:  # noqa: ANN001
    """The misspellings the question reader finds (`question_noise.repair`,
    which reads a word with its neighbours: "we shoud prepare" is "should",
    where the bare speller said "shout"), put right where they stand; slang
    and contractions are left as typed, being the person's style."""
    from tessellate.ai import question_noise

    text = _SPACES.sub(" ", text)
    text = _TIGHT.sub(r"\1 ", text)
    text = _swapped(_APOSTROPHE_RE, lambda m: _APOSTROPHES[m.group(1).lower()], text, changes)
    text = _swapped(_COULD_OF, lambda m: f"{m.group(1)} have", text, changes)
    once = undoubled(text)
    changes.extend([DOUBLED] * (len(text.split()) - len(once.split())))
    #: Before the speller, which reads "i has" as "i had".
    text = _verbs(once, changes)
    for line in text.split("\n"):
        fixed: list[tuple[str, str]] = []
        question_noise.repair(line, fixed=fixed, known=known)
        for typed, made in fixed:
            if not WORD.fullmatch(typed) or not made or typed.lower() == made.lower():
                continue
            made = _modal(typed, line) or made
            made = made[:1].upper() + made[1:] if typed[:1].isupper() else made
            replaced = re.sub(rf"(?<![\w']){re.escape(typed)}(?![\w'])", made, text, count=1)
            if replaced != text:
                text = _with_its_article(replaced, made)
                changes.append((typed, made))
    named = recognise_questions.capitalise_names(text)
    if named != text:
        changes.append(("day names", "capitals"))
    fixed_i = _LONE_I.sub("I", named)
    if fixed_i != named:
        changes.append(("i", "I"))
    return fixed_i


def _swapped(pattern: re.Pattern, made, text: str, changes: list) -> str:  # noqa: ANN001
    def put(m: re.Match) -> str:
        typed, new = m.group(0), made(m)
        new = new[:1].upper() + new[1:] if typed[:1].isupper() else new
        changes.append((typed, new))
        return new

    return pattern.sub(put, text)


def _with_its_article(text: str, made: str) -> str:
    """"A oppinion" put right is "an opinion"."""
    found = re.search(rf"\b(an?) (?={re.escape(made)}(?![\w']))", text, re.I)
    if not found:
        return text
    from tessellate.ai import realise

    right = realise.with_article(made.lower()).split(" ", 1)[0]
    right = right.capitalize() if found.group(1)[:1].isupper() else right
    return text[: found.start(1)] + right + text[found.end(1) :]


_MODALS = ("should", "could", "would", "will", "might", "must", "shall")
_SUBJECTS = frozenset("i we you they he she it someone everyone".split())


def _modal(typed: str, line: str) -> str:
    """After a subject ("we shoud prepare"), a slip one letter from a modal
    verb is the modal: the speller, reading the word alone, said "shout"."""
    from tessellate.ai import question_noise

    #: The word before starts at a word start and is a short one (a subject is):
    #: an open-ended `\w+` tried at every letter of a long unbroken run was
    #: quadratic (CodeQL py/polynomial-redos).
    before = re.search(rf"(?<!\w)(\w{{1,20}})\s+{re.escape(typed)}(?![\w'])", line)
    if not before or before.group(1).lower() not in _SUBJECTS:
        return ""
    near = [m for m in _MODALS if question_noise.distance(typed.lower(), m) <= 1.0]
    return near[0] if len(near) == 1 else ""


def said(changes: list[tuple[str, str]], text: str = "") -> str:
    """One line on what the proofreading changed, for the sheet, and when
    `text` was longer than `covered(text)`, that only the start was read."""
    return _said(changes) + _only_the_start(covered(text), len(text))


def _only_the_start(read: int, whole: int) -> str:
    if read >= whole:
        return ""
    return f" Only the first {read:,} of {whole:,} characters were proofread; the rest is as you typed it."


def _said(changes: list[tuple[str, str]]) -> str:
    capitals = ("sentence starts", "i", "day names")
    words = [(a, b) for a, b in changes if a not in capitals and (a, b) != DOUBLED]
    twice = changes.count(DOUBLED)
    if not changes:
        return "Atlas read it through and found nothing to change. Rewording needs a model."
    parts = []
    if words:
        shown = ", ".join(f"“{a}” to “{b}”" for a, b in words[:4]) + (f" and {len(words) - 4} more" if len(words) > 4 else "")
        parts.append(f"put right {len(words)} spelling{'s' if len(words) != 1 else ''} ({shown})")
    if twice:
        parts.append(f"took out {twice} doubled word{'s' if twice != 1 else ''}")
    if any(a in capitals for a, _ in changes):
        parts.append("raised the capitals")
    return f"Atlas {listed(parts)}, with no model. Rewording needs one."
