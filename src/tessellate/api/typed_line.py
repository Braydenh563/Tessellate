"""The one place a typed line's slips are put right (L-chat-3247).

The owner, 2026-12-22: "also when Ive misspelled things would the composer be able to understand and properly
respond to them all??" Every reader repaired the line for itself, each with the words it knew, and some never did:
"what is thewifi passsword" was read right by the composer and sent to general knowledge by the router before it.
Now the line is read once, before any reader, against the whole notebook (its titles, tags, people and categories,
and the note's word an unknown one is nearest), and every reader gets the same words. What was typed is kept
(`raw_question`) for the model and the saved turn.

A reading that changed the line is said in the answer's first line (`composer_ack`) with one chip under it that
asks again with the words as typed: "As typed: ..." is read here and by nobody else. Slang ("uni", "tmrw") is
spelled out by the reader that needs it, never here: a note is found by the word it was written with.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import NamedTuple

from sqlalchemy.orm import Session

from tessellate.ai import line_reading, meaning, question_noise, spelling, told_facts, typo_context, variants
from tessellate.search import own_vocabulary, query, search_manager

#: Whether a whole line is given as it is: the general answerer (`chat_service_any`) puts its reader here as it loads,
#: so this file, which the acts read, need not import what the acts are read by.
AS_TYPED = [lambda text: False]
#: The words the general answers are written with, put here the same way: "isa" is no slip.
AS_SPELT = [frozenset]
#: The names among them, put here the same way.
NAMES = [frozenset]
#: Words in quotes, a link's or in code are given letter by letter.
_GIVEN = re.compile(r"“[^“”]*”|\"[^\"]*\"|\[\[[^\[\]]*\]\]")
#: A name being given to something: "add the tag blindtest" makes that tag, not the word it is one letter from. And
#: whoever a message is for: "text rhys asking if he can come" goes to Rhys, whom no note need name, never to "rays".
_NAMED = re.compile(
    r"\b(?:add|put|give|create|make|start|new|apply)\b[^.?!]{0,30}?\b(?:tags?|category|space)\s+(?:(?:called|named)\s+)?(?P<made>\w+)"
    r"|\b(?:tag|label|rename)\b[^.?!]*?\b(?:as|with|to)\s+(?P<given>\w+)\s*[.!]?$"
    r"|\b(?:text|sms|whatsapp|message|email|letter|note|reply|respond|write|tell|ask|remind)(?:\s+back)?(?:\s+(?:to|for))?\s+(?P<whom>[a-z]\w+)\s+(?:asking|saying|telling|thanking|to\s+(?:say|ask|tell|thank)|that|if|whether|about)\b",
    re.I,
)
_WORD = re.compile(r"[^\W\d_]{3,}")
_JOINS = frozenset("a an and as called for from in it my named of on the this to with".split())
#: How a note's word weighs against a title's, and a word of the general answers against both (`typo_context`).
_BODY, _TITLE, _GENERAL = 0.5, 2.0, 0.25


class Reading(NamedTuple):
    """A line as typed, as read, and the slips put right, each (typed, read)."""

    typed: str
    line: str
    fixed: tuple

    @property
    def told(self) -> bool:
        """Whether a word that is looked up changed: "wifi passwrod", not "waht is" or "helo"."""
        #: "cant" read as "cannot" is the word typed, spelled out: nothing to say about it.
        words = (w for typed, read in self.fixed if not (read.endswith("not") and read.startswith(typed[:-1])) for w in _WORD.findall(read.lower()))
        return question_noise.social_kind(self.line) is None and any(query.is_topic_word(w) and w not in meaning.FILLER for w in words)


def _plain(text: str) -> bool:
    """One line of words: not a paste, a command or code."""
    return "\n" not in text and "`" not in text and not text.lstrip().startswith("/") and len(text.split()) <= line_reading.MAX_WORDS


def _as_written(session: Session, text: str) -> set[str]:
    """The words that stand as they are: those in quotation marks, those the built-in reference uses ("isa", "mac"), and those the notebook itself spells so."""
    given = {w.lower() for quoted in _GIVEN.findall(text) for w in re.findall(r"[^\W\d_]+", quoted)}
    given |= {w for m in _NAMED.finditer(text) for w in [next(filter(None, m.groups())).lower()] if w not in _JOINS}
    slang = (question_noise.SLANG, question_noise.SOCIAL)
    unread = {w for w in re.findall(r"[^\W\d_]{2,}", text.lower()) if not (any(w in table for table in slang) or spelling.is_word(w))}
    given |= spelling.NAMED & set(re.findall(r"[a-z]{3,}", text.lower()))  # "a mac" is no slip for the map in a title
    return given | (unread & AS_SPELT[0]()) | own_vocabulary.spelt_so(session, unread)


def _of_the_world(odd: Iterator[str], names: set[str]) -> dict[str, str]:
    """ "Captial of frnace": near nothing written here, a word is read as one the general answers use, France and not fence.
    One typed as a name is only ever read as a name: the Solent is not "silent"."""
    near = ((typed, question_noise.one_slip_from(typed, (NAMES if typed in names else AS_SPELT)[0]())) for typed in odd)
    return {typed: found[0] for typed, found in near if found}


def typed_as_names(text: str) -> set[str]:
    """The words given a capital inside a line that does not give one to every word."""
    after = _WORD.findall(text)[1:]
    capital = {w.lower() for w in after if w[:1].isupper() and w[1:].islower()}
    return capital if 2 * len(capital) < len(after) else set()


def _context(session: Session, text: str, before: str = "") -> typo_context.Context:
    """The notebook as the speller weighs it, and the words of the line that are its own. A note's words are asked of
    the search index, for the words of this line only: a notebook of any size costs the same."""
    titles, beside = own_vocabulary.written(session)
    said = dict.fromkeys(_WORD.findall(text.lower()))
    odd = [w for w in said if w not in titles and not variants.is_english(w) and w not in spelling.NAMED]
    near = search_manager.nearest_words(session, odd) if odd else {}
    #: The word nearest to them wins: a title's over a note's text, and that over one the general answers use.
    names = typed_as_names(text)
    world = _of_the_world((w for w in odd if w not in near), names)
    own = dict.fromkeys(world.values(), _GENERAL) | dict.fromkeys(near.values(), _BODY) | dict.fromkeys(titles, _TITLE)
    kept = {w for w, found in near.items() if w == found} | set(said) & set(titles) | (names & set(odd)) - set(near) - set(world) | _as_written(session, text)
    return typo_context.Context(own, frozenset(_WORD.findall(before.lower())), beside, frozenset(kept))


@contextmanager
def minding(session: Session, text: str, before: str = "") -> Iterator[None]:
    """Every repair inside reads `text` against the notebook: its own words are never changed, and are what an
    unknown one is read as first. For a reader that puts its own line right (a reminder, the Guide)."""
    minded = typo_context.CTX.set(_context(session, text, before) if _plain(text) else None)
    try:
        yield
    finally:
        typo_context.CTX.reset(minded)


def stream_minding(session: Session, text: str, lines: Iterator) -> Iterator:
    """`lines`, each made under `minding`: a stream's steps may run in different contexts, so none is left set."""
    return _each_under(typo_context.CTX, _context(session, text) if _plain(text) else None, lines)


