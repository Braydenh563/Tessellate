"""The part of a note the question's own words name: its heading, its ticked boxes, its guess at a reason, its rate.

"What didn't go well" was answered with what did, because the "not" is no word of the search; "what have I finished on
Orion" with what Orion is, though the ticked boxes say it; "why was my last loaf dense" with "your notes do not say
why" beside "Probably underproofed"; "how often should I feed the starter" with how many notes are titled for it; and
"how much is left in the Harbor budget" with every note's spending taken from the amount spent. The answer to each is
one marked place in one note, so each is read here and nothing is composed. None leaves the turn to the other readers.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_compare, ask_focus, ask_nearest, study

_LEAD = r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*"
_END = r"[?.!\s]*$"
_LEFT = re.compile(rf"{_LEAD}(?:how much(?: money)?|what)(?:(?:'s| is| do (?:i|we) have| have (?:i|we) got)(?: still)?)? (?:left|remaining)\b(?: (?:in|of|on|from|for))? (?P<of>.+?){_END}", re.I)
_LEFT_OF = re.compile(rf"{_LEAD}how much of (?P<of>.+? budget) (?:is|do (?:i|we) have) (?:still )?(?:left|remaining){_END}", re.I)
_SPENT_OF = re.compile(r"\b(?:spent|used|paid|gone)\b[^.;]*?\bof\b|\bof\b[^.;]*?\b(?:spent|used|paid|gone)\b", re.I)
_DONE = re.compile(rf"{_LEAD}what(?: \w+)? (?:have|did) (?:i|we) (?:already |just )?(?:finish|finished|complete|completed|tick off|ticked off|done|get done|tick|ticked)(?: so far)? (?:on|for|in|from) (?P<of>.+?)(?: so far)?{_END}"
                   rf"|{_LEAD}what(?:'s| is| has been) (?:already )?(?:done|finished|completed|ticked(?: off)?) (?:on|for|in) (?P<of2>.+?){_END}", re.I)
_TODO = re.compile(rf"{_LEAD}what(?:'s| is| are)(?: still)? (?:on|in) (?P<of>.+?)(?:'s)? (?:to[- ]?do|task|check)[- ]?(?:lists?|s)?{_END}", re.I)
#: "What's on my reading list": the plain items of the one note so titled; a packing or shopping list with boxes is the composer's.
_ITEMS = re.compile(rf"{_LEAD}what(?:'s| is| do i have)(?: still)? (?:on|in) (?:my|the|our) (?P<of>.+? list){_END}", re.I)
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(?!\[[ xX]\])(?P<text>\S.*)$")
_OFTEN = re.compile(rf"{_LEAD}how often (?:should|must|do|does|shall) (?P<what>.+?){_END}", re.I)
_SHOULD = re.compile(r"\b(?:should|must|shall)\b|\bneed\b", re.I)
_RATE = re.compile(
    r"\b(?:every|each) (?:(?:\d+|other|second|third|few|two|three|four|five|six|seven|eight|ten|twelve) )?(?:hour|day|night|morning|evening|week|fortnight|month|quarter|year|[a-z]+day)s?\b"
    r"|\b(?:once|twice|\w+ times) (?:a|an|per|each|every) \w+|\b(?:hourly|daily|nightly|weekly|fortnightly|monthly|quarterly|yearly|annually)\b", re.I)
_SAFE = re.compile(rf"{_LEAD}is it (?:\w+ )?(?:safe|ok|okay|fine|alright|all right|allowed|good|wise)(?: for (?:me|us))? to (?P<what>.+?){_END}", re.I)
_WARNS = re.compile(r"\b(?:do not|don['’]t|never|avoid|not safe|unsafe|not allowed|must not|should not|shouldn['’]t)\b", re.I)
#: A warning reaches to the end of its clause: "carrots are fine to eat raw, never the dough".
_CLAUSE = re.compile(r"[,;:]|\b(?:but|although|though|unless|except)\b", re.I)
_WHY = re.compile(rf"{_LEAD}(?:why|how come) (?:(?:is|are|was|were|did|do|does|has|have|had|am) )?(?P<what>.+?){_END}", re.I)
#: A guess is what the note says of the reason; "because" and its kin are the composer's.
_GUESS = re.compile(r"\b(?:probably|perhaps|maybe|likely|possibly|might be|may be|must have|may have|might have|i (?:think|suspect|reckon|guess)|looks like|seems|thanks to|down to|blame)\b", re.I)
_STATED = re.compile(r"\b(?:because|due to|the reason|owing to|caused by)\b", re.I)
_CHOICE = frozenset("choos chose chosen pick decid decis decision select opt went".split())
_TASK = re.compile(r"^\s*[-*+]\s*\[(?P<x>[ xX])\]\s*(?P<text>\S.*)$")
_HEAD = re.compile(r"^\s*#{1,6}\s+(?P<text>\S.*?)\s*#*\s*$")
_NOT = re.compile(r"\b(?:not|never|badly|wrong|poorly|(?:did|do|does|was|were|is|are|have|has|had|ca|wo|could|would)n['’]?t)\b", re.I)
_SMALL = frozenset("what which was were is are did does do had have has the a an my our your on in of for at from to about and i we it".split())
_FORMS = {"went": "go", "goes": "go", "going": "go", "gone": "go", "didnt": "not", "learnt": "learn", "learned": "learn"}

Row = tuple[int, str]
Said = tuple[str, int, str]


def _notes(session: Session) -> list[Row]:
    from tessellate.repo import visible_notes

    return [(row.id, row.content or "") for row in visible_notes.all_rows(session, boards=False)]


def _titled(notes: list[Row], thing: str, words: ask_claim.Words, holds: re.Pattern) -> Row | None:
    """The one note whose title holds the thing and whose lines hold what is asked; None when two do."""
    stems = words(thing)
    found = [n for n in notes if stems and all(ask_claim.same(w, set(words(study.note_title(n[1], size=60)))) for w in stems) and any(holds.match(line) for line in n[1].splitlines())]
    return found[0] if len(found) == 1 else None


def _checklist(notes: list[Row], thing: str, words: ask_claim.Words, *, done: bool) -> Said | None:
    note = _titled(notes, thing, words, _TASK)
    if note is None:
        return None
    note_id, content = note
    tasks = [m for m in map(_TASK.match, content.splitlines()) if m]
    asked = [m["text"].strip() for m in tasks if (m["x"] != " ") == done]
    what, name = ("done" if done else "still to do"), f"[{study.note_title(content, size=60)}](#/notes/{note_id})"
    if not asked:
        return f"{'Nothing is ticked yet' if done else 'Nothing is left to do'} in your {name} note: {len(tasks)} item{'s' if len(tasks) != 1 else ''}, {'none' if done else 'all'} done.", note_id, thing
    return f"{len(asked)} {what} in your {name} note:\n\n" + "\n".join(f"- {t}" for t in asked), note_id, thing


def _items(notes: list[Row], thing: str, words: ask_claim.Words) -> Said | None:
    """The items of a plain list, all of them: one was named and the rest went under "Also" (audit 1222)."""
    note = _titled(notes, thing, words, _BULLET)
    if note is None or any(_TASK.match(line) for line in note[1].splitlines()):
        return None
    note_id, content = note
    items = [m["text"].strip() for m in map(_BULLET.match, content.splitlines()) if m]
    count = f"{len(items)} things" if len(items) != 1 else "One thing"
    return f"{count} on your [{study.note_title(content, size=60)}](#/notes/{note_id}):\n\n" + "\n".join(f"- {t}" for t in items), note_id, thing


def _heading_words(text: str) -> set[str]:
    plain = re.findall(r"[a-z]+", re.sub(r"n['’]t\b", " not", text.lower()))
    return {_FORMS.get(w, w) for w in plain if w not in _SMALL} | ({"not"} if _NOT.search(text) else set())


def _sections(content: str) -> list[tuple[str, list[str]]]:
    """(the heading or label, the lines under it) of a note, its title aside."""
    out: list[tuple[str, list[str]]] = []
    for line in content.splitlines():
        label = re.match(r"^\s*(?:[-*]\s+)?\**(?P<head>[A-Z][^:.*]{3,40}?)\**:\**\s*(?P<body>.*)$", line)
        if head := _HEAD.match(line):
            out.append((head["text"], []))
        elif label and len(label["head"].split()) > 1:
            out.append((label["head"], [label["body"]] if label["body"].strip() else []))
        elif out and line.strip():
            out[-1][1].append(line.strip())
    return out[1:] if content.lstrip().startswith("#") else out


def _section(notes: list[Row], question: str, words: ask_claim.Words) -> Said | None:
    """The section headed with the question's own words, "not" among them; the question's other words name its note."""
    asked = _heading_words(question)
    #: "What is my gym plan" names a note or a thing to define, which the composer reads: only a doing names a section.
    if not re.match(rf"{_LEAD}what (?!(?:is|are|was|were|about)\b)", question, re.I) or len(asked) < 2:
        return None
    found = []
    for note_id, content in notes:
        named = _heading_words(study.note_title(content, size=60))
        for head, body in _sections(content):
            held = _heading_words(head)
            if body and len(held) >= 2 and held <= asked and ("not" in held) == ("not" in asked) and asked - held <= named:
                found.append((note_id, content, head, body))
    if not found:
        return None
    note_id, content, head, body = max(found, key=lambda f: f[0])
    text = f"{head.strip()}, {ask_focus._cited(note_id, content)}:\n\n" + "\n".join(line if re.match(r"[-*+]\s|\d+\.\s", line) else f"> {line}" for line in body[:8])  # noqa: SLF001
    return text, note_id, head


def _budget_left(notes: list[Row], thing: str, words: ask_claim.Words) -> Said | None:
    """"Spent $31,200 of $84,000": what is left is the second less the first."""
    stems = [w for w in words(thing) if w not in ("budget", "money")]
    for note_id, content in _holding(notes[::-1], stems, words):
        spent = [(s, pair) for s in ask_focus._sentences(content) if (pair := _spent_of(s))]  # noqa: SLF001
        named = [(s, pair) for s, pair in spent if all(ask_claim.same(w, set(words(s))) for w in stems)]
        #: A line that does not name the thing is its budget only when it is the note's one budget.
        if len(named or spent) != 1:
            continue
        sentence, (sign, left) = (named or spent)[0]
        verdict = f"{sign}{abs(left):,.10g} {'left' if left >= 0 else 'over'}"
        return f"{verdict}: {ask_compare._quoted(sentence)}, {ask_focus._cited(note_id, content)}.", note_id, thing  # noqa: SLF001
    return None


def _spent_of(sentence: str) -> tuple[str, float] | None:
    """(the currency, what is left) of "spent $31,200 of $84,000" or "of $84,000, $31,200 spent", else None."""
    figures = ask_compare._figures(sentence)  # noqa: SLF001
    if len(figures) != 2 or not _SPENT_OF.search(sentence) or not all(f.sign == figures[0].sign and f.sign and len(f.value) == 1 for f in figures):
        return None
    whole = [f for f in figures if re.search(r"\bof(?: (?:the|our|my|a))?\s*$", sentence[: f.at], re.I)]
    if len(whole) != 1:
        return None
    return figures[0].sign, 2 * whole[0].value[0] - sum(f.value[0] for f in figures)


def _holding(notes: list[Row], stems: list[str], words: ask_claim.Words) -> list[Row]:
    return [n for n in notes if stems and all(ask_claim.same(w, set(words(n[1]))) for w in stems)]


def _often(session: Session, notes: list[Row], question: str, what: str, words: ask_claim.Words) -> Said | None:
    """The rate a note gives; with "should", a note on the thing that gives none is shown as that."""
    stems = [w for w in words(re.sub(r"\b(?:i|we|be|need|needs|to|have)\b", " ", what, flags=re.I))]
    for note_id, content in _holding(notes, stems, words):
        title = set(words(study.note_title(content, size=60)))
        for sentence in ask_focus._sentences(content):  # noqa: SLF001
            said = set(words(sentence))
            #: "The cat is brushed daily" is no rate for feeding the cat: what the line leaves out, the title says.
            if _RATE.search(sentence) and any(ask_claim.same(w, said) for w in stems) and all(ask_claim.same(w, said | title) for w in stems):
                quote = ask_compare._quoted(sentence)  # noqa: SLF001
                return f"{quote}, {ask_focus._cited(note_id, content)}.", note_id, what  # noqa: SLF001
    if not _SHOULD.search(question):
        return None
    near = ask_nearest.said(session, what + "?", words)
    return (f"Your notes do not say how often. {near[0]}", near[1][0]["note_id"], what) if near else None


def _warned(notes: list[Row], what: str, words: ask_claim.Words) -> Said | None:
    """"Is it safe to eat raw dough" against "do not eat raw dough": no, in the note's words. A line without a warning
    is no yes, and is left to the other readers."""
    stems = words(what)
    for note_id, content in _holding(notes, stems, words):
        for sentence in ask_focus._sentences(content):  # noqa: SLF001
            if any(_WARNS.search(c) and all(ask_claim.same(w, set(words(c))) for w in stems) for c in _CLAUSE.split(sentence)):
                return f"No. {ask_compare._quoted(sentence)}, {ask_focus._cited(note_id, content)}.", note_id, what  # noqa: SLF001
    return None


def _why(notes: list[Row], what: str, words: ask_claim.Words) -> Said | None:
    stems = words(what)
    chosen = [w for w in stems if w in _CHOICE or w.startswith("choos")]
    rest = [w for w in stems if w not in chosen]
    for note_id, content in reversed(notes):
        held = set(words(content))
        if not rest or not all(ask_claim.same(w, held) for w in rest):
            continue
        if chosen:
            if held & _CHOICE and set(rest) <= set(words(study.note_title(content, size=60))) and (shown := _decision(content, words)):
                return f"{shown}, {ask_focus._cited(note_id, content)}.", note_id, what  # noqa: SLF001
        elif guess := _guess(content, rest, words):
            return f"{ask_compare._quoted(guess)}, {ask_focus._cited(note_id, content)}.", note_id, what  # noqa: SLF001
    return None


def _decision(content: str, words: ask_claim.Words) -> str:
    """What a decision's note says besides that it was decided and when."""
    title = set(words(study.note_title(content, size=60)))
    own = [s for s in ask_focus._sentences(content) if not set(words(s)) & _CHOICE and set(words(s)) - title and not _TASK.match(s)]  # noqa: SLF001
    return ask_compare._quoted(" ".join(own[:2])) if own else ""  # noqa: SLF001


