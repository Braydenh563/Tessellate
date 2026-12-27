"""Changes text the person gives, by rule: grammar, tone, tense, length, order and common phrases (L-chat-8402).

The words come back changed and nothing is added to what they say. Each change a rule cannot make well says so in one
line, with what it did do; tidy, plain, formal, shorter and bullets are the writing desk's own passes (`composer_write`).
"""

from __future__ import annotations

import functools
import re

from tessellate.ai.composer_request import Request
from tessellate.ai.composer_verb_forms import NOT_VERBS, PRONOUN, base_of, irregular, is_verb, past_of, verb_first
from tessellate.ai.realise import join_items
from tessellate.core.calendar_words import MONTHS_LOWER, WEEKDAY_ALT, WEEKDAY_ALT_LOWER, WEEKDAYS_LOWER

_S = r"(?:^|(?<=[.!?\n]\s)|(?<=[.!?\n]))"


def _cap(text: str) -> str:
    """Each sentence's first letter raised."""
    return re.sub(r"(^\s*|[.!?]\s+|\n\s*)([a-z])", lambda m: m[1] + m[2].upper(), text)


def _stop(text: str) -> str:
    text = text.strip()
    return text if not text or re.search(r"[.!?:…)\"”']$", text) or "\n" in text else f"{text}."


# --- verbs -------------------------------------------------------------------------

_PAST_BE = {"am": "was", "is": "was", "are": "were", "'m": "was", "has": "had", "have": "had", "do": "did", "does": "did", "can": "could", "will": "would", "may": "might", "must": "had to",
            "don't": "didn't", "doesn't": "didn't", "isn't": "wasn't", "aren't": "weren't", "can't": "couldn't", "won't": "wouldn't", "cannot": "could not", "haven't": "hadn't", "hasn't": "hadn't", "dont": "didn't", "doesnt": "didn't"}
_JOINED_BE = {"i'm": "I was", "he's": "he was", "she's": "she was", "it's": "it was", "we're": "we were", "they're": "they were", "you're": "you were", "there's": "there was", "that's": "that was"}
_SKIP = frozenset("not never always often usually also just really still already then only sometimes quickly slowly".split())


class _Past:
    """One pass over the words, holding what the clause so far allows: a verb moves after its subject, or after an
    "and" that carries the subject on, and never once a helper ("did", "to") has taken the tense."""

    def __init__(self) -> None:
        self.out: list[str] = []
        self.ready, self.subject, self.held = True, "", False

    def stop(self, piece: str) -> None:
        """A space or a mark between words; a mark opens a clause."""
        if re.search(r"[.!?;,\n]", piece):
            self.ready, self.subject, self.held = True, "", self.held and "," in piece
        self.out.append(piece)

    def word(self, piece: str) -> None:
        low = piece.lower().replace("’", "'")
        made = self._small(low)
        if made is None:
            made = self._verb(low) or piece
        made = made or piece
        self.out.append(made[:1].upper() + made[1:] if piece[:1].isupper() else made)

    def _small(self, low: str) -> str | None:
        """Pronouns, helpers and joining words: what to write in its place, "" to leave it, None when it is another word."""
        if low in _JOINED_BE:
            self.ready, self.held = False, True
            return _JOINED_BE[low]
        if low in PRONOUN:
            self.subject, self.ready, self.held = low, True, False
        elif low in ("and", "or", "but", "then"):
            self.ready = not self.held
        elif low == "to":
            self.ready, self.subject = False, ""
        elif low not in _SKIP:
            return self._helper(low)
        return ""

    def _helper(self, low: str) -> str | None:
        if low not in _PAST_BE or not (self.ready or self.subject):
            return None
        made = "were" if _PAST_BE[low] == "was" and self.subject in ("we", "you", "they") else _PAST_BE[low]
        self.ready, self.held, self.subject = False, low not in ("have", "has"), ""
        return made

    def _verb(self, low: str) -> str:
        base = base_of(low) if self.ready and not self.held else ""
        moves = bool(base) and bool(self.subject or _takes_verb(self.out, low, base))
        self.ready, self.subject = self.ready and not moves, ""
        return past_of(base) if moves else ""


def to_past(text: str) -> str:
    """The verbs of each clause moved to the past tense."""
    past = _Past()
    for piece in re.findall(r"[\w'’]+|[^\w'’]+", text):
        past.word(piece) if re.match(r"[\w']", piece) else past.stop(piece)
    return "".join(past.out)


def _takes_verb(before: list[str], word: str, base: str) -> bool:
    """A verb with no pronoun before it: "and eat", or "the dog runs"."""
    last = next((w.lower() for w in reversed(before) if re.match(r"\w", w)), "")
    if last in ("and", "or", "but", "then"):
        return verb_first(base)
    said = [w.lower() for w in before if re.match(r"\w", w)]
    named = len(said) > 1 and said[-2] in ("the", "my", "our", "his", "her", "their", "your", "a", "an")
    return bool(last) and word != base and last not in NOT_VERBS and (named or verb_first(base))


# --- grammar -----------------------------------------------------------------------

_ING_OR = r"(?=(?:not |all |both |still |just |already )?(?!(?:thing|things|wedding|building|meeting|training|evening|morning|clothing|feeling|painting|string|king|wing|ring|ceiling|parking|housing|spelling|writing|reading|timing|funding|rating|landing|dressing|setting)s?\b)(?:\w{2,}ing|gone|here|there|happy|late|ready|sorry|sure|right|wrong|very|so|too|a|an)\b)"
_ANY = {"no": "any", "nobody": "anybody", "no one": "anyone", "nothing": "anything", "nowhere": "anywhere", "none": "any"}
#: Words that end in "nt" and deny nothing.
_NT = frozenset("want went meant sent spent front point went rent plant paint print aunt hunt event student account amount parent patient agent different important present current client moment".split())
_THIRD = r"(?:he|she|it|everyone|everybody|someone|nobody)"
_FIXES: tuple[tuple[re.Pattern, object, str], ...] = tuple((re.compile(p, re.I), r, why) for p, r, why in (
    (rf"{_S}(?:their|there) {_ING_OR}(?!(?:very|so|right|a|an) \w+ (?:is|was|are)\b)", "they're ", "“they're” is “they are”"),
    (rf"\byour {_ING_OR}(?!(?:right|ready|sorry|late|happy|very|wrong) \w+)", "you're ", "“you're” is “you are”"),
    (r"\byou'?re (?=(?:letter|email|message|house|car|name|phone|help|reply|order|account|book|dog|cat|mum|mom|dad|friend|job|work|turn|idea|team|boss|time|own|money|bag|coat|shoes|kids|birthday|support|patience)\b)", "your ", "“your” shows it belongs to you"),
    (rf"\b({_THIRD}) (?:don't|dont|do not)\b", r"\1 doesn't", "“doesn't” goes with he, she and it"),
    (rf"\b({_THIRD}) have\b", r"\1 has", "“has” goes with he, she and it"),
    (r"(?<!if )(?<!wish )(?<!though )\b(he|she|it) were\b", r"\1 was", "“was” goes with he, she and it"),
    (r"\b(we|they|you) was\b", r"\1 were", "“were” goes with we, you and they"),
    (r"\b(i) (?:is|are)\b", r"\1 am", "“am” goes with I"),
    (r"\bless (?=(?:people|cars|books|things|days|hours|items|mistakes|friends|students|notes|emails|meetings|jobs)\b)", "fewer ", "“fewer” is for things you can count"),
    (r"\b(more) (better|worse|bigger|faster|easier|older|smaller|cheaper)\b", r"\2", "the “more” is already in the word"),
    (r"\ba (?=(?:apple|egg|hour|idea|orange|umbrella|example|email|old|easy|important|interesting|honest|animal|exam|answer|error|elephant|icon|open|empty)\b)", "an ", "“an” comes before a vowel sound"),
    (r"\bshould of\b", "should have", "“should have”, not “should of”"),
    (r"\b(\w+n't|\w+nt|cannot|never)( (?:\w+ ){0,3}?)(no one|nobody|nothing|nowhere|none|no)\b(?! (?:longer|more than|matter|doubt)\b)", lambda m: f"{m[1]}{m[2]}{_ANY[m[3].lower()]}" if m[1].lower() not in _NT else m[0], "two negatives cancel out, so one of them goes"),
    (r"\bdidn'?t (went|saw|ate|did|had|came|took|got|knew|made)\b", lambda m: f"didn't {_lemma(m[1])}", "“didn't” already carries the past"),
    (r"\b(going|want|wants|wanted|have|has|had|need|needs|needed|try|trying) to (?!(?:bed|shed|need|feed|speed|seed|proceed|succeed|exceed|red|embed|wed)\b)(\w+ed|went|saw|took|ate|did|got|came|made|sent|gave)\b",
     lambda m: f"{m[1]} to {_plain_verb(m[2])}", "after “to”, the verb keeps its plain form"),
))
_WITH_ME = re.compile(rf"{_S}(?:(me|him|her|them|us) and (me|him|her|them|us|my \w+|[A-Z]\w+)|((?:my \w+|[A-Z]\w+)) and (me|him|her|them|us)) (?=(\w+))", re.I)
_SUBJECT = {"me": "I", "him": "he", "her": "she", "them": "they", "us": "we"}
_LAST_TIME = re.compile(rf"\b(?:yesterday|last (?:night|week|month|year|{WEEKDAY_ALT_LOWER})|\w+ (?:days?|weeks?|months?|years?) ago)\b", re.I)


