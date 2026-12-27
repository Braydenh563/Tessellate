"""The note itself, shown when no reader could word an answer from it, in place of "not in your notes".

The composer picks sentences: a note whose substance is a code block, a diagram or a line with none of the
question's shape had nothing to pick, and the turn said the notes do not hold it, or that the question is general
knowledge, while the note with every word of the question sat in the results. Search holding the words is enough to
show the note; it is never enough for a verdict, so a yes or no question says the notes do not settle it.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, realise, study
from tessellate.core.note_marks import FENCE

#: A message that asks for something the notes could say, not an instruction or a remark.
_ASKS = re.compile(r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*(?:what|which|who|whose|whom|when|where|why|how|is|are|was|were|do|does|did|has|have|had|can|could|should|will|would|any)\b|\?\s*$", re.I)
_POLAR = re.compile(r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*(?:is|are|was|were|does|did|has|have|had|should|will|would)\b", re.I)
#: Words of the asking, not of the thing asked about: a note is never the nearest for holding one of these.
_ASKING = frozenset("deal call look like work go going get thing things stuff mean kind sort say said tell know much many need want use happen come made make do doing best way ever still again next last often should could would must ought right now today good bad new time long".split())
#: The kind of answer wanted, which the note that gives it need not name: "the number for the dentist" is a number.
_KINDS = frozenset("number phone email address date day time name place price cost decide choose plan agree happen".split())
_LONG = 600


def _terms(question: str, words: ask_claim.Words) -> list[str]:
    asking = {s for w in _ASKING for s in words(w)} | _ASKING
    return list(dict.fromkeys(w for w in words(question) if w not in asking))


def _blocks(content: str) -> list[str]:
    """The note's paragraphs, a fenced block kept whole."""
    out: list[list[str]] = [[]]
    fenced = False
    for line in content.splitlines():
        if FENCE.match(line):
            if not fenced:
                out.append([])
            out[-1].append(line)
            fenced = not fenced
            if not fenced:
                out.append([])
        elif fenced or line.strip():
            out[-1].append(line)
        else:
            out.append([])
    return ["\n".join(b) for b in out if b]


def _is_code(block: str) -> bool:
    return bool(FENCE.match(block))


def _leads(block: str) -> bool:
    """A heading alone, or a line that introduces what is under it."""
    return "\n" not in block and (block.lstrip().startswith("#") or block.rstrip().endswith(":"))


def _shown(content: str, terms: list[str], words: ask_claim.Words) -> list[str]:
    """What of the note is shown: all of a short one, else the paragraph that says the most and what it introduces."""
    blocks = _blocks(content)
    title = study.note_title(content, size=200)
    if len(blocks) > 1 and study.note_title(blocks[0], size=200) == title and "\n" not in blocks[0]:
        blocks = blocks[1:]
    if sum(map(len, blocks)) <= _LONG:
        return blocks
    held = [sum(ask_claim.same(t, set(words(b))) for t in terms) for b in blocks]
    at = held.index(max(held))
    out = [blocks[at]]
    while _leads(out[-1]) and at + 1 < len(blocks):
        at += 1
        out.append(blocks[at])
    return [b if _is_code(b) or len(b) <= _LONG else _cut(b, terms, words) for b in out]


def _cut(block: str, terms: list[str], words: ask_claim.Words) -> str:
    """A long paragraph's best two sentences, in the order written."""
    sentences = ask_focus._sentences(block) or [block[:_LONG]]  # noqa: SLF001
    best = sorted(range(len(sentences)), key=lambda i: -sum(ask_claim.same(t, set(words(sentences[i]))) for t in terms))[:2]
    return " ".join(sentences[i] for i in sorted(best))


def _quoted(block: str) -> str:
    return block if _is_code(block) else "\n".join(f"> {line}" for line in block.splitlines())


