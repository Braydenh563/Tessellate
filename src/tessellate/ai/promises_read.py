"""What a note says somebody owes somebody: one sentence in, promises out, with no model.

"I told Lena I'd send her two case studies" is a task with a person on the other end, and it is almost never
written as a tick box. This module reads the plain sentences people do write, both ways round:

- **mine**, what the person owes: "I'll get back to Priya with an estimate", "I promised Tom the figures",
  "I owe Mum a call", "Borrowed Dan's drill", "Dan needs the drill back by Saturday";
- **theirs**, what is owed to them: "Priya to share the list", "She'll send dates", "Still waiting on Tom for the
  budget", "Tom hasn't replied about the invoice", "Lent Marcus the lamp".

and the sentences that end one: "Sent Priya the scope", "Tom approved the invoice", "Got the dates from Lena".

Two rules keep it quiet. **A promise has a person on the other end**: "I need to write the copy" is a task, and
Tasks has it. **Only verbs that hand something over count** after "will" (`_GIVE`), so "Marcus will be forty" says
nothing. What a promise means across notes (the same one again, settled, gone quiet) is `ai/promises.py`'s.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from tessellate.ai import common_words, recognise, tag_stem

MINE = "mine"
THEIRS = "theirs"

#: One sentence is read up to here: every pattern below is bounded by it.
_MAX_SENTENCE = 320
_MAX_WHAT = 110

#: People who go by what they are. "the landlord", "my sister", and Mum and Dad with no article at all.
_ROLES = (
    "landlord|landlady|plumber|electrician|builder|decorator|gardener|cleaner|garage|mechanic|dentist|doctor|gp|surgery|"
    "vet|nurse|school|nursery|teacher|tutor|lecturer|supervisor|professor|bank|accountant|solicitor|lawyer|agent|agency|"
    "letting agent|estate agent|council|insurers?|insurance|boss|manager|client|team|recruiter|editor|publisher|designer|"
    "developer|neighbours?|neighbors?|brother|sister|son|daughter|wife|husband|partner|girlfriend|boyfriend|flatmate|"
    "housemate|roommate|cousin|aunt|uncle|gran|grandma|grandad|parents|mum|mom|dad|coach|vendor|supplier|courier"
)
_NAME = r"[A-Z][a-zà-öø-ÿ]+(?:[-'’][A-Z][a-zà-öø-ÿ]+)?(?: (?!I\b)[A-Z][a-zà-öø-ÿ]+(?:[-'’][A-Z][a-zà-öø-ÿ]+)?)?"
_WHO = rf"(?:(?:[Tt]he|[Mm]y|[Oo]ur) (?:{_ROLES})|[Mm]um|[Mm]om|[Dd]ad|{_NAME})"
_PRONOUN = r"(?:he|she|they|He|She|They)"
_THEM = r"(?:him|her|them)"
_SUBJECT = rf"(?P<who>{_WHO}|{_PRONOUN})"
_OBJECT = rf"(?P<who>{_WHO}|{_THEM})"

#: What a person hands over when they say they will. Anything else after "will" is news about them.
_GIVE = (
    "send|share|give|bring|get back|come back|get|confirm|check|reply|respond|answer|call|ring|phone|text|email|message|"
    "introduce|book|review|approve|sign off|sign|write|draft|pay|return|let|look into|look at|look over|find out|find|fix|"
    "test|order|pick up|drop off|drop|forward|arrange|organise|organize|sort out|sort|update|show|help|lend|post|print|"
    "prepare|finish|deliver|make|cook|collect|chase|ask|tell|remind|invite|invoice|refund|transfer|buy|read|proofread|"
    "speak to|talk to|put together|follow up|set up|circulate|upload|add|cover|take|move|cancel|schedule|provide|supply|"
    "submit|file|repair|replace|measure|quote|estimate|decide"
)
_DO = rf"(?P<verb>{_GIVE})\b"
_SOON = r"(?:(?:also|probably|definitely|then|now|still|just|finally|try to|try and|have to|need to) )?"

_WILL = (
    r"(?:'ll|’ll| will| is going to| are going to| has to| have to| needs to| need to| promised to| agreed to|"
    r" offered to| is meant to| are meant to| is supposed to| are supposed to| was going to| were going to|"
    r"(?: has| have)? (?:said|says) (?:that )?(?:he|she|they)(?:'d|’d|'ll|’ll| would| will| can| could)|"
    r" (?:he|she|they)(?:'d|’d|'ll|’ll))"
)
_I_WILL = (
    r"(?:I(?:'ll|’ll| will|'m going to|’m going to| am going to| need to| have to| must|'ve got to|’ve got to| promised to|"
    r" agreed to| offered to| said (?:that )?I(?:'d|’d|'ll|’ll| would| will))|"
    r"(?:Need to|Must|Have to|Remember to|Don't forget to|Don’t forget to|Said I'd|Said I’d|Promised to|Agreed to|Offered to))"
)
_I_TOLD = (
    rf"(?:I(?:'ve|’ve| have)? )?(?:told|promised|assured|Told|Promised|Assured) {_OBJECT} (?:that )?"
    r"I(?:'d|’d|'ll|’ll| would| will)"
)


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


#: The sentences that make a promise: (side, pattern, how the thing reads). The first that fits is the reading, so
#: the exact ones come first. `verb` and `rest` make the thing; a rule with `say` says its own verb.
_MAKES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (MINE, _rx(rf"^{_I_TOLD} {_SOON}{_DO}(?P<rest>.*)"), ""),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Pp]romised {_OBJECT} (?P<rest>(?!to\b|that\b|I\b).+)"), "send"),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Pp]romised (?P<rest>.+?) to {_OBJECT}\b"), "send"),
    (MINE, _rx(rf"^(?:I )?(?:still )?(?:[Oo]we|[Ss]till owe) {_OBJECT} (?P<rest>.+)"), "owe"),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Bb]orrowed (?P<who>{_WHO})['’]s? (?P<rest>.+)"), "give back"),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Bb]orrowed (?P<rest>.+?) (?:from|off) {_OBJECT}\b"), "give back"),
    (MINE, _rx(rf"\b{_SUBJECT} (?:needs|need|wants|want|would like) (?:his|her|their|the|my|that) (?P<rest>[^,.;]+?) back\b(?P<tail>.*)"), "give back"),
    (MINE, _rx(rf"\b{_SUBJECT} (?:(?:has|have) )?(?:asked|needs|need|wants|want) me to {_DO}(?P<rest>.*)"), ""),
    (MINE, _rx(rf"\b{_SUBJECT} (?:(?:has|have) )?asked me for (?P<rest>.+)"), "send"),
    (THEIRS, _rx(rf"^(?:I )?(?:{_I_WILL} )?[Cc]hase (?:up )?(?P<rest>(?!up\b|with\b|{_WHO}).+?) (?:from|with) {_OBJECT}\b"), "send"),
    (MINE, _rx(rf"^(?:\w+ )?{_I_WILL} {_SOON}{_DO}(?P<rest>.*)"), "find-who"),
    (THEIRS, _rx(rf"\b{_SUBJECT} (?:(?:has|have) )?promised (?:me|us) (?P<rest>.+)"), "send"),
    (THEIRS, _rx(rf"\b{_SUBJECT} (?:still )?(?:owes|owe) (?:me|us) (?P<rest>.+)"), "owe"),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Ll]ent (?P<rest>.+?) to {_OBJECT}\b"), "give back"),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Ll]ent {_OBJECT} (?P<rest>.+)"), "give back"),
    (THEIRS, _rx(rf"\b{_SUBJECT} (?:(?:has|have) )?borrowed (?:my|our) (?P<rest>.+)"), "give back"),
    (THEIRS, _rx(rf"\b[Ww]aiting (?:on|for) {_OBJECT} to (?P<verb>[a-z]+(?: back| up| off| out)?)\b(?P<rest>.*)"), ""),
    (THEIRS, _rx(rf"\b[Ww]aiting (?:on|for) (?P<who>{_WHO})['’]s (?P<rest>.+)"), "send"),
    (THEIRS, _rx(rf"\b[Ww]aiting (?:on|for) {_OBJECT}(?: (?:for|about|with|on) (?P<rest>.+))?(?=$|[.,;])"), "waiting"),
    (THEIRS, _rx(rf"\b[Ww]aiting (?:on|for) (?P<rest>.+?) (?:from|off) {_OBJECT}\b"), "send"),
    (THEIRS, _rx(rf"\b[Ww]aiting to hear (?:back )?from {_OBJECT}(?: (?:about|on) (?P<rest>.+))?"), "reply"),
    (THEIRS, _rx(rf"\b{_SUBJECT} (?:still |just )?(?:has|have|had|did)(?:n't|n’t| not) (?:yet |even )?(?P<verb>[a-z]+(?: back| off)?)\b(?P<rest>.*)"), "not-yet"),
    (THEIRS, _rx(rf"^(?:Need to |Must )?[Cc]hase {_OBJECT}(?: (?:for|about|on|re|up) (?P<rest>.+))?"), "reply"),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Aa]sked {_OBJECT} for (?P<rest>.+)"), "send"),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Aa]sked {_OBJECT} to {_DO}(?P<rest>.*)"), ""),
    (THEIRS, _rx(rf"\b{_SUBJECT}{_WILL} {_SOON}{_DO}(?P<rest>.*)"), ""),
    (THEIRS, _rx(rf"^(?P<who>{_WHO})(?: and {_NAME})? to {_DO}(?P<rest>.*)"), ""),
)
#: On a list line any verb is an action: "Tom to rethink the footer".
_LISTED = _rx(rf"^(?P<who>{_WHO})(?: and {_NAME})?(?: to|:) (?P<verb>[a-z]+)\b(?P<rest>.*)")
#: A list line that opens on the verb is mine: "Email Tom about the invoice".
_LISTED_MINE = re.compile(rf"^(?P<verb>{_GIVE})\b(?P<rest>.*)", re.IGNORECASE)

#: Who the thing is for, inside the words after the verb: "Priya the scope", "the launch email for Priya".
_DIRECT = _rx(rf"^\s*(?:back )?(?:to |with |on )?{_OBJECT}(?=$|[\s.,;'’])")
_INDIRECT = _rx(rf"\b(?:to|for|with|from|about) {_OBJECT}(?=$|[\s.,;])(?!\s+[A-Z])")

#: The past of giving, which ends a promise, and the past of things arriving.
_GAVE = (
    "sent|shared|gave|given|returned|brought|confirmed|replied|responded|answered|called|rang|phoned|texted|emailed|messaged|"
    "introduced|booked|reviewed|approved|signed|wrote|written|drafted|paid|fixed|tested|ordered|picked up|dropped off|"
    "dropped|forwarded|arranged|organised|organized|sorted|updated|showed|finished|delivered|made|collected|told|refunded|"
    "transferred|bought|posted|printed|spoke to|spoke with|got back|came back|came through|handed over|handed|uploaded|"
    "submitted|repaired|replaced|provided|circulated|settled|cancelled|scheduled|read|checked|done|decided|agreed|quoted|"
    "helped|let|set up|put together"
)
_I_GAVE = _rx(rf"^(?:And |Then |Also |Finally |Just |Now )?(?:(?:I|We)(?:'ve|’ve| have)? )?(?:just |finally |now |also |already )?(?P<verb>{_GAVE}|{_GAVE.title()})\b(?P<rest>.*)")
_THEY_GAVE = _rx(rf"\b{_SUBJECT}(?: has| have|'s|’s|'ve|’ve)? (?:just |finally |now |also |already )?(?P<verb>{_GAVE})\b(?P<rest>.*)")
_GOT = _rx(rf"\b(?:[Gg]ot|[Rr]eceived|[Hh]ave|[Hh]ad)\b (?P<rest>.+?) (?:back )?(?:from|off) {_OBJECT}\b")
_CAME = _rx(rf"^(?P<rest>.{{2,80}}?) (?:is |are |was |were |has been |have been |all |finally |now )*(?P<verb>{_GAVE}|in|arrived|here|back)\s*[.!]?$")
#: Somebody chasing: "Lena asked about the case studies", "Asked for the case studies again" (whoever was named last).
_CHASED = (
    _rx(rf"\b{_SUBJECT} (?:has |have )?(?:just )?(?:asked|chased|nudged|reminded|pinged)(?: me)?(?: again)? (?:for|about|re) (?P<rest>.+)"),
    _rx(r"^(?:Has |Have )?(?:Asked|Asking|Chased|Chasing|Nudged|Reminded)(?: me)?(?: again)? (?:for|about|re) (?P<rest>.+)"),
)
_NOT = re.compile(r"\b(?:not|never|no|yet to|nothing)\b|n['’]t\b", re.IGNORECASE)
#: "Need to give it back" ends on "back" and nothing has come back.
_UNDONE = re.compile(r"\b(?:to|will|must|need|needs|should|would|can|could)\b|['’]ll\b", re.IGNORECASE)
#: What is news about a place, not somebody's word: "Portugal will show you what a sardine can be".
_AND = re.compile(r",| and | with | plus ")
_YOU = re.compile(r"\s*you\b", re.IGNORECASE)
_TO_SOMEONE = frozenset(
    "send give bring get come reply call ring phone text email message write pay let show help lend make cook ask tell remind invite buy read book order speak talk follow post order".split()
)
_IT = re.compile(r"(?:it|that|this|them|those|these)", re.IGNORECASE)
_PLACED = re.compile(r"\b(?:at|in|near|via|into|around|through|outside)\s+$", re.IGNORECASE)
_MAYBE = re.compile(r"^(?:if|when|unless|once|maybe|perhaps|what if|should|could|would)\b|\bif (?:he|she|they|I|[A-Z])", re.IGNORECASE)

#: Lines that are not the person speaking: a quotation, a heading, code, a table.
_NOT_SAID = re.compile(r"^\s*(?:>|#|\||```|~~~)")
_MARK = re.compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+(?:\[(?P<box>[ xX])\]\s+)?")
_FENCE = re.compile(r"^\s*(?:```|~~~)")
_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[\"'“‘(]?[A-Z0-9])")
_EMPHASIS = re.compile(r"\*\*|__|`|\[\[|\]\]|(?<!\w)[*_](?=\w)|(?<=\w)[*_](?!\w)")
#: Where the thing promised stops: a reason or a second thought is not part of it.
_CLAUSE = re.compile(r"\s*(?:[;:()]|,? (?:because|since|so that|so we|so I|but|although|though|unless|if|when|once|which|and (?:then|also|I|he|she|they|we))\b|,(?= )).*$", re.IGNORECASE)
_HANGING = re.compile(r"(?:^|[\s,])(?:by|before|on|at|until|till|for|in|from|about|the|this|next|and|to|of|with)$", re.IGNORECASE)
_TIMEY = re.compile(r"\b(?:by|before|on|at|until|till|for|in|this|next)\s*$", re.IGNORECASE)

#: Words that carry no meaning when two sentences are held against each other.
_EMPTY = frozenset(
    "a an the of to for from with about on in at by and or my your his her their our its it this that these those some any "
    "me him them us i you we he she they is are was were be been has have had do does did will would can could should back "
    "over up out off again still yet when where who what how whether two three one more last next new next today tomorrow someone something "
    "week weeks day days month monday tuesday wednesday thursday friday saturday sunday soon asap also just now".split()
)
#: Capitalised words a sentence can open on that `common_words` does not hold, or that a verb can follow.
_NOT_PEOPLE = frozenset(
    "monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september "
    "october november december christmas easter today tomorrow yesterday tonight idea note notes todo lesson recipe reminder "
    "everyone someone nobody somebody anybody people it this that these those there he she they we you i who what which "
    "mon tue tues wed thu thur thurs fri sat sun jan feb mar apr jun jul aug sep sept oct nov dec chase still "
    "flight train trip phase version chapter section figure step room price budget invoice launch".split()
)
#: First names that are also words, so a sentence opening on one is still a person.
_NAME_TOO = frozenset(
    "mark will grace rose bill frank grant hope faith joy dawn lily jack rob pat sue drew art miles chase may june april "
    "amber ruby daisy ivy holly iris violet summer autumn carol victor ray dean earl max sandy penny ginger jade pearl "
    "heather robin martin jean gene tony guy christian mason tyler hunter cooper carter parker taylor baker".split()
)


@dataclass(frozen=True)
class Line:
    """One thing a sentence says about a promise: that it was made, or that it was kept."""

    kind: str  # "makes" | "keeps" | "chases" (somebody asked again: it raises a promise, and never starts one)
    side: str
    who: str  # as written, "" when the sentence names nobody
    what: str  # "Send two case studies"
    quote: str
    words: frozenset[str]
    due: date | None = None
    box: bool | None = None  # its own tick box: ticked, not ticked, or no box at all
    at: int = 0  # the line of the note it is on, for the box
    people: tuple[str, ...] = field(default=())  # everyone the note has named by here
    parts: tuple[frozenset[str], ...] = ()  # what was kept, a set for each thing: "the scope", "the wireframes"


def who_key(name: str) -> str:
    """The words two spellings of one person share: "the landlord" and "My landlord" are one."""
    low = name.casefold().replace("’", "'").strip()
    return re.sub(r"^(?:the|my|our) ", "", low).replace("mom", "mum")


def words_of(text: str, *, besides: str = "") -> frozenset[str]:
    """The stems that say what a thing is, without the small words, the time words and the person's own name."""
    skip = _EMPTY | set(who_key(besides).split())
    found = re.findall(r"[a-zà-öø-ÿ0-9][a-zà-öø-ÿ0-9'’-]*", text.casefold())
    return frozenset(_stem(w) for w in found if re.sub(r"['’]s$", "", w) not in skip and len(w) > 1)