def _lemma(past: str) -> str:
    return next((k for k, v in irregular().items() if v == past.lower()), {"did": "do", "had": "have"}.get(past.lower(), past))


def _plain_verb(past: str) -> str:
    """"reviewed" as "review", "stopped" as "stop", "sent" as "send"."""
    low = past.lower()
    if (made := _lemma(low)) != low:
        return made
    doubled = low[:-3] if len(low) > 4 and low[-3] == low[-4] else ""
    tried = (low[:-1], low[:-2], doubled, f"{low[:-3]}y" if low.endswith("ied") else "")
    #: "noted" is "note" before "not": the stem with its "e" is tried first where English writes one.
    if re.search(r"(?:[^aeiouwxy][aeiou][^aeiouwxy]|[cgsuvz])ed$", low) and is_verb(low[:-1]):
        return low[:-1]
    return next((t for t in (*tried[1:], tried[0]) if t and is_verb(t)), past)


def _subjects(found: re.Match) -> str:
    """"me and him goes" as "he and I go": subject forms, with "I" last."""
    names = [_SUBJECT.get(n.lower(), n) for n in (found[1] or found[3], found[2] or found[4])]
    names.sort(key=lambda n: n == "I")
    return f"{names[0]} and {names[1]} "


_COUNTED = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|\d{1,3}) ([a-z]{3,})(?=\s*(?:$|[.,;!?]|and\b|but\b|from\b|for\b|in\b|at\b|yesterday\b|today\b))")
_NEVER_COUNTED = frozenset("people children men women feet teeth sheep fish deer and more less per percent minus plus times hundred thousand million billion dozen past point ways each that one two three four five six seven eight nine ten twelve twenty degrees".split())


def _many(found: re.Match) -> str:
    """"three apple" is "three apples"; a word that is no plain countable noun, or is a plural already, stays."""
    from tessellate.ai import composer_reference as reference
    from tessellate.ai.realise import plural_of

    noun = found[2]
    if found[1] == "1" or noun.endswith("s") or noun in _NEVER_COUNTED:
        return found[0]
    key, rows = reference.senses(noun)
    return f"{found[1]} {plural_of(noun)}" if key == noun and rows and rows[0][0] == "noun" else found[0]


def mend(text: str) -> tuple[str, list[str]]:
    """(the text with its grammar and spelling put right, what changed and why)."""
    from tessellate.ai import composer_confusions, proofread

    text, slips = composer_confusions.put_right(text)
    text, why = _put_right(text)
    why = slips + why
    for pattern, put, reason in _FIXES:
        made = pattern.sub(put, text)
        if made != text:
            text = made
            why.append(reason)
    if (made := _COUNTED.sub(_many, text)) != text:
        text = made
        why.append("more than one takes the plural")
    if found := _WITH_ME.search(text):
        head, tail = text[:found.start()] + _subjects(found), text[found.end():]
        verb = found[5]
        base = {"is": "are", "was": "were", "has": "have"}.get(verb.lower()) or (base_of(verb) if verb.lower().endswith("s") else "")
        text = head + (base + tail[len(verb):] if base else tail)
        why.append(f"“{_subjects(found).strip()}” is who did it, so it takes the subject form")
    if _LAST_TIME.search(text) and (moved := _one_past(text)) != text:
        text = moved
        why.append("the time word puts it in the past")
    fixed, changes = proofread.proofread(text)
    why += ["a word was there twice" if "doubled word" in (a, b) else f"“{b}”, not “{a}”" for a, b in changes if b != "capitals" and a.lower() != b.lower()]
    return _stop(_cap(re.sub(r"\s+([,.;:!?])", r"\1", fixed))), why


@functools.lru_cache(maxsize=1)
def _overdone() -> dict[str, str]:
    """Pasts made by the usual rule that English does not make that way: "buyed" is "bought", "goed" is "went"."""
    from tessellate.ai.variants import is_english

    made = {}
    for base, past in irregular().items():
        for wrong in {f"{base}ed", f"{base}d" if base.endswith("e") else f"{base}ed", f"{base}{base[-1]}ed"}:
            if wrong != past and not is_english(wrong):
                made[wrong] = past
    return made


_PLURAL_IS = re.compile(r"\b(?:peoples|childrens|mens|womens|(?P<n>people|children|men|women|these|those|they|we|you)) (?P<v>is|was|has|does)\b", re.I)
_TWICE = {"peoples": "people", "childrens": "children", "mens": "men", "womens": "women"}


_WENT = re.compile(r"\b(?:has|have|had) went\b", re.I)
#: "wensday", "febuary": a word close to a day or month and to no other word.
_DAY_SLIP = re.compile(r"\b[a-z]*(?:day|uary|embe?r|obe?r)\b", re.I)


@functools.lru_cache(maxsize=256)
def _day_meant(word: str) -> str:
    import difflib

    from tessellate.ai.variants import is_english

    names = [*WEEKDAYS_LOWER, *MONTHS_LOWER]
    if word.lower() in names or is_english(word.lower()):
        return ""
    return next(iter(difflib.get_close_matches(word.lower(), names, 1, 0.75)), "").capitalize()


def _put_right(text: str) -> tuple[str, list[str]]:
    """Two slips the proofreader leaves: an -ed on a verb that takes none, and "people is"."""
    why: list[str] = []

    def past(found: re.Match) -> str:
        right = _overdone()[found[0].lower()]
        why.append(f"the past of “{_lemma(right)}” is “{right}”")
        return right

    def day(found: re.Match) -> str:
        right = _day_meant(found[0])
        if right:
            why.append(f"“{right}”, not “{found[0]}”")
        return right or found[0]

    def agree(found: re.Match) -> str:
        noun, verb = found[0].rsplit(" ", 1)
        right = f"{_TWICE.get(noun.lower(), noun)} {({'is': 'are', 'was': 'were', 'has': 'have', 'does': 'do'})[verb.lower()]}"
        why.append(f"“{right}”: more than one")
        return right

    text = re.sub(rf"\b(?:{'|'.join(map(re.escape, _overdone()))})\b", past, text, flags=re.I)
    text = _WENT.sub(lambda m: why.append("“went” stands alone, with no “has” or “have”") or "went", text)
    return _DAY_SLIP.sub(day, _PLURAL_IS.sub(agree, text)), why


#: The past is carried by the helper: "didn't have", not "didn't had", whatever the time word moved.
_AFTER_DID = re.compile(r"\b(didn't|did not) (had|went|saw|ate|did|came|took|got|knew|made|sent|gave)\b", re.I)


def _one_past(text: str) -> str:
    """Only the sentences that say when are moved: "I go yesterday. I like it." keeps its second."""
    parts = re.split(r"(?<=[.!?])(\s+)", text)
    made = "".join(_joined_past(p) if _LAST_TIME.search(p) else p for p in parts)
    return _AFTER_DID.sub(lambda m: f"{m[1]} {_plain_verb(m[2])}", made)


def _joined_past(sentence: str) -> str:
    pair = re.match(r"((?:\w+ )?\w+ and (?:I|he|she|they|we|\w+) )(\w+)\b", sentence)
    if pair and (base := base_of(pair[2])):
        return pair[1] + past_of(base) + sentence[pair.end():]
    return to_past(sentence)


# --- tone --------------------------------------------------------------------------