def _each_under(var: ContextVar, value, lines: Iterator) -> Iterator:  # noqa: ANN001
    end = object()
    while True:
        minded = var.set(value)
        try:
            line = next(lines, end)
        finally:
            var.reset(minded)
        if line is end:
            return
        yield line


def _handed_over(text: str) -> bool:
    """Text given to be mended or rewritten is given letter by letter, slips and all; and a sum that reads as typed
    ("solv 4x - 9 = 2x + 5") has nothing to put right."""
    return AS_TYPED[0](text)


def read(text: str, session: Session, before: str = "") -> Reading:
    """`text` with its slips put right; `before` is the turn it follows."""
    if not _plain(text) or _handed_over(text):
        return Reading(text, text, ())
    fixed: list[tuple[str, str]] = []
    with minding(session, text, before):
        line = question_noise.put_right(text, fixed=fixed)
    if fixed and told_facts.tells(text) and told_facts.tells(line):  # "wht is the wifi password" asks
        return _kept_words(session, text, fixed)
    return Reading(text, line if fixed else text, tuple(fixed))


def _kept_words(session: Session, text: str, fixed: list[tuple[str, str]]) -> Reading:
    """What a message tells is kept in its own words ("Bea" is no "bear"): only a slip in a small-letter word the
    notebook has ("the dentst is at 3pm now") is put right, so the note it is about is found."""
    ours = [(was, now) for was, now in fixed if was.islower() and " " not in was + now and own_vocabulary.spelt_so(session, {now.lower()})]
    line = text
    for was, now in ours:
        line = re.sub(rf"\b{re.escape(was)}\b", now, line)
    return Reading(text, line, tuple(ours))


