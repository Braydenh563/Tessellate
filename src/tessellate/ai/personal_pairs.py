"""First-person questions answered from the statement that matches them (L-chat-748).

"how old am I" meets "I am 21.", "how much do I earn an hour" meets "Pay is 28
dollars an hour", "how much have I spent on golf" meets "Spent 85 dollars on golf
balls", "did I get an extension" meets the sentence after "extension". Each pair
is data: the question pattern, then the statement pattern built from what the
question named. The answer is the note's own sentence and its day, nothing added.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from tessellate.ai import realise
from tessellate.core import task_line
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

_SUBJECT = r"(?P<what>[a-z][a-z' -]{1,40}?)"
_QUESTION_END = r"\s*$"
#: "did I book the hotel" is not answered by a line that only names the hotel: the sentence must say the act was done.
_DONE = {
    "book": re.compile(r"\b(?:book(?:ed|ing)?|reserv\w*|confirm\w*|reference)\b", re.I),
    "buy": re.compile(r"\b(?:bought|purchas\w*|paid|ordered)\b", re.I),
    "win": re.compile(r"\b(?:won|win|winner|prize)\b", re.I),
}
#: An unticked box or a bare instruction ("Book the vet") is a plan, not a record that it was done.
_TO_DO = re.compile(rf"{task_line.head(task_line.OPEN)}|^\s*(?:book|buy|order|win|reserve)\b", re.I)
_GAVE = re.compile(r"\b(?:gave|got|granted|received|approved)\b", re.I)


@dataclass(frozen=True)
class Pair:
    """`ask` names the subject in group `what` (or none); `statement` takes the subject through `{what}`."""

    ask: object
    statement: str
    unit: bool = False
    total: bool = False


PAIRS: tuple[Pair, ...] = (
    Pair(lazy_compile(r"^(?:how old am i|what(?:'s| is) my age)" + _QUESTION_END), r"\bI(?:'m| am) (?P<value>\d{1,3})(?: years old)?(?=\s*[.,;!]|\s*$)"),
    Pair(lazy_compile(r"^how much (?:do|did) i (?:earn|make|get paid)(?: an? | per | each )?(?P<what>hour|day|week|month|year)?" + _QUESTION_END),
         r"\b(?:pay|wage|salary|rate) is [^.!?\n]*?\d[^.!?\n]*", True),
    Pair(lazy_compile(r"^how much (?:have i|did i|do i) (?:spent?|spend|paid?|pay) on (?:my |the |a )?" + _SUBJECT + _QUESTION_END),
         r"\b(?:spent|paid)\b[^.!?\n]*?\d[^.!?\n]*? on [^.!?\n]*\b{what}\w*", total=True),
    Pair(lazy_compile(r"^when did i (?:start|begin) (?:playing |doing |learning |using )?(?:my |the |a )?" + _SUBJECT + _QUESTION_END),
         r"\bI (?:started|began)\b[^.!?\n]*\b{what}\w*[^.!?\n]*"),
    Pair(lazy_compile(r"^did i (?P<verb>get|receive|have|win|buy|book) (?:an? |the |any )?" + _SUBJECT + _QUESTION_END),
         r"[^.!?\n]*\b{what}\w*[^.!?\n]*"),
)


def _sentences(content: str) -> list[str]:
    return [s.strip() for s in re.split(SENTENCE_END + r"\s+|\n+", content) if s.strip() and not s.lstrip().startswith("#")]


def _money_figures(text: str) -> list:
    """The amounts the money reader can read in `text` (it reads a sign or a word, never a bare "240")."""
    from tessellate.ai import recognise

    return [m for m in recognise.measures(text) if m[0] == "money"]


_LABELLED = re.compile(r"^\W*[^:\d]{1,40}:\s*[$£€]?\d[\d,.]*\s*$")


def _amount_elsewhere(what: str, notes: Iterable[dict], own: dict) -> bool:
    """Whether a note other than `own` has a line naming `what` with an amount the money reader can read,
    or a budget line ("Groceries: 400"), which it reads as budgeted (L-chat-498)."""
    word = re.compile(rf"\b{re.escape(what.rstrip('s'))}", re.I)
    return any(
        n is not own and any(word.search(line) and (_money_figures(line) or _LABELLED.search(line)) for line in str(n.get("content") or "").splitlines())
        for n in notes
    )


def _several_amounts(note: dict) -> bool:
    """Whether the note holds more than one readable amount (spent, planned, a budget): the money reader says which is which.
    A note it cannot read ("Spent 240 on golf") stays this pair's answer, or nothing would say it."""
    return len({m[1] for m in _money_figures(str(note.get("content") or ""))}) > 1


def _note_hit(pair, asked, q: str, what: str, pattern, note: dict) -> tuple[str, dict] | None:  # noqa: ANN001
    """The first sentence of one note that states the pair's answer, with the
    next sentence joined when "did I" asks for what was given."""
    sentences = _sentences(str(note.get("content") or ""))
    done = _DONE.get(asked.groupdict().get("verb") or "")
    for i, sentence in enumerate(sentences):
        if not pattern.search(sentence) or (pair.unit and what and what not in sentence.lower()):
            continue
        if done and (not done.search(sentence) or _TO_DO.match(sentence)):
            continue
        if q.startswith("did i ") and not _GAVE.search(sentence) and i + 1 < len(sentences):
            return f"{sentence} {sentences[i + 1]}", note
        return sentence, note
    return None


def match(question: str, notes: Iterable[dict]) -> tuple[str, dict] | None:
    """(the statement's sentence, its note) for the newest note holding it, or None."""
    notes = list(notes)
    q = re.sub(r"\s+", " ", question.strip().lower()).rstrip("?!. ")
    for pair in PAIRS:
        asked = pair.ask.match(q)
        if not asked:
            continue
        what = (asked.groupdict().get("what") or "").strip()
        pattern = re.compile(pair.statement.replace("{what}", re.escape(what.rstrip("s")) if what else ""), re.I)
        hits = [hit for note in notes if (hit := _note_hit(pair, asked, q, what, pattern, note))]
        #: "how much have I spent on coffee" is the money reader's (a total, or spent beside budgeted) when
        #: any other note puts an amount on the subject: one note's sentence is the answer only when it stands alone.
        if hits and pair.total and what and (_amount_elsewhere(what, notes, hits[0][1]) or _several_amounts(hits[0][1])):
            return None
        if hits:
            return hits[0]
    return None


_FLIP = (("I am", "You are"), ("I'm", "You're"), ("I've", "You've"), ("I", "You"), ("me", "you"), ("my", "your"), ("mine", "yours"))


def second_person(sentence: str) -> str:
    """The note's first-person sentence said to the person ("I started golf" to "You started golf")."""
    for old, new in _FLIP:
        sentence = re.sub(rf"\b{old}\b", new, sentence)
    return realise.opening(sentence)