_RUSH = re.compile(r",?\s*\b(?:right now|immediately|asap|a\.s\.a\.p\.?|now|straight away|at once|hurry up)\b", re.I)
_RUDE = re.compile(r"\b(?:stupid|dumb|damn|bloody|crap|idiotic?|useless|the hell|ffs|wtf)\b\s*", re.I)
_ORDER = re.compile(r"^(?:please |just |hey,? |you (?:need|have) to |you must |i need you to |i want you to )*(?P<do>[a-z]+)\b(?P<rest>.*)$", re.I)


#: "send me the report now i've been waiting all week": the order and the grumble, run together.
_RUN_ON = re.compile(r"(?<![.!?,;:]) (?=(?:i've|i'm|i have|i am|we've|we're|it's) )|, (?=(?:you're|you are) )", re.I)
_FED_UP = re.compile(r"\b(?:sick of|fed up|annoyed|angry|furious|frustrat\w+|(?:doing|driving) (?:my head in|me (?:mad|crazy|nuts|up the wall)))\b", re.I)
_BLAMED = re.compile(r"\byou(?: people| guys| lot)? (?P<how>never|always|don'?t ever|keep) (?P<what>[^.!?]+)", re.I)


def _less_blame(text: str) -> str:
    """"you never answer my emails": what I noticed, and what would help, with no "you never"."""
    found = _BLAMED.search(text)
    if not found:
        return text
    what = re.split(r",? and (?=it'?s|that|i)", found["what"].strip(" ,"), flags=re.I)[0]
    if found["how"].lower() == "never":
        return f"Could you try to {what} when you can? It would really help me."
    return f"I've noticed that {'you often ' + what if found['how'].lower() != 'keep' else 'this keeps happening: ' + what}. Could we find another way?"


#: "You still haven't sent the report", "I need it now": the chasing said as what is missing and when it is wanted.
_NOT_SENT = re.compile(r"\byou (?:still )?(?:haven'?t|have not) (?:sent|given|emailed|shared|returned|forwarded)(?: me| us)? (?:the|that|my|our) ([\w ]{2,30}?)(?=[.!?,]|$)", re.I)
_NEED_NOW = re.compile(r"\bi (?:really )?need (?:it|this|that|them) (?:right )?(?:now|immediately|asap|today)\b[.!]*", re.I)


#: "You still haven't fixed the fence": the job said as not done yet, with a day asked for in place of the blame.
_NOT_DONE = re.compile(r"\byou (?:still )?(?:haven'?t|have not) (?P<did>[a-z]+(?:ed|t|n)) (?P<what>(?:the|that|my|our|this) [\w ]{2,30}?)(?: yet)?(?:,? and (?:it'?s|its|i'?m|im|that'?s) [^.!?]+)?(?=[.!?,]|$)", re.I)


def _job_chased(text: str) -> str:
    def said(m: re.Match) -> str:
        verb = "haven't" if re.search(r"[^s]s$", m["what"]) else "hasn't"
        return f"I noticed {m['what']} {verb} been {m['did'].lower()} yet. Could you let me know when you can get to it?"

    return _NOT_DONE.sub(said, text)


def _chased(text: str) -> str:
    made = _NOT_SENT.sub(lambda m: f"I haven't had the {m[1].strip()} yet", text)
    return _NEED_NOW.sub("Could you send it over today, please? It's quite urgent.", made)


#: "… or there's going to be a problem", "or else": the threat goes, the ask and its date stay.
_THREAT = re.compile(
    r"[,;]?\s*\b(?:or else\b[^.?!]*|(?:or|otherwise)\b[,]? (?:there(?:'?s| is| will be|'ll be)(?: going to be| gonna be)? [^.?!]*\b(?:problem|problems|trouble|consequences|issue|issues|hell to pay)\b"
    r"|i(?:'?ll| will| am going to|'?m going to) (?:have to |be forced to )?(?:report|complain|escalate|take|sue|cancel|leave|tell)\b)[^.?!]*)",
    re.I,
)


def polite(text: str) -> str:
    if (calm := _THREAT.sub("", text).strip(" ,;")) and calm != text.strip(" ,;"):
        return polite(calm)
    if (chased := _chased(_job_chased(text))) != text:
        return chased if re.search(r"\bthank", chased, re.I) else f"{_cap(chased)} Thank you."
    if (kinder := _less_blame(text)) != text:
        said = _cap(kinder[kinder.index("Could you try"):] if "Could you try" in kinder else kinder)
        return f"I've been finding this frustrating. {said}" if _FED_UP.search(text) else said
    text = _RUN_ON.sub(". ", text) if _ORDER.match(text) and is_verb(text.split()[0].lower()) else text
    out, rushed = [], False
    for sentence in re.split(r"(?<=[.!?])\s+", _softened(text.strip())):
        plain = _RUDE.sub("", sentence.strip().rstrip(".!"))
        calm = _RUSH.sub("", plain).strip(" ,")
        rushed = rushed or calm != plain
        out.append(_asked(calm, calm != plain))
    said = _cap(" ".join(o for o in out if o))
    return said if re.search(r"\bthank|\?$", said, re.I) else f"{said} Thank you."


#: A hard word on someone's work, and how it is said by a person who wants it put right.
_HARSH = dict(pair.split(":") for pair in (
    "sloppy:could do with a bit more care|terrible:isn't quite there yet|awful:isn't quite there yet|bad:needs some more work|rubbish:needs some more work|crap:needs some more work|garbage:needs some more work|horrible:isn't quite there yet|"
    "wrong:needs another look|boring:could be livelier|ugly:could look better|late:came in after the date we agreed|stupid:might need a rethink|useless:isn't working for us yet|confusing:was a little hard to follow|lazy:could use more effort|"
    "full of mistakes:has a few mistakes to put right|full of errors:has a few errors to put right|slow:is taking longer than we hoped|unacceptable:isn't what we agreed|pathetic:isn't what I hoped for|a mess:needs tidying up|a joke:isn't what I hoped for").split("|"))
_JUDGED = re.compile(rf"\b(?P<who>(?:your|the|this|that|it) ?(?:\w+ ?){{0,3}}?)(?: (?:is|was|looks|are|were)|(?<=\bit)'?s) (?:so |very |really |absolutely |such |total(?:ly)? |just |complete(?:ly)? )*(?P<how>{'|'.join(_HARSH)})\b", re.I)


def _softened(text: str) -> str:
    """"your work is sloppy, redo it": what is wrong said kindly, then the order as a sentence of its own."""
    made = _JUDGED.sub(lambda m: f"{m['who']} {_HARSH[m['how'].lower()]}", text)
    return re.sub(r",\s*(?:so |and |now )?(?=(?:re)?(?:do|write|make|fix|send|try|start|think|check|finish|clean|change|sort)\b)", ". ", made, flags=re.I) if made != text else text


def _asked(text: str, hurry: bool) -> str:
    when = " when you get a chance" if hurry else ""
    if hurry and re.search(r"\b(?:overdue|urgent|report|penalt\w+)\b", text, re.I):
        when = " as soon as you can"
    if not text:
        return ""
    if text.endswith("?"):
        return re.sub(r"^(?:can|will) you\b", "Could you please", text, flags=re.I)
    if want := re.match(r"(?:i want|i need|give me|gimme|get me) (?!you\b)(.+)", text, re.I):
        return f"Could I please have {want[1]}{when}?"
    found = _ORDER.match(text)
    if re.match(r"(?:don't|do not|stop|never)\b", text, re.I):
        rest = re.sub(r"^(?:don't|do not|never) ", "not ", text, flags=re.I)
        return f"Could you please {rest[0].lower()}{rest[1:]}{when}?"
    if found and is_verb(found["do"].lower()) and verb_first(found["do"].lower()) or found and found["do"].lower() in ("send", "call", "email", "answer", "reply", "help", "turn", "clean", "close", "open", "move", "check", "pay", "finish", "redo", "rewrite", "remake", "stop", "try", "do", "fix"):
        return f"Could you please {found['do'].lower()}{found['rest']}{when}?"
    return _stop(text)


_HEDGES = re.compile(
    r"\b(?:sorry(?: to (?:bother|ask)(?: you)?)?,? but|i'?m no expert,? but|i was (?:just )?wondering (?:if|whether)|i (?:just )?(?:think|feel like|feel that|guess|suppose|believe|reckon)(?: that)?(?=\s)|"
    r"in my opinion|if that makes sense|if you (?:want|like|don'?t mind|think so)|if that(?:'s| is) ok(?:ay)?|if possible|maybe|perhaps|possibly|probably|kind of|sort of|just|a (?:little )?bit|hopefully|somewhat)\b,?\s*", re.I)


