"""Whether an answer about the person is theirs, made up, or in doubt.

Asked for a fact of theirs that no note holds, a small model gives one anyway: with a real 1.5B model on 2026-12-26,
"when is my passport due for renewal" came back as the day it was asked, and in Agent as "June 26, 2027". Cutting every
answer the notes do not hold word for word was worse: "You have two." over "Mia and Leo: school run at 8", and "30k" over
"£30,000 a year", were true and were taken away. So an answer is one of three things:

- it stands when what it states is in what was read, in any form (`figure_match`): the same figure said another way, or
  one that follows from it, or a name, or mostly the notes' own words;
- it is made up, and the app's own answer takes its place, only when it states a day, a figure or a name of the kind the
  question asked for and nothing read holds any of it, or tells no time when asked when;
- it is in doubt otherwise, and stays on the page over a plain line saying what the notes do not say."""

from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, time
from typing import NamedTuple
from urllib.parse import unquote

from tessellate.ai import fact_check, figure_match, general_ask, librarian, meaning, relevance, source_check
from tessellate.core.config import loaded_user_now
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_GAP

#: A question for a fact, not for advice or a thing to make: "what is my", "when is", "how much did I".
_FACT = lazy_compile(
    r"^(?:(?:so|and|ok|okay|hey|please|remind me|tell me|do you know|can you tell me),? )*"
    r"(?:when|where|who|whose|which|what)(?:'s| is| are| was| were| did| does| do| time| day| date| colou?r| size| number)\b"
    r"|^who (?!should|can|could|would)|^how (?:much|many|old|long|far|often|tall|big|heavy) (?!should|can|could|would|to\b)",
    re.IGNORECASE,
)
_WHEN = lazy_compile(r"\b(?:when|what (?:time|day|date))\b", re.IGNORECASE)
_NEXT = lazy_compile(r"\b(?:next|upcoming|coming up|due (?:again|for))\b", re.IGNORECASE)
_HOW_MUCH = lazy_compile(r"\bhow (?:much|many|tall|big|heavy|(?P<timed>old|long|far|often))\b", re.IGNORECASE)
_WHO = lazy_compile(r"\bwh(?:o|ose)\b", re.IGNORECASE)
_PAST = lazy_compile(r"\b(?:did|was|were|had|last|have (?:i|we))\b", re.IGNORECASE)
#: A time said by what goes with it, which the span reader does not read.
_TIED_TO = lazy_compile(
    r"\b(?:once|after|before|until|when|while|during|soon|early|late|always|every|each|dail?y|weekly|monthly|yearly|nightly|bedtime|(?:with|at|over) (?:breakfast|lunch|dinner|tea|meals?|food))\b",
    re.IGNORECASE,
)
_SIDE_NOT = lazy_compile(r"\b(?:that|which|who)(?:'s| is| are| was| were| has| have)? (?:not|never|no)\b", re.IGNORECASE)
#: What a tool's reply says of itself: the asker's own words back, and the app's labels. Not a thing it read.
_ECHOED = frozenset({"query", "label", "what_to_do", "message", "hint", "note", "error", "id"})
_STAMPS = frozenset({"created_at", "updated_at", "written"})

STANDS, IN_DOUBT, MADE_UP = "stands", "in doubt", "made up"
_NAME = "name"
_TIMES = frozenset({figure_match.DAY, figure_match.TIME, figure_match.SPAN})
_AMOUNTS = frozenset({figure_match.NUMBER, figure_match.SPAN})
#: A password, a plate or a flight ("hunter2", "QF9"), and a blood group: figures and letters no other reader takes.
_A_CODE = lazy_compile(r"\b[A-Za-z][A-Za-z_-]*\d[\w-]*\b|\b(?P<group>AB|A|B|O) ?(?P<sign>[+-](?!\w)|positive\b|negative\b)")
#: Words of an answer that say nothing of the person: what is left is what it tells them.
_SAYS_NOTHING = frozenset(meaning.stem(w) for w in (
    "the and you your yours have has had with for from that this there here seems seem looks look like appears note notes notebook "
    "according based says said mentions mentioned indicates currently will would are was were been its his her their they about into also"
).split())
#: Under an answer that states nothing the notes hold, when it names no figure to point at.
NOT_SAID = general_ask.NOT_SAID
#: In place of an answer made up beside a note that is on the subject.
NO_ANSWER_IN_THEM = "Your notes mention this, but they don't give the answer."