def begin(body, session: Session) -> Reading | None:  # noqa: ANN001  # a ChatRequest
    """Puts the turn's line right in place, and the line it follows; None when nothing was."""
    typo_context.GIVEN.set(frozenset())
    if getattr(body, "skill", None) or getattr(body, "plan", None):
        return None
    if (given := line_reading.as_typed(body.question)) is not None:
        typo_context.GIVEN.set(frozenset(_WORD.findall(given.lower())))
        body.question, body.raw_question = given, None
        return None
    before = ""
    if body.history:
        last = body.history[-1]
        before = read(last.question, session).line if last.question else ""
        if before != last.question:
            body.history = [*body.history[:-1], last.model_copy(update={"question": before})]
    found = read(body.question, session, before)
    if _plain(found.line):
        #: A word only the notebook spells ("bib") stands for every reader after this one: the composer knows the notes
        #: that were found, and where none were it read "bin".
        typo_context.GIVEN.set(frozenset(_as_written(session, found.line)))
    if not found.fixed:
        return None
    body.raw_question = body.raw_question or body.question
    body.question = found.line
    return found


def said(lines: Iterable[str], reading: Reading | None, history: Iterable, opened) -> Iterator[str]:  # noqa: ANN001
    """The turn's lines, opened by how the line was read (`composer_ack.opened`) with the chip that asks again as
    typed, when a word that is looked up was read as another."""
    given = typo_context.GIVEN.get()
    return _each_under(typo_context.GIVEN, given, _opened(lines, reading, history, opened)) if given else _opened(lines, reading, history, opened)


def _opened(lines: Iterable[str], reading: Reading | None, history: Iterable, opened) -> Iterator[str]:  # noqa: ANN001
    if reading is None or not reading.told:
        return iter(lines)
    quoted = question_noise.repair(reading.line, known=frozenset(w for w in _WORD.findall(reading.line.lower()) if w not in question_noise.SLANG))
    return opened(lines, quoted, reading.typed, line_reading.AS_TYPED + reading.typed, [{"answer": t.answer} for t in history])


def said_once(answer: dict, reading: Reading | None, history: Iterable, opened) -> dict:  # noqa: ANN001
    """`said` for the turn that comes in one piece: its answer as one line, its chips its `asks`."""
    if reading is None or not reading.told:
        return answer
    meta = {"type": "meta", "composed": not answer.get("answered_by"), "search_mode": answer.get("search_mode")}
    turn = [json.dumps(e) + "\n" for e in (meta, {"type": "answer", "delta": answer.get("ai_response") or ""}, {"type": "done"})]
    events = [json.loads(line) for line in said(turn, reading, history, opened)]
    text = "".join(e["delta"] for e in events if e["type"] == "answer")
    return {**answer, "ai_response": text, "asks": [line_reading.AS_TYPED + reading.typed, *(answer.get("asks") or [])][:4]}