def confident(text: str) -> str:
    made = _HEDGES.sub("", text.replace("’", "'"))
    made = re.sub(r"(?i)^\s*(?:you (?:could|can|would|might) )(send|share|call|check|help|reply|let|tell|give|review|confirm)\b([^.?!]*)\?", r"please \1\2.", made)
    if made != text:
        made = re.sub(r"\b(I|we|you|they|he|she|it) (?:could|might|may)(?= (?:be|have)\b)", r"\1 would", made, flags=re.I)
        made = re.sub(r"\b(we|i|you|they|it) (?:could|might|may)\b", r"\1 can", made, flags=re.I)
        made = re.sub(r"\bmight want to\b", "should", made, flags=re.I)
    made = re.sub(r"\bi would like to\b", "I want to", made, flags=re.I)
    made = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(made.split()))
    made = re.sub(r",(?=[.!?]|$)", "", made).strip(" ,")
    return _stop(_cap(re.sub(r"\bi\b", "I", made)))


_FRIENDLY = (("I am", "I'm"), ("it is", "it's"), ("cannot", "can't"), ("do not", "don't"), ("does not", "doesn't"), ("we are", "we're"), ("you are", "you're"), ("will not", "won't"), ("I will", "I'll"), ("we will", "we'll"), ("I have", "I've"), ("is not", "isn't"),
             ("Dear", "Hi"), ("regarding", "about"), ("assist", "help"), ("inform", "tell"), ("require", "need"), ("purchase", "buy"), ("Kind regards", "Thanks"), ("Yours sincerely", "Thanks"), ("therefore", "so"), ("however", "but"))


def _tidied(text: str) -> str:
    """The slips put right before the tone is changed, so a kinder line is not a misspelt one."""
    text = re.sub(r"\bits (?=(?:a|an|the|not|been|full|very|really|so|too|just|late|broken|ok|okay|fine|going|getting|hard|been|also|still|due)\b)", "it's ", text, flags=re.I)
    return mend(_TYPED_RE.sub(lambda m: _TYPED[m[1].lower()], text))[0]


#: Bad news as a form letter puts it, and as a person would.
_GENTLY = tuple((re.compile(p, re.I), r) for p, r in (
    (r"\b(?:your|the) application (?:was|has been) (?:rejected|unsuccessful|declined)\b", "Thank you for applying. I'm sorry to say your application wasn't successful this time"),
    (r"\b(?:do not|don't) (?:re-?apply|apply again) (?:for|within) ([\w ]+?)(?=[.!]|$)", r"You're welcome to apply again after \1"),
    (r"\b(?:your|the) request (?:was|has been|is) (?:denied|refused|rejected)\b", "I'm sorry, we can't agree to your request this time"),
))


def _eased(text: str) -> str:
    """Orders become requests; what is not an order stays, so "friendlier" is not only shorter words."""
    gentle = text
    for said, put in _GENTLY:
        gentle = said.sub(put, gentle)
    if gentle != text:
        return gentle
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    eased = [_asked(calm, calm != p.rstrip(".!")) if (calm := _RUSH.sub("", _RUDE.sub("", p.rstrip(".!"))).strip(" ,")) and _asked(calm, False).endswith("?") and not p.endswith("?") else p for p in parts]
    if eased == parts and re.search(r"\b(?:your order|shipped|will ship|delivery|booking|appointment|we got|received)\b", text, re.I):
        glad = text.strip()
        return f"Good news: {glad if glad.startswith('I ') else glad[:1].lower() + glad[1:]} We're so glad you chose us, and we're here if you need anything."
    if re.match(r"(?:your |the |this )?(?:payment|invoice|account|rent|bill)\b.*\boverdue\b", text, re.I):
        eased = [f"Just a friendly reminder that {eased[0][:1].lower()}{eased[0][1:]}", *eased[1:]]
    return f"{' '.join(eased)} Thanks so much." if eased != parts and not re.search(r"\bthank", text, re.I) else text


def casual(text: str) -> str:
    for stiff, easy in _FRIENDLY:
        text = re.sub(rf"\b{stiff}\b", lambda m, e=easy: e[0].upper() + e[1:] if m[0][0].isupper() else e, text, flags=0 if stiff[0].isupper() else re.I)
    return _stop(_cap(text))


_ASKS_IT = re.compile(r"^(?:(?:hello|hi|dear \w+)[,.]? )?(?:please )?(?:can|could|would|will|is|are|do|does|did|what|when|where|who|how|why|which)\b", re.I)


_TYPED = {"tmrw": "tomorrow", "tmr": "tomorrow", "2moro": "tomorrow", "tomoz": "tomorrow", "soz": "sorry", "sry": "sorry", "srry": "sorry", "cant": "can't", "wont": "won't", "dont": "don't", "didnt": "didn't", "im": "I'm", "ive": "I've", "msg": "message", "mtg": "meeting",
          "appt": "appointment", "tho": "though", "thru": "through", "abt": "about", "bc": "because", "cos": "because", "wanna": "want to", "gimme": "give me", "ppl": "people", "rn": "right now", "idk": "I do not know", "ty": "thank you", "np": "no problem", "l8r": "later", "l8": "late", "2nite": "tonight", "btw": "by the way", "fyi": "for your information"}
_TYPED_RE = re.compile(rf"\b({'|'.join(_TYPED)})\b", re.I)


def _spelt_out(text: str) -> str:
    """Typed shorthand as words, before the spelling pass guesses at it ("soz" is "sorry", not "so"). "mate" goes: a formal line has no use for it."""
    text = re.sub(r"^((?:hey|hi|hello|yo)) (?:mate|bro|dude|man|guys|buddy|hun|babe)\b", r"\1", text.strip(), flags=re.I)
    text = _TYPED_RE.sub(lambda m: _TYPED[m[1].lower()], text)
    text = re.sub(r",? (?:its|it's|it is) (?:really |very |quite )?(urgent|important|overdue)[.!]?$", r". It is \1", text, flags=re.I)
    sorry = re.search(r"[,.]? sorry[.!]?$", text, re.I)
    if sorry and len(text.split()) > 3:  # "can't make it tomorrow sorry"
        text = f"{text[:sorry.start()]}. I am sorry for the short notice" if re.search(r"\b(?:tomorrow|today|tonight)\b", text, re.I) else f"{text[:sorry.start()]}. I am sorry"
    return re.sub(r"(^|[.!?] |^(?:hey|hi|hello),? )(?=(?:can't|won't|didn't|don't|couldn't) (?:make|come|do|get|be|see|find|finish)\b)", r"\1I ", text, flags=re.I)


#: What someone says at work, and what goes in the email instead.
_AT_WORK = tuple((re.compile(p, re.I), r) for p, r in (
    (r"^(?:nah|nope|no)?[,.]? *(?:i )?can'?t do (?:that|it|this)[,.]? *(?:i'?m )?(?:way )?too busy\b\.?", "I'm afraid I can't take that on at the moment, as my workload is full. Could we look at another time, or decide what should come off my list first"),
    (r"^(?:i'?m |i am )?(?:so |well |dead |absolutely )?(?:chuffed(?: to bits| to pieces)?|over the moon|buzzing|stoked|made up|psyched)(?: that| to say)?,? (?=(?:i|we) )", "I am delighted to say that "), (r"\b(?:chuffed(?: to bits| to pieces)?|over the moon|buzzing|stoked)\b", "delighted"),
    (r"(?:^|(?<=[.,;!?] ))(?:its |it's )?been a (?=\w+ (?:few )?(?:days?|weeks?|months?|years?)\b)", "It has been a "), (r"\b(?:mad|mental|crazy|manic|hectic|nuts) (?=(?:few )?(?:days?|weeks?|months?|years?)\b)", "busy "), (r"\b(?:gutted)\b", "disappointed"), (r"\b(?:loads|tons|heaps) of\b", "many"), (r"\bkids\b", "children"), (r"\bmates?\b", "colleagues"),
    (r"\b(?:i )?got (?:swamped|slammed|snowed under)\b", "I have had a heavy workload"), (r"\bi(?:'m| am) (?:swamped|slammed|snowed under)\b", "I have a heavy workload at the moment"), (r"\b(?:my bad|my mistake)\b", "I apologise for the mistake"),
    (r"\b(?:thurs|thur)\b", "Thursday"), (r"\btues?\b", "Tuesday"), (r"\bweds?\b", "Wednesday"), (r"\bfri\b", "Friday"), (r"\bmon\b", "Monday"), (r"\bno worries\b", "that is no problem"), (r"\bfigure (?:it |this |that )?out\b", "resolve it"),
    (r"\b(?:messed|screwed) up\b", "made a mistake"), (r"\bis(?:n'?t| not) done yet\b", "is not finished yet"), (r"\bsend (it|this|that|them) (?=(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day)", r"send \1 on "), (r"^(hey|hi|hello),? so,? ", r"\1, "), (r",\s+(?:i'?ll |will )send\b", ". I will send"), (r"\basap\b", "as soon as possible"), (r"\bchecking in on\b", "following up on")))