def _stem(word: str) -> str:
    word = re.sub(r"['’]s$", "", word)
    if len(word) > 4 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    return tag_stem.stem(word)


def is_person(name: str, known: frozenset[str], *, opens: bool) -> bool:
    """Whether a capitalised word is somebody. A name the notebook knows always is; a word that opens a sentence is
    capitalised whoever it is, so there it must not be an ordinary word."""
    key = who_key(name)
    if key in known or re.fullmatch(_ROLES, key):
        return True
    first = key.split()[0]
    if first in _NOT_PEOPLE and not (first in _NAME_TOO and " " in key):
        return False
    if first in _NAME_TOO:
        return True
    return first not in _EMPTY and not (opens and _ordinary(first))


def _ordinary(word: str) -> bool:
    """Whether a word is a plain one, in any of its endings: "Decided to buy", "Subscriptions to cancel"."""
    ends = ("", "s", "es", "d", "ed", "ing", "ly")
    return any(word.endswith(end) and word[: len(word) - len(end)] in common_words.WORDS for end in ends) or word.endswith(("tion", "tions", "ment", "ments"))


class _Reader:
    """One note, read top to bottom, remembering who was named last so "she" is somebody."""

    def __init__(self, content: str, written: datetime, known: frozenset[str]) -> None:
        self.content, self.written, self.known = content, written, known
        self.people: list[str] = []
        self.found: list[Line] = []

    def read(self) -> list[Line]:
        fenced = False
        for number, raw in enumerate(self.content.split("\n")):
            if _FENCE.match(raw):
                fenced = not fenced
                continue
            if fenced or not raw.strip():
                continue
            if _NOT_SAID.match(raw):
                if raw.lstrip().startswith("#"):
                    self._meet(raw)
                continue
            mark = _MARK.match(raw)
            box = None if not mark or mark.group("box") is None else mark.group("box") != " "
            body = _EMPHASIS.sub("", raw[mark.end():] if mark else raw).strip()
            for sentence in _SPLIT.split(body):
                sentence = sentence[:_MAX_SENTENCE].strip()
                if sentence:
                    self._sentence(sentence, listed=mark is not None, box=box, at=number)
        return self.found

    # -- one sentence --------------------------------------------------------

    def _sentence(self, sentence: str, *, listed: bool, box: bool | None, at: int) -> None:
        if not sentence.endswith("?") and not _MAYBE.match(sentence):
            line = self._made(sentence, listed, box, at) or self._chased(sentence, at) or self._kept(sentence, at)
            if line is not None:
                self.found.append(line)
        self._meet(sentence)

    def _meet(self, sentence: str) -> None:
        """Remember who this sentence names, so the next one's "her" is them: the first named, its subject, last."""
        for name in reversed(self._named(sentence)):
            self.people = [p for p in self.people if who_key(p) != who_key(name)] + [name]

    def _named(self, text: str) -> list[str]:
        """Who `text` names, in order. "Lena at Northwind" is Lena: a name after "at" or "in" is a place."""
        return [
            m.group(0)
            for m in re.finditer(_WHO, text)
            if not _PLACED.search(text[: m.start()]) and is_person(m.group(0), self.known, opens=m.start() == 0)
        ]

    def _who(self, said: str, opens: bool, before: str = "") -> str | None:
        """The person a word means. A pronoun is whoever this sentence has named by there, else the last one met."""
        if re.fullmatch(rf"{_PRONOUN}|{_THEM}", said):
            here = self._named(before)
            return here[0] if here else self.people[-1] if self.people else None
        return said if is_person(said, self.known, opens=opens) else None

    def _made(self, sentence: str, listed: bool, box: bool | None, at: int) -> Line | None:
        for side, pattern, how in _MAKES:
            for m in pattern.finditer(sentence):
                line = self._makes(sentence, side, m, how, box, at)
                if line is not None:
                    return line
        if listed:
            m = _LISTED.match(sentence)
            if m and (line := self._makes(sentence, THEIRS, m, "", box, at)):
                return line
            m = _LISTED_MINE.match(sentence)
            if m and box is not None:
                return self._makes(sentence, MINE, m, "find-who", box, at)
        return None

    def _makes(self, sentence: str, side: str, m: re.Match, how: str, box: bool | None, at: int) -> Line | None:
        groups = m.groupdict()
        rest = " ".join(p for p in ((groups.get("rest") or "").strip(), (groups.get("tail") or "").strip()) if p)
        verb = (groups.get("verb") or "").lower()
        if _denied(sentence, m, how, verb):
            return None
        who = self._made_to(rest) if how == "find-who" else self._who(m.group("who"), opens=m.start("who") == 0, before=sentence[: m.start("who")])
        if who is None or _YOU.match(rest):
            return None
        rest, due = self._timed(rest)
        what = _thing(how, verb, rest, who)
        if not what:
            return None
        #: "Chase up the invoice from the plumber, he has not sent it": what "it" is was said before.
        told = sentence[: m.start("who")] if _IT.fullmatch(rest.strip(" .,!")) else _bare(rest)
        return Line("makes", side, who, what, sentence, words_of(told, besides=who), due, box, at, tuple(self.people))

    def _made_to(self, rest: str) -> str | None:
        """"I'll write the launch email for Priya": who it is for is in the words that follow."""
        hit = _DIRECT.match(rest) or _INDIRECT.search(rest)
        return self._who(hit.group("who"), opens=False) if hit else None

    def _chased(self, sentence: str, at: int) -> Line | None:
        for pattern in _CHASED:
            m = pattern.search(sentence)
            if m is None or _NOT.search(sentence):
                continue
            said = m.groupdict().get("who") or "they"
            who = self._who(said, opens=m.start() == 0, before=sentence[: m.start()])
            words = words_of(_bare(m.group("rest")), besides=who or "")
            if who and words:
                return Line("chases", MINE, who, "", sentence, words, None, None, at, tuple(self.people))
        return None

    def _timed(self, rest: str) -> tuple[str, date | None]:
        """The words without their time, and the day it names on the note's own clock."""
        phrases = recognise.find(rest)
        for start, end, phrase in reversed(phrases):
            when = recognise.resolve(phrase, self.written)
            if when is None or when.date() < self.written.date() or rest[end:].startswith(("'s", "’s")):
                continue
            if rest[:start].rstrip().endswith("about"):
                continue  # "text Daniel about the 25th" is what it is about
            head = _TIMEY.sub("", rest[:start]).rstrip(" ,")
            return f"{head} {rest[end:].lstrip(' ,')}".strip(), when.date()
        return rest, None

    def _kept(self, sentence: str, at: int) -> Line | None:
        if _NOT.search(sentence):
            return None
        for side, pattern in ((MINE, _I_GAVE), (THEIRS, _GOT), (THEIRS, _THEY_GAVE), ("", _CAME)):
            m = pattern.search(sentence)
            if m is None:
                continue
            groups = m.groupdict()
            if pattern is _CAME and _UNDONE.search(groups["rest"]):
                continue
            who = self._who(groups["who"], opens=m.start("who") == 0, before=sentence[: m.start("who")]) if groups.get("who") else ""
            if who is None:
                continue
            if side == MINE:
                hit = _DIRECT.match(groups["rest"]) or _INDIRECT.search(groups["rest"])
                who = (self._who(hit.group("who"), opens=False) or "") if hit else ""
            verb = (groups.get("verb") or "").lower()
            words = words_of(f"{groups['rest']}", besides=who)
            parts = tuple(filter(None, (words_of(part, besides=who) for part in _AND.split(groups["rest"]))))
            people = tuple(dict.fromkeys((*self.people, *([who] if who else []))))
            return Line("keeps", side, who, verb, sentence, words, None, None, at, people, parts)
        return None