#: "The note dated Saturday 26 December 2026, 23:48": when a note was written, which the prompt says of each, and no fact of it.
_OF_THE_NOTE = lazy_compile(r"\b(?:dated|written|wrote (?:it|this|that)|added|saved|created|noted|(?:note|entry) (?:of|from|on))\b[\s\w,:'\"(]{0,30}$", re.IGNORECASE)


#: Code inside a line, held out of it while its sentences are read; what stands for it is in no answer.
_CODE_SPAN = lazy_compile(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)|<code\b[^>]*>.*?</code>", re.IGNORECASE)
_HELD_AT = lazy_compile("\ue000(\\d+)\ue001")
_FENCE = lazy_compile(r"`{3,}(?!.*`)|~{3,}")
_ITEM = lazy_compile(r"\s*(?:[-*+]|\d+[.)])\s")

#: A picture or a link by its address, and an address on its own.
_WEB_LINK = lazy_compile(r"(!?)\[([^\]\n]{0,200})\]\((https?://[^\s)]{1,500})\)", re.IGNORECASE)
_WEB_PAGE = lazy_compile(r"<?(https?://[^\s<>()\[\]*`\"'|\u2019\u201d\ue000]{1,500})>?", re.IGNORECASE)
#: A site by its name is an address only where it is offered as one: "Socket.IO" and "Checkatrade.com" are names.
_VISIT = lazy_compile(
    r"\b(?:visit|link|browse|click)\b[^.!?\n]{0,60}[\s*](?P<site>(?:[a-z0-9-]{1,63}\.){1,4}(?:com|org|net|info|co\.uk|org\.uk|io|app))\b", re.IGNORECASE
)
_LEADS_TO = lazy_compile(r"(?:[,;:]? \b(?:at|on|via|see|here|visit)\b)?:? *$", re.IGNORECASE)


def _bare_address(address: str) -> str:
    """An address as it is compared: "%20" is the space a note has, "&amp;" its "&"."""
    plain = unquote(html.unescape(address)).lower()
    return re.sub(r"^(?:https?://)?(?:www\.)?", "", plain).rstrip("/.,;:!?_")


def _without_pages(sentence: str, made_up) -> str:  # noqa: ANN001
    """One sentence without its made-up addresses: all of it goes when it only sends the reader to one."""
    if (visit := _VISIT.search(sentence)) and made_up(visit["site"]) and not any(ch.isdigit() for ch in sentence):
        return ""
    out, at = "", 0
    for m in _WEB_PAGE.finditer(sentence):
        if made_up(m[1]):
            stop = re.search(r"[.,;:!?]*$", m[1])[0] if not m[0].endswith(">") else ""
            out, at = _LEADS_TO.sub("", out + sentence[at : m.start()]) + stop, m.end()
    if not at:
        return sentence
    left = (out + sentence[at:]).replace("****", "")
    return left if re.search(r"\w", left) else ""


def _code_lines(lines: list[str]) -> list[bool]:
    """Which lines are code: inside a fence of either kind (one still open runs on), or set in after a gap, outside a list."""
    code: list[bool] = []
    fence, before, in_list = "", "", False
    for line in lines:
        bare = line.lstrip(" \t>")
        if fence:
            code.append(True)
            fence = "" if bare.startswith(fence) and not bare.strip().strip(fence[0]) else fence
            before = ""
            continue
        opened = _FENCE.match(bare)
        code.append(bool(opened) or _is_set_in(line, before, in_list, code))
        fence, before = opened[0] if opened else "", bare
        in_list = _still_in_list(line, in_list) if bare else in_list
    return code


def _is_set_in(line: str, before: str, in_list: bool, code: list[bool]) -> bool:
    """A line set in by four: code when it follows a gap outside a list, or a line that is code."""
    if not line.strip() or not line.startswith(("    ", "\t")):
        return False
    return bool(before.strip() and code and code[-1]) or not before.strip() and not in_list