#: Two whole sentences held by a comma ("I cannot come in, I am sick"); "if it rains, I will drive" is one.
_SPLICE = re.compile(r"(?P<one>(?:^|(?<=[.!?] ))(?:Hello, )?(?!(?:if|when|while|because|as|since|after|before|once|unless|although|though|until|whenever|even|whether|given|to|for|in|on|at|by|with)\b)(?:i|we|you|he|she|it|they|the|my|our|this|that)\b [^,.!?]{3,}), (?P<who>I|we|he|she|it|they)(?:(?='s\b)| (?=(?:am|is|are|was|were|will|would|have|has|had|can|cannot|could|do|did|should|may|need|think|\w+ed)\b))", re.I)


def formal(text: str) -> str:
    """The desk's formal pass, then the openers and questions a letter needs: "hey can u" is "Hello, could you"."""
    from tessellate.ai import composer_tidy

    text = _spelt_out(text)
    for pattern, put in _AT_WORK:
        text = pattern.sub(put, text)

    made = re.sub(r"\bdocs\b", "documents", mend(composer_tidy.formally(text))[0], flags=re.I)
    made = re.sub(r"^(hello|hi)[,.]? (?=\w)", "Hello, ", made, flags=re.I)
    made = re.sub(r",?\s+(thank you)[.]?$", r". Thank you.", made, flags=re.I)
    made = re.sub(r"^((?:Hello, )?)[Cc]an you\b", r"\1could you", made)
    made = re.sub(rf"\bback (?=(?:{WEEKDAY_ALT})\b)", "back on ", made)
    made = _SPLICE.sub(lambda m: f"{m['one']}. {m['who'].capitalize()} ", _SPLICE.sub(lambda m: f"{m['one']}. {m['who'].capitalize()} ", made))
    said = [f"{p.rstrip('.')}?" if _ASKS_IT.match(p) else p for p in re.split(r"(?<=[.!?])\s+", made)]
    return _stop(_cap(" ".join(said)))


# --- order and count ---------------------------------------------------------------------


def _items(text: str) -> list[str]:
    lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", x).strip() for x in text.split("\n") if x.strip()]
    found = lines if len(lines) > 1 else [p.strip() for p in re.split(r"\s*[,;]\s*(?:and\s+)?|\s+and\s+", text.strip().rstrip(".")) if p.strip()]
    return found if len(found) > 1 else text.split()


def _sorted(request: Request) -> str:
    items = _items(request.given)
    numbers = [re.fullmatch(r"-?[\d,]*\.?\d+", i) for i in items]
    key = (lambda i: float(i.replace(",", ""))) if all(numbers) else str.casefold
    if re.search(r"\b(?:shortest|by length)\b", request.low):
        key = len
    made = sorted(items, key=key, reverse=bool(re.search(r"\b(?:reverse|descending|z to a|z-a|largest first|highest first|biggest first)\b", request.low)))
    numbered = re.search(r"\bnumber(?:ed)?\b", request.low)
    return "\n".join(f"{n}. {i}" if numbered else f"- {i}" for n, i in enumerate(made, 1))


def _counted(text: str) -> str:
    solid = len(re.sub(r"\s", "", text))
    words, letters = len(re.findall(r"[\w'’-]+", text)), len(text)
    sentences = len(re.findall(r"[.!?]+(?:\s|$)", text)) or 1
    return f"**{words} word{'s' * (words != 1)}**, {letters} characters with spaces ({solid} without), in {sentences} sentence{'s' * (sentences != 1)}."


# --- phrases -----------------------------------------------------------------------------

_INTO = re.compile(r"\b(?:to|in|into) (?P<to>[a-z]+)\??$", re.I)
_SAY = re.compile(r"^(?:translate|how (?:do|would) (?:you|i|u) say|how to say|say|what is|whats|what's|what's the \w+ (?:word )?for)\s+", re.I)


_ASKS_WORDS = re.compile(r"\btranslat|\bhow (?:do|would|to) .*\bsay\b|^say\b")
#: "how to say sorry to my friend", "say something funny": what to say, in no other language.
_TO_SOMEONE = re.compile(r"\bsay\b.*\bwithout\b|\bhow (?:do|can|should) i say (?:no|sorry)\b(?! in\b)|\bsay\b.*\bto (?:my|your|an?|the|some\w+|her|him|them)\b|\bsay (?:something|anything)\b")


def _phrase(request: Request, before: str) -> str:
    """The words to be put in another language, without the asking round them."""
    said = request.given or _SAY.sub("", before)
    said = re.sub(r"[\"“”?.!]", "", said.lower().replace("’", "'")).strip()
    return re.sub(r"^this(?: phrase| sentence)?$", "", said)


_SAME_LANGUAGE = re.compile(r"\btone\b|\b(?:nicely|politely|kindly|gently)\b")


def _phrase_answer(held: dict, said: str, key: str, language: str) -> str:
    """A phrase the app holds, in the one language asked for, or in all it has."""
    shown, words = f"“{said[0].upper()}{said[1:]}”", held["phrases"][key]
    if not language:
        return f"{shown}:\n\n" + _in_each(held["languages"], words)
    if word := words[held["languages"].index(language)]:
        return f"{shown} in {language} is **{word}**."
    return f"I don't have {shown} in {language}. In the languages I do have it in:\n\n" + _in_each(held["languages"], words)


def _translated(request: Request) -> str | None:
    """A common phrase in another language; for anything longer, where the offline translator is."""
    if _SAME_LANGUAGE.search(asked_of(request)):
        return None  # "translate the tone of this" asks for other words in the same language
    from tessellate.ai.composer_reference import phrases

    held, low = phrases(), request.low
    found = _INTO.search(low)
    language = found["to"].title().replace("Mandarin", "Chinese") if found else ""
    known = language in held["languages"]
    if not known and (not _ASKS_WORDS.search(low) or _TO_SOMEONE.search(low)):
        return None
    said = _phrase(request, low[:found.start()] if found else low)
    key = said if said in held["phrases"] else held["also"].get(said, "")
    if key and (known or not language):
        return _phrase_answer(held, said, key, language if known else "")
    return _translator(held["languages"]) if said and re.search(r"\btranslat|\bsay\b", low) else None


def _in_each(languages: list[str], words: list) -> str:
    return "\n".join(f"- **{name}:** {word}" for name, word in zip(languages, words) if word)


def _translator(languages: list[str]) -> str:
    return ("I can't translate that one by rule. Whole sentences are for the offline translator: install “Translate offline” in Settings, [Packages](#/settings/packages), "
            f"then “Translate this” is in the menu of any passage you select.\n\nWithout it I know common phrases such as hello, thank you and where is the toilet, "
            f"in {join_items(languages)}.")


# --- the way in ----------------------------------------------------------------------------

_CORRECT = re.compile(r"\b(?:wrong with (?:this|my|the)|is (?:this|it)(?: sentence)? (?:correct|right|ok|grammatical\w*)|how should (?:it|this) be|(?:fix|check|correct)\b.*\b(?:grammar|spelling|sentence|this|mistakes?|typos?)|proof ?read|grammar|spelling mistakes?)\b", re.I)


def _why(changes: list[str]) -> str:
    listed = list(dict.fromkeys(changes))[:12]
    return "\n\nWhat changed:\n\n" + "\n".join(f"- {c[0].upper()}{c[1:]}" for c in listed) if listed else ""


#: Slips that read as words: the sound-alike in its place, and a past story kept in the past.
_SOUNDS = ((re.compile(r"\byou're (?=(?:fingers|toes|eyes|own|name|phone|car|house|help|time|email|message|work|order|head|hands)\b)", re.I), "your ", "“your” shows it belongs to you"),
           (re.compile(r"\blong weight\b", re.I), "long wait", "“wait” is the time, “weight” is how heavy"),
           (re.compile(r"\b(i|we|they) seen\b", re.I), r"\1 saw", "“saw”, not “seen”, with no “have”"),
           (re.compile(r"(\b(?:saw|went|was|were|had|told|found)\b[^.!?]*?\bso (?:i|we|they) )come\b", re.I), r"\1came", "the story is in the past, so “came”"),
           (re.compile(r"\bit were\b", re.I), "it was", "“it was”"))