#: "What is the budget for the trip": the thing asked for, which a note on the trip alone does not hold.
_HEAD = re.compile(r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*what(?:['’]s| is| was| are| were) (?:the|my|our) (?P<head>[a-z]+) (?:for|of|on|in) ", re.I)
_STATE = re.compile(r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*(?:is|are|was|were) (?!there\b|it\b|that\b|this\b)(?:\w+ )+?(?:already |still |now |all |yet )?(?P<state>\w+)(?: yet| now| already)?[?.!\s]*$", re.I)
_SETTLED = re.compile(r"^(?:yes|no|not|nothing|none|your notes do not|there)\b", re.I)
_DONE = frozenset("done finished finish complete completed ready shipped live".split())


def _said_by_note(session: Session, words: ask_claim.Words, only: list[int] | None = None) -> dict[int, set[str]]:
    from tessellate.repo import visible_notes

    return {row.id: set(words(row.content or "")) | set(words(row.tags or "")) for row in visible_notes.texts(session)
            if only is None or row.id in only}


def _all_held(terms: list[str], said: set[str]) -> bool:
    return all(ask_claim.same(t, said) for t in terms)


def elsewhere(session: Session, question: str, cited: list[int], words: ask_claim.Words) -> dict | None:
    """How to look again (`said`'s own arguments) when the notes an answer cites are not the ones asked about: another
    note holds every word of the question and the cited ones together do not, or none of them says the name typed or the
    thing asked for and another note does. None when the answer stands."""
    asked = " ".join((question or "").split())
    if not cited or re.search(r"\bnotes?\b", asked, re.I):
        return None
    quoted = _said_by_note(session, words, cited)
    if not set(cited) <= set(quoted):
        return None
    terms, held = _things(asked, words), set().union(*quoted.values())
    if _all_held(terms, held):
        return None
    said = _said_by_note(session, words)
    if len(terms) > 1 and any(_all_held(terms, s) for s in said.values()):
        return {"everything": True}
    must = _missed(_owed(asked), held, said, words)
    return {"must": must} if must else None


def _things(asked: str, words: ask_claim.Words) -> list[str]:
    """The question's words less the kind of answer it wants."""
    kinds = {s for w in _KINDS for s in words(w)}
    return [t for t in _terms(asked, words) if t not in kinds]


def _missed(owed: list[str], held: set[str], said: dict[int, set[str]], words: ask_claim.Words) -> str | None:
    """The first word owed that the cited notes (`held`) do not say and another note does."""
    for word in owed:
        stem = words(word)[:1]
        if not _all_held(stem, held) and any(_all_held(stem, s) for s in said.values()):
            return word
    return None


_DOING = re.compile(r"\b(?:do|does|did|should|can|could|must|will|would|to|have) (?:i|we|you|they|he|she) (?:ever |last |always |next )?(?P<verb>[a-z]+)\b(?P<rest>[^?.!]*)", re.I)
#: The thing done to is a thing named as one ("the filter", "my oil"): "spend last year", "mention most" and "bake at" name none.
_THING = re.compile(r"^ (?:up |out |off )?(?:the|my|our|an?|this|that|these|those) (?P<thing>.+?)(?= (?:last|next|this|every|each|per|in|at|on|for|to|from|with|by|of|before|after|since|until|during|when|while|if|and|or|so)\b|$)", re.I)


def _done_to(question: str, words: ask_claim.Words, now: datetime) -> tuple[set[str], set[str]]:
    """What is done, and the thing it is done to: "how often should I change the filter" is change, and filter."""
    found = _DOING.search(ask_claim.untimed(question or "", now))
    thing = _THING.match(found["rest"]) if found else None
    return (set(words(found["verb"])), set(words(thing["thing"]))) if thing else (set(), set())


#: The one thing the whole question turns on: "that restaurant in Lisbon", "ideas for gifts", "how much the holiday would cost".
_TURNS_ON = tuple(re.compile(p, re.I) for p in (
    r"\bname of (?:that|the|this) (?P<t>[a-z]+)\b(?= (?:in|from|at|near|by|on|we|i|someone)\b|\W*$)",
    r"\bideas? (?:have i had |did i have |do i have |i had |i have )?for (?P<t>[a-z]+)\W*$",
    r"^how (?:much|long) (?:did i (?:say|write|note)(?: that)? )?(?:the|my|our) (?P<t>[a-z]+) (?:would|will|was|is|cost|costs|took|takes)\b",
))


def never_said(session: Session, question: str) -> list[str]:
    """The word the question turns on, when no note at all says it: a note on the rest of the words is not the one meant."""
    from tessellate.repo import chat_pool

    found = next((m for p in _TURNS_ON if (m := p.search(question))), None)
    if found is None or len(word := found["t"].lower()) < 4:
        return []
    return [] if chat_pool.containing_text(session, word[: max(4, len(word) - 2)], 1) else [word]


def unsaid(session: Session, question: str, text: str, cited: list[int], words: ask_claim.Words, now: datetime) -> list[str]:
    """The words asked about, as typed, when the answer itself says no note it read mentions any of them: what it
    quoted is about something else."""
    if never := never_said(session, question):
        return never
    terms = _terms(question, words)
    #: The thing, not only what is done to it: "how often should I change the filter" is not answered by "make the change easy".
    doing, thing = _done_to(question, words, now)
    terms = [t for t in terms if t not in doing] or terms
    held = set().union(*_said_by_note(session, words, cited).values())
    thing &= set(terms)
    #: An answer that opens by saying the notes do not have it needs no correcting.
    if thing and not text.startswith("None of your notes") and _any_held(doing, held) and not _any_held(terms, held):
        return [w for w in re.findall(r"[\w'’-]+", question) if set(words(w)) & thing]
    return _missed_words(text, terms, held, words)


def _any_held(terms, held: set[str]) -> bool:  # noqa: ANN001
    return any(ask_claim.same(t, held) for t in terms)


def _missed_words(text: str, terms: list[str], held: set[str], words: ask_claim.Words) -> list[str]:
    """The words the answer's last line says are not in the notes, when they are what was asked and no cited note holds any."""
    missing = [q for q in re.findall(r"“([^”]+)”", text.rsplit("\n\n", 1)[-1])] if "\n\n" in text else []
    if not terms or not missing or not _all_held(terms, {s for q in missing for s in words(q)}):
        return []
    return [] if _any_held(terms, held) else missing


_MONEY = re.compile(r"\b(?:costs?|price[sd]?|budget|spen[dt]|total|pay|paid|how much)\b", re.I)
_FIGURE = re.compile(r"\d{2,}")


def priced(session: Session, question: str, words: Callable) -> tuple[str, list[dict], str] | None:
    """The note on the thing named that holds figures, for a question of cost no line answers ("the total cost of the
    Lisbon trip" over "Lisbon budget: flights 312, apartment 940"): shown, never added up."""
    names = _names(question)
    if not names or not _MONEY.search(question):
        return None
    found = said(session, question, words, must=" ".join(names))
    return found if found and _FIGURE.search(found[0].split("):", 1)[-1]) else None


def sibling(session: Session, thing: str, words: Callable) -> tuple[str, list[dict], str] | None:
    """The line on another of the same thing ("Hall paint is ..." for "the bathroom paint"), for a thing the notes lack:
    its last word with another word before it, said of ("is", ":", the end of a line), never a word in passing."""
    from tessellate.repo import visible_notes

    *whose, head = re.findall(r"[a-z'’-]+", thing.lower())
    if not whose or whose == ["the"]:
        return None
    #: The word before may be any but the thing's own article or a word that names nothing ("the paint", "of paint").
    line_of = re.compile(rf"(?<![\w'’-])(?!(?:the|a|an|my|our|your|this|that|of|some|any|no|and|or|to|in|on|for|with)\s)[a-z][\w'’-]{{1,30}}\s+{re.escape(head)}(?=\s+(?:is|was|are|were|in|code|from)\b|\s*[:=,.]|\s*$)", re.I | re.M)
    for row in sorted(visible_notes.texts(session), key=lambda r: -r.id):
        content = row.content or ""
        held = [s for block in _blocks(content) if not _is_code(block) for s in ask_focus._sentences(block) if line_of.search(s)]  # noqa: SLF001
        if held:
            shown = held[:3]
            return f"The closest note is {_link(content, row.id)}:\n\n" + "\n\n".join(map(_quoted, shown)), _cites(row.id, shown), thing
    return None


def _owed(asked: str) -> list[str]:
    """The names typed, then the thing asked for."""
    head = _HEAD.match(asked)
    return [*_names(asked), *([head["head"]] if head and head["head"].lower() not in _KINDS else [])]


def _names(question: str) -> list[str]:
    return [n for n in re.findall(r"(?<!^)(?<![.!?] )\b[A-Z][a-z]{2,}\b", question.strip()) if n.lower() not in ask_claim._MONTHS and not n.endswith("day")]  # noqa: SLF001


def unsettled(question: str, text: str, words: ask_claim.Words) -> bool:
    """A yes or no question about a state ("is the pricing page done") answered with a line that never says the state."""
    asked = _STATE.match(" ".join((question or "").split()))
    if not asked or not text or _SETTLED.match(text):
        return False
    state = asked["state"].lower()
    said = set(re.findall(r"[a-z]+", text.lower()))
    return not (said & (_DONE if state in _DONE else {state})) and not any(ask_claim.same(w, set(words(text))) for w in words(state))


UNSETTLED = "Your notes do not settle that with a yes or a no."


def _rows(session: Session, question: str, words: ask_claim.Words, everything: bool, within: str, must: str) -> list[tuple[int, int, str]]:
    """(how many of the question's words, id, content) of the notes near enough to show, the nearest first."""
    from tessellate.repo import visible_notes

    terms = _terms(question, words)
    if not terms:
        return []
    terms = [*terms, *(w for w in words(within) if w not in terms)]
    need = 1 if must else _enough(len(terms), everything)
    #: A word it has to say, whatever else it says.
    owed = [*words(within), *words(must)]
    found = []
    for row in visible_notes.texts(session):
        content = row.content or ""
        said = set(words(content)) | set(words(row.tags or ""))
        held = sum(ask_claim.same(t, said) for t in terms)
        if held >= need and _all_held(owed, said) and _names_held(question, content):
            heading = set(words(study.note_title(content, size=200)))
            found.append((held, sum(ask_claim.same(t, heading) for t in terms), row.id, content))
    found.sort(key=lambda r: (-r[0], -r[1], -r[2]))
    return [(held, note_id, content) for held, _, note_id, content in found]


def _enough(asked: int, everything: bool) -> int:
    """How many of the question's words a note must hold: all of one or two, else two thirds."""
    return asked if everything or asked <= 2 else -(-2 * asked // 3)


def _names_held(question: str, content: str) -> bool:
    """A name or a figure (a day, a year) typed in the question that the note lacks is another thing's note."""
    figures = re.findall(r"\b\d+\b", question)
    return all(re.search(rf"\b{re.escape(n)}", content, re.I) for n in [*_names(question), *figures])


def said(session: Session, question: str, words: Callable, *, everything: bool = False, within: str = "", must: str = "") -> tuple[str, list[dict], str] | None:
    """(the text, its grounding rows, the subject) when a note holds the question's words, else None.
    `everything`: only a note with every word; `within`: the words of a time the note must say as well;
    `must`: the one word it has to say."""
    asked = " ".join((question or "").split())
    if not _ASKS.search(asked):
        return None
    #: "Did I pay the gas bill" is not near the water bill: a yes or no question is about its every word.
    found = _rows(session, asked, words, everything or bool(_POLAR.match(asked)), within, must)
    if not found:
        return None
    best, note_id, content = found[0]
    terms = _terms(asked, words)
    shown = _shown(content, terms, words)
    if not shown:
        return None
    settle = f"{UNSETTLED} " if _POLAR.match(asked) else ""
    text = f"{settle}The closest note is {_link(content, note_id)}:\n\n" + "\n\n".join(map(_quoted, shown))
    also = [_link(c, i) for held, i, c in found[1:3] if held == best]
    if also:
        text += f"\n\n**Also:** {realise.join_items(also)}."
    return text, _cites(note_id, shown), " ".join(terms)


def _link(content: str, note_id: int) -> str:
    return f"[{study.note_title(content, size=60) or 'Untitled'}](#/notes/{note_id})"


def _cites(note_id: int, shown: list[str]) -> list[dict]:
    """A grounding row for each sentence shown; what is no sentence (a bare list) is one row whole."""
    rows = [{"note_id": note_id, "sentence": s} for b in shown for s in ([b] if _is_code(b) else ask_focus._sentences(b))]  # noqa: SLF001
    return rows or [{"note_id": note_id, "sentence": shown[0]}]
