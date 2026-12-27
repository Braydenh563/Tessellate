"""A yes or no question read as a claim, and judged against the sentence that speaks to it (L-chat-936).

"Is the mid sem in the sports hall", "do I work on Mondays", "is Milo a dog" and "am I going to Japan with
Tom" were answered with the nearest sentence and no verdict: the reader had to judge it. Here the question
is read once into a claim (what it is about, and the part it asks to have confirmed: a place, a day, a
person, an amount, what a thing is), the notes' sentences are read for the one that holds the claim, and
the answer leads with the verdict and quotes that sentence:

- every word of the claim is held, and its dates are the sentence's dates: yes;
- the sentence is about the same thing and gives another value in the same slot (another hall after "in",
  another person after "with", another day, another figure, the doing the other way round): no;
- anything else is not judged, and the turn goes on to the readers as before.

A note's title counts as said by each of its sentences ("Bring a calculator" under "Mid sem"). Questions
that compare, ask about the diary ("am I free", "is there anything on Friday") or name no thing of their
own ("is it soon") belong to other readers and are left to them. "Did I" and "have I" stay with the
composer's record reader, which knows a plan from a record.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from collections.abc import Callable, Iterable
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.core import task_line, text_memo
from tessellate.core import first_line
from tessellate.ai import ask_focus, recognise

_ASKS = re.compile(r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*(?P<aux>is|are|was|were|am|do|does|will)\s+(?P<rest>.+?)[?.!\s]*$", re.I)
#: Another reader's question: a comparison, the diary, a count, a thing named only by a pronoun, the app itself.
_OTHERS = re.compile(
    r"\b(?:it|that|this|they|them|those|these|he|she|there|you|your|than|before|after|or|free|busy|any|anything|anyone|something|"
    r"today|tomorrow|tonight|yesterday|soon|still|yet|already|now|next|last|this week|notes?|many|much|enough|left|due|overdue)\b", re.I)
#: "is the Q4 report due by 20 November" claims a deadline (a date is asked), unlike "is it due", the due reader's.
_DUE_ON = re.compile(r"\bdue(?=\s+(?:by|on)\b)", re.I)
_SPLIT = re.compile(r"\s+(?P<mark>in|on|at|with|for|from|by|to|a|an)\s+(?=\S)", re.I)
#: Words a yes or no question carries that the note need not: "do I need a calculator" meets "Bring a calculator".
_WEAK = frozenset({"need", "have", "got", "get", "go", "going", "money", "really", "actually", "supposed", "meant", "bring", "take", "happen", "happening", "due"})
_NOT = re.compile(r"\b(?:not|never|no longer|out of|isn't|aren't|wasn't|don't|doesn't|won't|cancelled|canceled)\b|n't\b", re.I)
#: A question or a wish written down settles nothing: "asked whether we can add Apple Pay".
_UNSETTLED = re.compile(r"\b(?:ask(?:s|ed|ing)?|wonder(?:s|ed|ing)?|check|see|decide|unsure|know)\s+(?:\w+\s+)?(?:whether|if)\b", re.I)
#: "Priya says it is out of scope": the sentence is about what the one before it names.
_LEANS = re.compile(r"\b(?:it|this|that|they|them)\b", re.I)
#: The composer's stems of a text, handed in by the chat route: this module stays outside the composer's
#: boundary (`tests/test_composer_boundary.py`), so it never imports it.
Words = Callable[[str], list[str]]
#: Doings with a giver and a taker, where who does it is the claim: "do I owe Tom" against "Tom owes me".
_TWO_WAY = frozenset({"owe", "pay", "lend", "borrow", "give", "send", "tell", "call", "email", "text"})
_BOX = task_line.TASK
_ME = re.compile(r"\b(?:me|us)\b", re.I)
#: "is the pricing page done": the state asked, and a line that gives it ("pricing page: done"), not one that plans it.
_STATE_ASKED = re.compile(r"\b(?P<state>done|finished|complete|completed|ready|paid|booked|fixed|shipped|sorted)$", re.I)
_PLANNED = re.compile(r"\b(?:when|once|until|after|if|before|by|to be|needs?|should|must|will|get|almost|nearly|half|\w+ly)\b", re.I)
_I = re.compile(r"\b(?:i|we)\b", re.I)


@dataclass(frozen=True)
class Claim:
    """A yes or no question: the stems it is about, the stems it asks to confirm, and how that part is joined."""

    about: tuple[str, ...]
    slot: tuple[str, ...]
    mark: str  # the word before the slot ("in", "with", "a"), "be" for "is X my Y", "" when there is no slot
    days: tuple[date, ...]
    agent: str  # "i", or the stem of who does it, for "do I owe Tom" against "Tom owes me"
    verb: str
    past: bool  # "is my passport expired": a state the sentence's date must already have reached
    state: str = ""  # "done" of "is the pricing page done"


def _day(value) -> date | None:  # noqa: ANN001
    return value.date() if isinstance(value, datetime) else value if isinstance(value, date) else None


def _days(text: str, now: datetime) -> tuple[date, ...]:
    return tuple(d for s in recognise.recognise(text, now=now) if s.rank == 0 and (d := _day(s.value)))


def untimed(text: str, now: datetime) -> str:
    """The words with the days and times they name taken out: "the filter tomorrow" is the filter."""
    for span in reversed(recognise.recognise(text, now=now)):
        if span.rank == 0 and span.kind in ("date", "time", "datetime", "range"):
            text = text[:span.start].rstrip() + " " + text[span.end:].lstrip()
    return text.strip()


def _stems(words: Words, text: str, days: bool) -> tuple[str, ...]:
    """The words a sentence is matched on; a question's own date is compared as a day, never as words."""
    held = [w for w in words(text) if w not in _WEAK]
    return tuple(w for w in held if not (days and (w.isdigit() or w in _MONTHS)))