def _by_ear(text: str, why: list[str]) -> str:
    for said, put, reason in _SOUNDS:
        made = said.sub(put, text)
        if made != text:
            text, why = made, why.append(reason) or why
    return text


def _corrected(request: Request) -> str:
    made, why = mend(request.given)
    why = list(why)
    made = _by_ear(made, why)
    if re.sub(r"[^\w']", "", made) == re.sub(r"[^\w']", "", request.given.replace("’", "'")):
        return "That reads as correct to me: the spelling and the common grammar slips are fine. My check is by rule, so an unusual slip could still get past it."
    if re.search(r"\bis (?:this|it)\b", request.low):
        return f"Not quite. It should be:\n\n> {made}{_why(why)}"
    return f"{made}{_why(why)}"


def simply(text: str) -> str:
    """Plainer words, then what the hard ones mean: a rule cannot retell it, a dictionary can open it up."""
    from tessellate.ai import composer_reference as reference
    from tessellate.ai import composer_write
    from tessellate.ai.common_words import WORDS

    made = composer_write.plainly(text)
    hard = [w for w in dict.fromkeys(re.findall(r"[a-z]{7,}", made.lower())) if w not in WORDS]
    meanings = []
    for word in hard:
        key, rows = reference.senses(word)
        if key and word.startswith(key[:-1]) and rows and len(meanings) < 5 and rows[0][1]:  # never the meaning of a word a letter away
            meanings.append(f"- **{key}**: {rows[0][1]}")
    return made + ("\n\nThe harder words:\n\n" + "\n".join(meanings) if meanings else "")


#: How a line about one's own work opens, and the stronger opening that claims no more than it says.
_WORK_VERBS = tuple((re.compile(rf"^(?:{a})\b", re.I), b) for a, b in (
    (r"did the (?=rota|schedule|timetable)", "Organised the "), (r"did the", "Looked after the"), (r"did", "Carried out"), (r"helped (?=new|the new)", "Supported "), (r"helped", "Helped"),
    (r"sorted(?: out)?", "Resolved"), (r"dealt with", "Handled"), (r"looked after", "Managed"), (r"made", "Produced"), (r"worked on", "Delivered work on"), (r"was in charge of", "Led"), (r"answered", "Handled"),
    (r"showed", "Trained"), (r"served", "Served")))


def _strengthened(text: str) -> str | None:
    """"I did the rota and helped new staff": one line each, opening on what was done."""
    parts = [p.strip(" .") for p in re.split(r",\s*(?:and )?|\s+and (?=(?:i |also )?\w+(?:ed|id)\b)|\.\s+", text.strip(" .")) if p.strip(" .")]
    lines = []
    for part in parts:
        part = re.sub(r"^(?:and )?(?:i )?(?:also )?", "", part, flags=re.I)
        for said, put in _WORK_VERBS:
            if said.search(part):
                part = said.sub(put, part, count=1)
                break
        lines.append(f"- {_cap(part)}")
    if not lines:
        return None
    return "\n".join(lines) + "\n\n*Add a number where you have a true one: how many people, how often.*"


def _passes() -> tuple:

    return (
        (r"\b(?:cv|resume|résumé)\b|\bsounds? (?:a bit )?(?:flat|weak|boring|dull)\b", lambda r: _strengthened(r.given)),
        (r"\bcapitali[sz]|\bcapital letters? (?:where|properly|right)|\bsentence case\b", lambda r: _capitalised(r.given)),
        (r"\bpolite|\bnic(?:e|er|ely)\b|\bkinder\b|\bless (?:rude|harsh|blunt|angry|aggressive)\b|\bsoft(?:er|en)\b|\bgentl(?:er|y)\b", lambda r: polite(_tidied(r.given))),
        (r"\b(?:into|as|to) a question\b", _asked_as),
        (r"\bopposite\b|\bantonyms?\b", _turned),
        (r"\b(?:longer|expand|lengthen|more detail(?:ed)?|elaborate|flesh)\b", _longer),
        (r"\bfunn(?:y|ier)\b|\bhumou?rous\b|\bwitt(?:y|ier)\b", _funnier),
        (r"\b(?:persuasive|convincing|compelling)\b", lambda r: _persuasive(_tidied(r.given))),
        (r"\b(?:exciting|lively|livelier|punchier|punchy|catchy|catchier|funnier|funny|engaging|interesting|vivid|creative)\b", _livelier),
        (r"\bconfident|\bassertive|\bstronger\b|\bless (?:hesitant|unsure)\b", lambda r: confident(_tidied(r.given))),
        (r"\b(?:friendl(?:y|ier)|warmer)\b", lambda r: casual(_eased(_tidied(r.given)))),
        (r"\bpast tense\b|\bin the past\b", lambda r: _stop(_cap(re.sub(r"\bi\b", "I", to_past(r.given))))),
        (r"\b(?:casual|friendl(?:y|ier)|informal|relaxed|warmer|less formal)\b", lambda r: casual(_tidied(r.given))),
        (r"\b(?:formal|professional|business)\b|\bboss (?:would|will|can) accept\b", lambda r: formal(r.given)),
        (r"\b(?:alphabetical|alphabeti[sz]e|sort|in order|ascending|descending|numerical)\b", _sorted),
        (r"\b(?:how many (?:words|letters|characters)|word count|count the (?:words|letters))\b", lambda r: _counted(r.given)),
        (r"\b(?:bullets?|bullet points?|a list|checklist)\b", lambda r: _bulleted(r.given)),
        (r"\b(?:summari[sz]e|summary|sum up|sum this up|tl;?dr|main points?|key points?|gist)\b", lambda r: _summed(r.given)),
        (r"\b(?:short(?:er|en)|concise|(?:less|too) wordy|wordiness|fewer words|to the point|snappier|condense|trim|cut|brief(?:er)?|tighten)\b", lambda r: _tight(r.given)),
        (r"\b(?:upper ?case|capitals|all caps)\b", lambda r: r.given.upper()),
        (r"\blower ?case\b", lambda r: r.given.lower()),
        (r"\btitle case\b", lambda r: _titled(r.given)),
        (r"\b(?:reverse|backwards)\b", lambda r: r.given[::-1]),
        (r"\b(?:explain|simpl\w+|plain(?:er)?|easier|what does this mean|clearer|eli5)\b", lambda r: simply(r.given)),
        (_CORRECT.pattern, _corrected),
        (r"\b(?:rewrite|reword|rephrase|paraphrase|improve|better|edit|polish|fix|flow)\b", _improved),
    )


def _capitalised(text: str) -> str:
    """A capital for each sentence, for I, for days and months, and for every place and person the reference names."""
    from tessellate.ai import composer_reference as reference
    from tessellate.ai.composer_draft_letters import proper

    words = text.split()
    at = 0
    while at < len(words):
        for size in (3, 2, 1):
            said = re.sub(r"[^a-z' -]", "", " ".join(words[at:at + size]).lower())
            if len(said) > 3 and len(said.split()) == size and (name := reference.name_of(said)):
                words[at:at + size] = [n + re.sub(r"[\w'-]", "", w) for n, w in zip(name.split(), words[at:at + size])]
                at += size - 1
                break
        at += 1
    return " ".join(_stop(_cap(s)) for s in re.split(r"(?<=[.!?])\s+", proper(" ".join(words))))


def _titled(text: str) -> str:
    small = {"a", "an", "the", "and", "or", "but", "of", "in", "on", "at", "to", "for", "with", "by"}
    return " ".join(w if i and w.lower() in small else w[:1].upper() + w[1:] for i, w in enumerate(text.split()))


def _bulleted(text: str) -> str:
    from tessellate.ai import composer_reword_shape

    if made := composer_reword_shape.listed(text):
        return made
    parts = [p.strip(" .") for p in re.split(r"(?:[,;]\s*(?:and\s+)?|\s+and\s+|[.]\s+)(?:then\s+|also\s+)?(?=(?:\w+)\b)|\n+", text) if p and p.strip(" .")]
    parts[0] = re.sub(r"^(?:we|i|you) (?:need|have|want) (?:to )?(?=\w)", "", parts[0], flags=re.I) if parts else ""
    from tessellate.ai import composer_write

    prose = max((len(p.split()) for p in parts), default=0) > 9
    return composer_write.to_bullets(text) if prose or len(parts) < 2 else "\n".join(f"- {p[0].upper()}{p[1:]}" for p in parts if p)