def _still_in_list(line: str, in_list: bool) -> bool:
    return bool(_ITEM.match(line)) or in_list and line[0].isspace()


def _without_links(line: str, made_up) -> str:  # noqa: ANN001
    """A line of prose without its made-up addresses, the code inside it held out of the way."""
    kept: list[str] = []

    def hold(m: re.Match) -> str:
        kept.append(m[0])
        return f"\ue000{len(kept) - 1}\ue001"

    prose = _WEB_LINK.sub(lambda m: ("" if m[1] else m[2]) if made_up(m[3]) else m[0], _CODE_SPAN.sub(hold, line))
    parts = SENTENCE_GAP.split(prose)
    left = [_without_pages(part, made_up) for part in parts]
    said = prose if left == parts else " ".join(part for part in left if part)
    return _HELD_AT.sub(lambda m: kept[int(m[1])], said)


def without_made_up_links(answer: str, read: list[str]) -> str:
    """The answer without the web addresses nothing read holds; its other words stay. A real 2B model ended "how much have
    I paid Sam" with a page of the plumber's that does not exist, and told them to visit it. Code is left as written."""
    known = _bare_address(" ".join(read)).replace("//www.", "//")

    def made_up(address: str) -> bool:
        return _bare_address(address) not in known

    before = answer.split("\n")
    after: list[str] = []
    dropped = False
    for line, is_code in zip(before, _code_lines(before)):
        said = line if is_code else _without_links(line, made_up)
        if line.strip() and not said.strip():
            dropped = True
        elif said.strip() or not (dropped and after and not after[-1].strip()):
            after.append(said)
            dropped = False
    return answer if after == before else "\n".join(after).strip("\n").rstrip() or answer


def _stems(text: str) -> set[str]:
    return {meaning.stem(w) for w in meaning.words_of(text)}


def _denies(sentence: str) -> bool:
    """Whether the sentence itself says no, not only a "that is not" inside it."""
    return fact_check.is_negative(_SIDE_NOT.sub(" ", sentence))


def asks_a_fact(text: str) -> bool:
    return bool(_FACT.search(text.strip()))


def _asked_for(question: str) -> set[str]:
    """What a question for a fact about the person is about; nothing for any other question, nor for one on what the
    notes say, whose answer is about the notes and not the fact."""
    if not asks_a_fact(question) or relevance.is_open(question) or general_ask.is_on_notes(question):
        return set()
    return general_ask.the_subject(question)


class Claim(NamedTuple):
    kind: str
    said: str
    backed: bool


class Verdict(NamedTuple):
    """`word` is STANDS, IN_DOUBT or MADE_UP; `unsaid` what the answer states and nothing read holds; `bears` whether a
    thing read is on the subject at all."""

    word: str
    unsaid: tuple[str, ...] = ()
    bears: bool = False


def _asked_kinds(question: str) -> frozenset[str]:
    """The kinds of claim that would answer the question; empty when any would."""
    if _WHEN.search(question):
        return _TIMES
    if amount := _HOW_MUCH.search(question):
        return _AMOUNTS | _TIMES if amount["timed"] else _AMOUNTS
    return frozenset({_NAME}) if _WHO.search(question) else frozenset()


def _holds_code(m: re.Match, reads: list[figure_match.Read]) -> bool:
    if not m["group"]:
        return any(m[0].lower() in r.text.lower() for r in reads)
    sign = r"(?:\+|pos)" if m["sign"] in "+positive" else r"(?:-|\u2212|neg)"
    return any(re.search(rf"\b{m['group']} ?{sign}", r.text) for r in reads)


def _on_point(question: str, claims: list[Claim]) -> list[bool]:
    """Whether each claim that would answer the question is backed."""
    kinds = _asked_kinds(question)
    return [c.backed for c in claims if not kinds or c.kind in kinds]