_MONTHS = frozenset("january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct nov dec".split())


def _parts(aux: str, rest: str) -> tuple[str, str, str]:
    """(what the claim is about, the joining word, what is claimed of it) of the words after the opening verb."""
    cut = list(_SPLIT.finditer(rest))
    does = aux in ("do", "does", "will")
    #: "is Karen my manager", "is my rent 320 a week": no joining word, the slot starts at "my" or the figure.
    bare = None if does else re.search(r"(?<=\w)\s+(?=(?:my|our)\s+\w|\d)", rest)
    head, mark, tail = (rest[: cut[-1].start()], cut[-1]["mark"].lower(), rest[cut[-1].end():]) if cut else (rest, "", "")
    if bare and (not cut or bare.start() < cut[0].start()):
        head, mark, tail = rest[: bare.start()], "be", rest[bare.end():]
    if mark in ("a", "an"):
        #: "is Milo a dog" asks what Milo is; "does Sara have a phone number" asks whether there is one.
        return (rest, "", "") if does else (head, "be", tail)
    return head, mark, tail


def _doer(aux: str, rest: str, words: Words) -> tuple[str, str]:
    """(who does it, the verb) of "do I owe Tom", "does Tom owe me"; ("", "") for any other opening."""
    doer = re.match(r"(?P<who>i|we|[\w'’]+)\s+(?P<verb>\w+)\b", rest, re.I) if aux in ("do", "does") else None
    if not doer:
        return "", ""
    who = doer["who"].lower()
    return "i" if who in ("i", "we") else (words(who) or [""])[0], (words(doer["verb"]) or [""])[0]


def read(question: str, now: datetime, words: Words) -> Claim | None:
    """The claim a yes or no question makes; None for any other sentence, and for the ones other readers own."""
    found = _ASKS.match(" ".join((question or "").split()))
    if not found:
        return None
    aux, rest = found["aux"].lower(), found["rest"]
    days = _days(rest, now)
    if _OTHERS.search(_DUE_ON.sub("", rest) if days else rest):
        return None
    head, mark, tail = _parts(aux, rest)
    about, slot = _stems(words, head, bool(days)), _stems(words, tail, bool(days))
    if not about and not slot:
        return None
    agent, verb = _doer(aux, rest, words)
    past = aux in ("is", "are") and rest.split()[-1].lower().endswith("ed") and not mark
    state = _STATE_ASKED.search(rest) if aux in ("is", "are") and not mark and not days else None
    return Claim(about, slot, mark, days, agent, verb, past, state["state"] if state else "")