def _summed(text: str) -> str:
    from tessellate.ai import composer_write

    said = composer_write.sentences(text)
    if not 3 <= len(said) <= 12:  # a long text keeps the desk's own summary, by what the whole is most about
        made = composer_write.summary_of(text)
        return made if made and len(made) <= 0.9 * len(text) else _tight(text)
    keep = max(2, round(len(said) * 0.6))
    ranked = sorted(range(len(said)), key=lambda i: (-_weight(said[i], i), i))[:keep]
    return " ".join(_tight(said[i]) for i in sorted(ranked))


#: What a reader would miss if it were gone: what was decided, by when, how much, and who disagreed.
_POINTS = (r"\b(?:decided|voted|agreed|approved|will|must|plans? to|announced|found|because|result\w*)\b", r"\d", r"\b(?:but|however|worried|against|concern\w*|oppos\w*|although|risk\w*|problem\w*|disagree\w*|divided|fear\w*)\b",
           r"\b(?:january|february|march|april|june|july|august|september|october|november|december|(?:mon|tues|wednes|thurs|fri)day|next (?:week|month|year))\b")


def _weight(sentence: str, at: int) -> float:
    return sum(bool(re.search(p, sentence, re.I)) for p in _POINTS) + (3 if at == 0 else 0) - len(sentence.split()) / 60


#: What says only that something is about to be said. Dropped from the front of a sentence.
_THROAT = re.compile(
    rf"{_S}(?:(?:i am|i'm) (?:just )?reaching out(?: to you)?(?: today)? (?:in order )?to (?:let you know|inform you|tell you|say)(?: that)?,? |i (?:just )?(?:wanted|want|would like|wish) to (?:reach out(?: to you)?|write|get in touch|touch base|let you know|say|inform you)(?: (?:to|and|in order to|so as to|just to) (?:let you know|say|tell you|inform you))?(?: that)?,? |"
    r"(?:i am|i'm) (?:just )?(?:writing|emailing|reaching out|getting in touch)(?: to you)?(?: today)?(?: in order)? to (?:let you know|inform you|tell you|say)(?: that)?,? |i(?: just)? (?:wanted|want) to let you know that |"
    r"(?:please (?:be advised|note|be aware)|it (?:should|must) be noted|it is (?:important|worth) (?:to note|noting)|as you (?:may|might|probably) (?:already )?know|i would like to (?:point out|say|mention))(?: that)?,? )", re.I)
_PADDED = tuple((re.compile(p, re.I), r) for p, r in (
    (r"(?:\b(?:i am|we are|you are|they are)|\b(?:i|we|you|they)'(?:m|re)) not (?:going to be )?able to (?=\w)", lambda m: f"{m[0].split()[0].split(chr(39))[0]} can't "), (r"\bcan't make it to\b", "can't make"), (r"\b(?:the|our) ([\w-]+) (?:that|which) (?:is|was|has been) (?:currently )?(?:scheduled|planned|due|arranged|booked) for ((?:tomorrow|today|this)(?: morning| afternoon| evening)?)\b", lambda m: f"{m[2]}'s {m[1]}"), (r"\b(?:that is|which is|that's|that was|which was) (?:currently )?(?:scheduled|planned|due|arranged|booked)(?: to take place)?(?: for| on)? (?=(?:tomorrow|today|next|this|mon|tue|wed|thu|fri|sat|sun))", ""),
    (r"\bunfortunately,? (?=not\b)|(?<=will )unfortunately |(?<=we )unfortunately ", ""), (r",? (?:as|that) (?:was |had been )?(?:previously|originally) (?:planned|arranged|scheduled|agreed)\b", ""),
    (r"\b(?:are|is|am) not able to\b", "can't"), (r"\b(?:were|was) not able to\b", "couldn't"), (r"\bwill not be able to\b", "can't"), (r"\bwill be able to\b", "can"), (r"\bhave made the decision to\b", "have decided to"),
    (r"\bat (?:this|the present|the current) (?:point in time|moment in time|moment|time)\b,? ?", "now "), (r"\boffer you a refund\b", "refund you"), (r"\bin the event that\b", "if"), (r"\bin spite of the fact that\b", "although"),
    (r"\b(?:due to|because of|owing to|in light of) the fact that\b", "because"), (r"\bthe reason (?:why )?(.{3,40}?) is (?:because|that)\b", r"\1 because"), (r"\bif it (?:is|would be) (?:at all )?possible\b,? ?", ""), (r"\b(?:as soon as (?:you )?possibl[ey](?: can)?|at your earliest convenience)\b", "soon"),
    (r"\bin order to be able to\b", "to"), (r"\bon a (daily|weekly|monthly|yearly) basis\b", lambda m: {"daily": "every day", "weekly": "every week", "monthly": "every month", "yearly": "every year"}[m[1].lower()]),
    (r"\b(?:will |would )?(?:need|have) to make sure (?:that )?(you|we|they|i) \b", r"must "), (r"\bmake sure that\b", "make sure"), (r"\bwill need to\b", "need to"), (r"\ba (?:large|great|high) (?:number|amount) of\b", "many"), (r"\bthe majority of\b", "most"),
    (r"\bin the near future\b", "soon"), (r"\bfor the purpose of\b", "for"), (r"\bwith regards? to\b|\bin relation to\b|\bwith respect to\b", "about"), (r"\bhas the ability to\b", "can"), (r"\bprior to\b", "before"), (r"\bsubsequent to\b", "after"),
    (r"\bthank you very much\b", "thank you"), (r"\b(?:absolutely|completely|totally|extremely|incredibly) (?=\w)", ""), (r"\bwhether or not\b", "whether"), (r"\b(?:both|each) and every\b", "every"), (r"\bcome to the conclusion\b", "conclude"), (r"\bgive consideration to\b", "consider"),
    (r"\bthere (?:is|are) (\w+ \w+) (?:that|who) (?=\w)", r"\1 "), (r"\bin my (?:personal )?opinion,? ", ""), (r"\bi think that\b", "I think"),
))


def _tight(text: str) -> str:
    """The same said in fewer words: the throat-clearing, then the padding, then the desk's own pass."""
    from tessellate.ai import composer_write

    made = _THROAT.sub("", text.strip())
    for pattern, put in _PADDED:
        made = pattern.sub(put, made)
    made = re.sub(r"\bnow,? (?=(?:we|i|you|they) )", "", made, count=1, flags=re.I) if re.match(r"now\b", made, re.I) else re.sub(r"(?<=[,\s])now,? (?=(?:we|i|they) (?:can't|have|are|will)\b)", "", made, flags=re.I)
    made = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(made.split(" "))).replace(",,", ",").strip(" ,")
    return _cap(composer_write.shorter(made) or made)


# --- into a question, livelier -----------------------------------------------------------

_HELPS = r"am|is|are|was|were|can|could|will|would|should|must|have|has|had|did|do|does|may|might"


def to_question(text: str) -> str | None:
    """"you are coming on Friday" as "Are you coming on Friday?": the helper goes first, or "do" is put in."""
    said = text.strip().rstrip(".!? ")
    if _ASKS_IT.match(said):
        return _cap(said) + "?"
    said = re.sub(r"^(i|you|he|she|it|we|they)'(m|re|s|ll|ve)\b", lambda m: f"{m[1]} { {'m': 'am', 're': 'are', 's': 'is', 'll': 'will', 've': 'have'}[m[2].lower()]}", said, flags=re.I)
    if found := re.match(rf"((?:the |my |your |our |his |her |their |a |an )?[\w'-]+(?: [\w'-]+)??) ({_HELPS})(n't)? (.+)$", said, re.I):
        return f"{found[2].capitalize()}{found[3] or ''} {_mid(found[1])} {found[4]}?"
    return _done(said)


def _mid(subject: str) -> str:
    """A subject moved off the start of its sentence: "The shop" as "the shop", "I" and a name as they are."""
    if subject.lower() == "i":
        return "I"
    return subject[0].lower() + subject[1:] if re.match(r"(?:the|my|your|our|his|her|their|a|an|you|he|she|it|we|they|this|that)\b", subject, re.I) else subject