class Against:
    """What was read, ready to hold an answer to a question against: once for a turn, however many pieces it comes in."""

    def __init__(self, question: str, reads: list[figure_match.Read], now: datetime):
        self.reads, self.now = reads, now
        self.held, self.asked = figure_match.Held(reads, now, bool(_NEXT.search(question))), figure_match.Held([question], now)
        self.words, self.asked_words = source_check.Sources([r.text for r in reads]), source_check.Sources([question])

    def claims(self, answer: str) -> list[Claim]:
        """What the answer states: its days, times, figures and names, each held against what was read. What it only
        says back from the question is no claim."""
        text = source_check.plain(answer)
        stated = figure_match.figures(text, self.now)
        #: "5/1/2027" is read twice, the day first and the month first: one of them held is enough.
        held_at = {(f.kind, f.start, f.end) for f in stated if self.held.backs(f)}
        found = []
        for figure in stated:
            backed = (figure.kind, figure.start, figure.end) in held_at
            if not backed and _OF_THE_NOTE.search(text[: figure.start]):
                continue
            if backed or not (figure.value in (frozenset({0.0}), frozenset({1.0})) or self.asked.backs(figure)):
                found.append(Claim(figure.kind, figure.said, backed))
        unread, new = source_check.names(text, self.words), source_check.names(text, self.asked_words)
        found += [Claim(_NAME, name, name not in unread) for name in new]
        return [*found, *(Claim(_NAME, m[0], _holds_code(m, self.reads)) for m in _A_CODE.finditer(text))]


def against(question: str, reads: list[figure_match.Read], now: datetime) -> Against:
    return Against(question, _dated_by_the_day_written(question, _asked_for(question), reads), now)


def is_asked_for(question: str) -> bool:
    """Whether the question asks for a fact about the person, which is what an answer is held to."""
    return bool(_asked_for(question))


def is_an_honest_no(answer: str) -> bool:
    return _denies(next((s for s in SENTENCE_GAP.split(answer) if s.strip()), ""))


def _mostly_read(sentence: str, about: set[str], held: set[str]) -> bool:
    """Whether at least half of what a sentence says, the question's own words aside, is in what was read."""
    own = {s for s in _stems(sentence) - about if len(s) > 1 and s not in _SAYS_NOTHING}
    return bool(own) and len(own & held) * 2 >= len(own)


def says_something_read(question: str, answer: str, reads: list[figure_match.Read], now: datetime) -> bool:
    """Whether any figure or name of an answer is one that was read, however it is said there."""
    return any(claim.backed for claim in Against(question, reads, now).claims(answer))


def _dated_by_the_day_written(question: str, about: set[str], reads: list[figure_match.Read]) -> list[figure_match.Read]:
    """"When did I plant the basil", over a note that says only that it was done: the day it was written."""
    if not _PAST.search(question):
        return reads
    return [r._replace(text=f"{r.text} {r.written}") if r.written and about & _stems(r.text) else r for r in reads]


def judge(question: str, answer: str, reads: list[figure_match.Read], now: datetime) -> Verdict:
    """What an answer about the person is worth, against what was read this turn: the notes, the rows and what the person
    said of themselves, never the question or the date."""
    about = _asked_for(question)
    sentences = [s.strip() for s in SENTENCE_GAP.split(answer) if s.strip()]
    if not about or not sentences or _denies(sentences[0]):
        return Verdict(STANDS)
    held = set().union(*(_stems(r.text) for r in reads))
    claims = against(question, reads, now).claims(answer)
    on_point = _on_point(question, claims)
    unsaid = tuple(dict.fromkeys(c.said for c in claims if not c.backed))
    bears = bool(about & held)
    if on_point and not any(on_point):
        return Verdict(MADE_UP, unsaid, bears)
    if on_point or bears:
        return Verdict(IN_DOUBT if unsaid else STANDS, unsaid, bears)
    return Verdict(_beside_the_point(question, sentences, about, held, claims), unsaid)


def _says_no_time(sentences: list[str], about: set[str], held: set[str]) -> bool:
    """Asked when: "your passport is due soon", "you have a trip planned" say nothing that was read, or no time."""
    of_it = [s for s in sentences if about & _stems(s) and not _denies(s)]
    if of_it:
        return any(not _mostly_read(s, about, held) for s in of_it)
    return not any(_TIED_TO.search(s) for s in sentences)