def same(asked: str, said: set[str]) -> bool:
    """One word under two suffixes: "expired" is stemmed "expir" and "expires" "expire"."""
    return asked in said or (len(asked) >= 5 and (asked + "e" in said or asked.removesuffix("e") in said))


def _held(words: Words, claim: Claim, sentence: str, title: tuple[str, ...]) -> tuple[set[str], set[str]]:
    said = set(words(sentence)) | set(title)
    return {w for w in claim.about if same(w, said)}, {w for w in claim.slot if same(w, said)}


def other_way(words: Words, claim: Claim, sentence: str) -> bool:
    """"Tom owes me 50" for "do I owe Tom": the doer asked about is on the far side of the verb."""
    said = [w.lower() for w in re.findall(r"[\w'’]+", sentence)]
    at = next((i for i, w in enumerate(said) if (words(w) or [""])[0] == claim.verb), None)
    if at is None or not claim.agent:
        return False
    before, after = " ".join(said[:at]), " ".join(said[at + 1:])
    if claim.agent == "i":
        return bool(_ME.search(after)) and not _I.search(before)
    return claim.agent in words(after) and claim.agent not in words(before)


#: A state is held or not, never filled with another thing: "on Harbor" does not deny "on track".
_STATES = frozenset("track schedul time budget hold cours target fire sale offer top pause stock danger troubl progress charg".split())


def _fills(words: Words, claim: Claim, sentence: str, now: datetime) -> bool:
    """What follows the joining word is another thing of the kind asked: not the claim's own subject ("Lead designer on
    Harbor"), and not a day where no day was asked ("kickoff on Monday")."""
    after = re.search(rf"\b{re.escape(claim.mark)}\s+(?P<what>[^,.;:]+)", sentence, re.I)
    if not after or claim.mark == "be":
        return True
    filler = " ".join(after["what"].split()[:4])
    return not any(same(w, set(words(filler))) for w in claim.about) and not _days(filler, now)


def _joined(claim: Claim, sentence: str) -> bool:
    """The sentence fills the claim's slot with something: it has the same joining word, or says what the thing is."""
    if claim.mark == "be":
        #: "Milo is my cat" says what Milo is; "Milo's vaccination is due" says what the vaccination is.
        return any(re.search(rf"\b{re.escape(w[:4])}\w*\s+(?:is|are|was|were)\b", sentence, re.I) for w in claim.about)
    return bool(re.search(rf"\b{re.escape(claim.mark)}\b", sentence, re.I)) if claim.mark else False


def _confirmed(words: Words, claim: Claim, sentence: str, said_days: tuple[date, ...], now: datetime) -> bool | None:
    """The verdict of a sentence that holds every word of the claim: its day, its state, then its sense."""
    if claim.days and not said_days:
        return None
    if claim.days and claim.mark == "by":
        #: A deadline: "is the launch by 5 December" holds for 16 November (L-chat-993: it was No).
        return max(said_days) <= min(claim.days)
    if claim.days and not set(claim.days) <= set(said_days):
        return False
    if claim.past and said_days:
        return max(said_days) <= now.date()
    return not (_NOT.search(sentence) or other_way(words, claim, sentence))


def _judged(claim: Claim, dated: bool) -> bool:
    """Only a claim with a part to confirm is judged: "is the plumber coming" and "does Sara like jazz" ask for
    what the notes say, and the composer's readers say it."""
    #: A joining word with nothing after it that could be read ("by 5": no day, no word) is not a claim (L-chat-993: it was Yes).
    marked = claim.mark and (claim.slot or claim.days or claim.mark == "be")
    return bool(marked or claim.days or (claim.past and dated) or (claim.agent and claim.verb in _TWO_WAY))


def _filled_another_way(words: Words, claim: Claim, slot: set[str], sentence: str, now: datetime) -> bool | None:
    """No, when the slot holds another figure where a figure was asked, else another thing after the same joining word."""
    missing = [w for w in claim.slot if w not in slot]
    if not (claim.about and missing and _joined(claim, sentence)) or _STATES & set(missing) or not _fills(words, claim, sentence, now):
        return None
    return False if not any(w.isdigit() for w in missing) or re.search(r"\d", sentence) else None