def _done(said: str) -> str | None:
    """A plain verb asks with "do": "she likes tea" as "Does she like tea?"."""
    found = re.match(r"((?:i|you|we|they|he|she|it|(?:the|my|your|our) \w+)) (\w+)(.*)$", said, re.I)
    if not found:
        return None
    base = base_of(found[2])
    past = next((k for k, v in irregular().items() if v == found[2].lower() and k != v), "")
    if not (base or past):
        return None
    lead = "Did" if past else "Does" if found[2].lower() != base else "Do"
    return f"{lead} {_mid(found[1])} {past or base}{found[3]}?"


def _asked_as(request: Request) -> str:
    parts = [to_question(s) for s in re.split(r"(?<=[.!?])\s+", request.given.strip())]
    return " ".join(p for p in parts if p) or f"{_stop(request.given.strip()).rstrip('.')}, is that right?"


def _turned(request: Request) -> str:
    """Each word the dictionary lists an opposite for, turned round: "the room was hot" is "the room was cold"."""
    from tessellate.ai import composer_reference as reference

    def turn(found: re.Match) -> str:
        word = found[0].lower()
        key, rows = reference.senses(word) if len(word) > 2 and word not in _SMALL else ("", [])
        away = next((row[4] for row in rows if row[4] and row[0] in ("adjective", "adverb", "verb")), "") if key == word else ""
        return (away.capitalize() if found[0][0].isupper() else away) if away and " " not in away else found[0]

    made = re.sub(r"[A-Za-z]+", turn, request.given)
    return _stop(_cap(made)) if made != request.given else f"The dictionary lists no opposite for a word in that, so the plainest way is to deny it: “It is not true that {_mid(request.given.strip().rstrip('.'))}.”"


_SMALL = frozenset("the and was were are for but not has had have been with from this that they she him her his its our your you out into onto over under all any some there here then than when what who how".split())


def _longer(request: Request) -> str:
    """Room to grow, not padding: what is said stays, and each gap asks for something only the writer knows."""
    made = _stop(_cap(mend(request.given)[0].strip()))
    return (f"{made} [Say why, in one sentence.] For example, [one time this was true, with where and when]. "
            f"[What it was like: something seen, heard or felt.] That is why [what you want the reader to take from it].\n\nThe gaps are yours to fill, so nothing here is made up. With a model connected in Settings, [Models](#/settings/models) I can write it out in full.")


def _funnier(request: Request) -> str:
    made = _stop(_cap(mend(request.given)[0].strip()))
    bare = made.rstrip(".!")
    return (f"A few ways to land it:\n\n- {made} In my defence, so was everyone who left after me.\n- {bare}, which is a bold choice for someone with my record.\n- Breaking news: {_mid(bare)}. Sources close to the scene are not surprised.\n\n"
            "Funniest is usually the true detail, so swap in what really happened.")


_CLAIM = re.compile(r"^(?P<who>we|you|i|they|\w+(?: \w+){0,3}) (?P<verb>should|need to|must|ought to) (?P<deed>.+?),? (?:because|since|as) (?P<why>.+?)[.!]?$", re.I)


def _persuasive(text: str) -> str:
    """A claim and its reason in the order that wins people: the trouble, the ask, what it costs to wait. No figure is made up."""
    found = _CLAIM.match(text.strip())
    if not found:
        return f"{_stop(_cap(confident(text)))}\n\nTo win people over, open with the problem they already feel, give one reason with a number you can back up, and end on one small thing to say yes to. Give me the reason in the form “we should … because …” and I'll build it."
    why, deed, who = found["why"].strip(), found["deed"].strip(), found["who"]
    return (f"Right now, {why[:1].lower() if not why.startswith('I ') else 'I'}{why[1:]}, and that costs us a little every day. {_cap(who)} should {deed} so that stops. Every week we wait, we pay for the problem again, so let's decide now.\n\n"
            "If you have a figure, such as the hours or money lost, put it straight after the first sentence: it will do more than any wording.")


def _livelier(request: Request) -> str:
    """What a rule can do for a dull line, and an honest word on the rest: new facts would be made up."""
    made = _tight(request.given)
    made = re.sub(r"^(we|i) have (a|an|some)?\s*(new .+?)([.!]?)$", lambda m: f"Our {m[3]} is here." if m[1].lower() == "we" else f"My {m[3]} is here.", made, flags=re.I)
    made = re.sub(r"^(.+?) (?:is|are) now (available|open)([.!]?)$", r"Now \2: \1.", made, flags=re.I)
    return (f"{_stop(made)}\n\nThat is as far as a rule should go, since colour comes from detail only you have. Add one thing a reader could see, taste or count, and end on what to do next: “Come and try it on Friday.” "
            "With a model connected in Settings, [Models](#/settings/models) I can write you several versions.")


#: One clause said from its other end: "A led to B" is "B came from A".
_FROM_THE_END = (
    (re.compile(r"^(?P<a>[^,.;]+?) (?:led to|resulted in|gave rise to|brought about) (?P<b>[^;.]+)[.]?$", re.I), "{b} came from {a}."),
    (re.compile(r"^(?P<a>[^,.;]+?) (?:causes|leads to|results in) (?P<b>[^;.]+)[.]?$", re.I), "{b} can come from {a}."),
    (re.compile(r"^(?P<a>[^;.]+?),? because (?!of\b)(?P<b>[^;.]+)[.]?$", re.I), "{b}, so {a}."),
    (re.compile(r"^(?:although|though|even though) (?P<a>[^;.,]+), (?P<b>[^;.]+)[.]?$", re.I), "{a}, but {b}."),
    (re.compile(r"^if (?P<a>[^;.,]+), (?P<b>[^;.?]+)[.]?$", re.I), "{b} if {a}."),
)


def _recast(text: str) -> str:
    from tessellate.ai import composer_write

    for pattern, form in _FROM_THE_END:
        if found := pattern.match(mend(text)[0].strip()):
            return _cap(composer_write.plainly(form.format(a=_mid(found["a"].strip()), b=_mid(found["b"].strip()))))
    return ""


def _improved(request: Request) -> str:
    from tessellate.ai import composer_write

    if re.search(r"\bparaphrase|\breword|\brephrase|\bin other words\b", request.low) and (turned := _recast(request.given)):
        return turned
    made = composer_write.shorter(composer_write.plainly(mend(request.given)[0])) or mend(request.given)[0]
    return _stop(_cap(made))


def _given_after(request: Request) -> str:
    """Text named with no colon: "make send me the file more polite" is rare, "fix the grammar in he go home" is not."""
    found = re.search(r"\b(?:grammar|spelling|sentence|words?) (?:in|of|is|are in|are)\s+(.{6,})$", request.text, re.I)
    return found[1].strip() if found else ""


_LIMIT = re.compile(r"\b(?:under|in|within|max(?:imum)? of|no more than|less than|fewer than) (\d{1,3}) words\b|\b(\d{1,3}) words or (?:less|fewer)\b")
_GREETING = re.compile(r"^(?:hi|hello|hey)(?: there| all| everyone)?[,!.]? +", re.I)
_PREAMBLE = re.compile(r"\bi (?:just )?wanted to (?:quickly |just )?(?:say|let you know|tell you)(?: that)? +", re.I)


def _within(made: str, asked: str) -> str:
    """Cut further when a number of words was given and the first pass did not reach it: the greeting and the run-up go."""
    if not (found := _LIMIT.search(asked)) or len(made.split()) < int(found[1] or found[2]):
        return made
    return _cap(_PREAMBLE.sub("", _GREETING.sub("", made)))


def asked_of(request: Request) -> str:
    """The asking without the text it brought: the reader takes "for a child of 8" off `low`, so the typed words are read."""
    return " ".join(request.raw.lower().replace(request.given.lower(), " ").split())


def answer(request: Request) -> str | None:
    from dataclasses import replace

    if (made := _translated(request)) is not None:
        return made
    given = request.given or _given_after(request)
    if request.opener == "which" and not re.search(r"\b(?:correct|right|grammar\w*)\b", request.low):
        return None  # "which one is longer: the budget or the trip" weighs two things: nothing to make longer
    if len(given) < 3 or len(given) > 20000:
        return None
    request = replace(request, given=given)
    asked = asked_of(request)
    for pattern, change in _passes():
        if re.search(pattern, asked, re.I):
            made = _within(change(request).strip(), asked)
            if made and re.sub(r"\W", "", made) == re.sub(r"\W", "", request.given) and change is not _corrected:
                return f"{made}\n\nThat is already plain and short, so I left it as it is. A model, connected in Settings, [Models](#/settings/models), can recast it in new words."
            return made or None
    return None