def _denied(sentence: str, m: re.Match, how: str, verb: str) -> bool:
    """A sentence that says no: "I won't send it". "Hasn't sent" is the one way of saying no that is a promise."""
    if how == "not-yet":
        return re.fullmatch(_GAVE, verb) is None
    return _NOT.search(sentence[: m.start("rest")] if m.groupdict().get("rest") else sentence) is not None


def _bare(rest: str) -> str:
    return _CLAUSE.sub("", rest)


#: What a promise with no verb of its own is read as. "owe" keeps the words as they are: "Owe Mum a call".
_SAYS = {"send": "send", "give back": "give back", "waiting": "", "reply": "reply about", "owe": ""}
#: "hasn't sent": the thing still to do, in the form a list says it.
_BASE = {
    "sent": "send", "shared": "share", "gave": "give", "given": "give", "brought": "bring", "replied": "reply", "wrote": "write",
    "written": "write", "paid": "pay", "rang": "ring", "made": "make", "told": "tell", "bought": "buy", "got back": "get back",
    "came back": "come back", "signed": "sign", "done": "do", "let": "let", "read": "read", "approved": "approve",
    "called": "call", "phoned": "phone", "texted": "text", "emailed": "email", "answered": "answer", "confirmed": "confirm",
    "responded": "respond", "returned": "return", "booked": "book", "reviewed": "review", "fixed": "fix", "tested": "test",
    "ordered": "order", "checked": "check", "decided": "decide", "agreed": "agree", "finished": "finish", "posted": "post",
}