def _state_given(claim: Claim, sentence: str) -> bool:
    """The sentence gives the state asked ("pricing page: done", "the deck is not finished"), in a clause that plans nothing."""
    given = re.search(rf"(?P<lead>[^,;:.]*)(?:[:,]\s*|\b(?:is|are|was|were|now|all|not|isn['’]t|aren['’]t)\s+){re.escape(claim.state)}\b(?!\s+(?:by|when|once|if|after)\b)", sentence, re.I) if claim.state else None
    return bool(given and not _PLANNED.search(given["lead"]))


def _verdict(words: Words, claim: Claim, sentence: str, title: tuple[str, ...], now: datetime) -> bool | None:
    about, slot = _held(words, claim, sentence, title)
    if len(about) < len(claim.about) or not (about or slot):
        return None
    if _state_given(claim, sentence):
        return not _NOT.search(sentence)
    #: Read only for a claim a day can settle: it is most of what a sentence costs.
    said_days = _days(sentence, now) if claim.days or claim.past else ()
    if not _judged(claim, bool(said_days)):
        return None
    if len(slot) == len(claim.slot) and len(claim.about) + len(claim.slot) + len(claim.days) >= 2:
        return _confirmed(words, claim, sentence, said_days, now)
    return _filled_another_way(words, claim, slot, sentence, now)


#: Room for every note of a notebook of thousands: seven readers ask for all of them in one question.
@text_memo.by_text(1 << 14)
def _parts_of(content: str, words: Words) -> tuple[tuple[str, ...], tuple[str, ...], frozenset[str]]:
    """The title's stems, the sentences, and every stem either holds."""
    sentences = ask_focus._sentences(content)
    heading = first_line.of(content)
    #: A first line that is the whole note is no title: every sentence was credited with every word of it (audit 1222).
    whole = heading.strip() == content.strip()
    title = tuple(words(heading)) if heading.lstrip().startswith("#") or (len(sentences) > 1 and not whole) else ()
    return title, tuple(sentences), frozenset(title).union(*map(words, sentences))


def notes(session: Session, words: Words, about: Iterable[str] = ()) -> list[tuple[int, str, tuple[str, ...], tuple[str, ...]]]:
    """(id, content, the title's stems, the sentences) of every visible note: a note's title counts as said by each
    sentence. With `about`, only the notes that hold each of those stems somewhere."""
    from tessellate.repo import visible_notes

    asked, out = tuple(about), []
    for row in visible_notes.texts(session):
        content = row.content or ""
        title, sentences, held = _parts_of(content, words)
        if all(same(w, held) for w in asked):
            out.append((row.id, content, title, sentences))
    return out


def said(session: Session, question: str, now: datetime, words: Words) -> tuple[str, int, str] | None:
    """(the answer, the note it quotes, what the claim is about) when a visible note settles the claim."""
    claim = read(question, now, words)
    if claim is None:
        return None
    best = None
    #: No verdict is given on a sentence that lacks a word of what is asked about, nor on a note that does.
    for note_id, content, title, sentences in notes(session, words, claim.about):
        for at, sentence in enumerate(sentences):
            before = tuple(words(sentences[at - 1])) if at and _LEANS.search(sentence) else ()
            verdict = None if _UNSETTLED.search(sentence) else _verdict(words, claim, sentence, (*title, *before), now)
            if verdict is None:
                continue
            if _BOX.match(sentence):
                return None  # a ticked or open box is the checklist reader's to say
            about, slot = _held(words, claim, sentence, ())
            #: The sentence that itself says the most of the claim, then the one its note opens with.
            rank = (len(about) + len(slot), -at)
            if best is None or rank > best[0]:
                best = (rank, verdict, sentence, note_id, content)
    if best is None:
        return None
    _, verdict, sentence, note_id, content = best
    text = f"{'Yes' if verdict else 'No'}. {ask_focus.quoted(sentence)}, {ask_focus._cited(note_id, content)}."
    return text, note_id, " ".join(claim.about or claim.slot)