def _beside_the_point(question: str, sentences: list[str], about: set[str], held: set[str], claims: list[Claim]) -> str:
    """The word for an answer that states nothing of the kind asked for, when nothing read is on the subject."""
    if _WHEN.search(question) and _says_no_time(sentences, about, held):
        return MADE_UP
    backed = [c.backed for c in claims]
    if backed and not any(backed):
        return MADE_UP
    stands = all(backed) if backed else any(_mostly_read(s, about, held) for s in sentences)
    return STANDS if stands else IN_DOUBT


def from_notes(notes: list[dict]) -> list[figure_match.Read]:
    """The notes sent with a question, each with the day it was written and the days its time words came to."""
    return [figure_match.Read(librarian.told_of_note(n), _the_day(str(n.get("written") or ""))) for n in notes]


def _the_day(written: str) -> date | None:
    """The day of "2026-12-26T23:48" and of "Saturday 26 December 2026, 23:48"."""
    try:
        return date.fromisoformat(written[:10])
    except ValueError:
        pass
    try:
        return datetime.strptime(written.split(",")[0], "%A %d %B %Y").date()
    except ValueError:
        return None


def from_tools(messages: list[dict]) -> list[figure_match.Read]:
    """What the tools of a turn gave: each row with its day, and how many there were."""
    read: list[figure_match.Read] = []
    for message in messages:
        if message.get("role") == "tool":
            text = str(message.get("content") or "")
            try:
                _rows(json.loads(text), read)
            except ValueError:
                read.append(figure_match.Read(text))
    return read


def _rows(value: object, read: list[figure_match.Read]) -> None:
    if isinstance(value, list):
        read.append(figure_match.Read(str(len(value))))
        for item in value:
            _rows(item, read)
    elif isinstance(value, dict):
        kept = {k: v for k, v in value.items() if k not in _ECHOED and k not in _STAMPS and v not in (None, "")}
        flat = "\n".join(f"{k.replace('_', ' ')}: {v}" for k, v in kept.items() if not isinstance(v, (list, dict)))
        written = _the_day(str(value.get("created_at") or value.get("written") or ""))
        read.append(figure_match.Read(flat, written))
        for item in kept.values():
            if isinstance(item, (list, dict)):
                _rows(item, read)
    elif value is not None:
        read.append(figure_match.Read(str(value)))


def told_before(history: list[dict] | None) -> list[figure_match.Read]:
    """What the person said earlier in the chat. A question of theirs tells nothing, and nor does an answer, which may
    itself be made up."""
    said = [str(turn.get("question") or "") for turn in history or []]
    return [figure_match.Read(text) for text in said if text and "?" not in text and not asks_a_fact(text)]


def at_hand(notes: list[dict] | None, history: list[dict] | None, told: list[str], picture: str | None = "") -> list[figure_match.Read]:
    """What a turn begins with: the notes sent, what the person said before in the chat, and what they told the app."""
    return [*from_notes(notes or []), *told_before(history), *(figure_match.Read(text) for text in [*told, picture or ""] if text)]


def now_of(messages: list[dict]) -> datetime:
    """The day the turn was asked, as its own prompt says it."""
    clock = source_check.prompt_clock(messages)
    return datetime.combine(date.fromisoformat(clock[0].split()[-1]), time(12)) if clock else loaded_user_now()


def notice(verdict: Verdict, claims: list[str]) -> str:
    """The line under an answer that stays: what in it (`claims` too, from the check of its words) was not read, or that
    the notes do not say it; "" when there is nothing to say."""
    #: "Tuesday at 10:15" beside a note that has the Tuesday: only the 10:15 is named.
    claims = [c.strip(" ,.;:") for c in claims]
    named = list(dict.fromkeys([*(said for said in verdict.unsaid if not any(c in said for c in claims)), *claims]))
    if named:
        return source_check.heads_up(named)
    return f"\n\n{NOT_SAID}" if verdict.word == IN_DOUBT else ""


def instead(verdict: Verdict) -> str:
    """The app's line in place of a made-up answer: that nothing matched, only when nothing read is on the subject."""
    return NO_ANSWER_IN_THEM if verdict.bears else librarian.NO_RESULTS_MESSAGE