def _guess(content: str, stems: list[str], words: ask_claim.Words) -> str:
    """The sentence that guesses at the reason, in the same paragraph as the thing asked about; none in a note that
    states a reason, which the composer reads."""
    if _STATED.search(content):
        return ""
    for block in re.split(r"\n\s*\n", content):
        sentences = ask_focus._sentences(block)  # noqa: SLF001
        at = next((i for i, s in enumerate(sentences) if any(ask_claim.same(w, set(words(s))) for w in stems)), None)
        near = [s for i, s in enumerate(sentences) if at is not None and 0 <= i - at <= 2 and _GUESS.search(s)]
        if near:
            return near[0]
    return ""


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> Said | None:
    """(the answer, the note it is from, what was asked about) when a note has the place the question names, else None."""
    asked = " ".join((question or "").split())
    if m := _LEFT.match(asked) or _LEFT_OF.match(asked):
        return _budget_left(_notes(session), m["of"], words)
    if m := _DONE.match(asked):
        return _checklist(_notes(session), m["of"] or m["of2"], words, done=True)
    if m := _TODO.match(asked):
        return _checklist(_notes(session), m["of"], words, done=False)
    if m := _ITEMS.match(asked):
        return _items(_notes(session), m["of"], words)
    if m := _OFTEN.match(asked):
        return _often(session, _notes(session), asked, m["what"], words)
    if m := _SAFE.match(asked):
        return _warned(_notes(session), m["what"], words)
    if m := _WHY.match(asked):
        return _why(_notes(session), m["what"], words)
    return _section(_notes(session), asked, words) if asked else None