def _to_nobody(verb: str, rest: str, who: str) -> str:
    """The words with the person taken out of either end of them, since the row says who."""
    named = _DIRECT.match(rest)
    #: "send her two case studies" is to her; "look over her CV" is about hers.
    if named and named.group("who") == "her" and verb and verb.split()[0] not in _TO_SOMEONE:
        named = None
    if named and not rest[named.end():].startswith(("'s", "’s")):
        rest = rest[named.end():].strip(" .,")
    trailing = re.search(rf"\s(?:to|for|from) {re.escape(who)}$", rest)
    if trailing:
        rest = rest[: trailing.start()]
    while _HANGING.search(rest):
        rest = _HANGING.sub("", rest).strip(" ,")
    return rest


def _thing(how: str, verb: str, rest: str, who: str) -> str:
    """The promise as a list would say it: "Send two case studies"."""
    rest = _to_nobody(verb, _bare(rest).strip(" .,!"), who)
    if how in ("", "find-who"):
        say = verb
    elif how == "not-yet":
        say = _BASE.get(verb, verb)
    else:
        say = _SAYS[how] if rest else {"reply": "reply", "waiting": "reply"}.get(how, "")
    if how == "give back":
        #: "the drill for the shelves" goes back as the drill.
        rest = re.sub(r" (?:for|to|so) .*$", "", rest)
        rest = f"the {rest}" if rest and not re.match(r"(?i)(?:the|a|an|some|my|our|his|her|their|\d)\b", rest) else rest
    text = " ".join(f"{say} {rest}".split())
    if not text or (how in ("send", "give back", "owe") and not rest):
        return ""
    if len(text) > _MAX_WHAT:
        text = text[:_MAX_WHAT].rsplit(" ", 1)[0] + "…"
    return text[0].upper() + text[1:]


#: One pass over a whole note before any sentence is split: a note with none of these says nothing here.
_WORTH = re.compile(
    rf"['’](?:ll|d)\b|\bwill\b|\bsaid\b|\bto\b|\b(?:owes?|promised|told|borrowed|lent|waiting|asked|need|needs|must|wants?|chase|got|received|"
    rf"arrived|back|{_GAVE})\b|n['’]t\b|\[[ xX]\]",
    re.IGNORECASE,
)


def read_note(content: str, written: datetime, known: frozenset[str] = frozenset()) -> list[Line]:
    """Every promise made or kept in one note, in the order it is written. `written` is the note's own clock, which
    "by Friday" is read on; `known` is the people this notebook has met (`who_key` form)."""
    if not content or not _WORTH.search(content):
        return []
    return _Reader(content, written, known).read()


def base_verb(past: str) -> str:
    """"called" is "call": the plain form of a verb a promise was kept with, first word only."""
    word = _BASE.get(past, past).split(" ", 1)[0]
    return word
