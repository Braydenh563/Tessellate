"""How long an answer is asked to be, read off the question before anything
reads its subject, and honoured on the answer (L-chat-420).

"Just give me the count of notes about bread" is a count, "list my notes about
bread in one line" a one-line list, "keep it short" or "briefly, ..." the lead
alone. Left in, those words were read as the subject: a search for "bread in
one line", a count line "about bread, just the number". `read` takes them off
(and the filler of "something about"), says which shape was asked, and turns
a bare "keep it short" into the turn before asked again; `shaped` cuts the
streamed answer to that shape (`api/chat_service.stream_lines`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator

from tessellate.core.listing import listed
from tessellate.core.sentence_end import SENTENCE_END

COUNT, LINE, SHORT = "count", "line", "short"

#: (pattern, replacement, the shape it asks for); each applied once, in turn, to the whole question.
_RULES = (
    (r"^(?:just |only )?(?:give me|tell me|show me) (?:just |only )?(?:the |a )?(?:count|number) of (?P<rest>.+)$", r"how many \g<rest>", COUNT),
    (r",? ?(?:(?:just|only) (?:the|a) (?:number|count)|(?:the )?(?:number|count) only)(?: please)?$", "", COUNT),
    (r",? ?(?:in|on) (?:just )?one line(?: please)?$|, ?one line(?: only| please)?$", "", LINE),
    (r",? ?(?:(?:keep|make) it (?:short|brief|quick)|be (?:brief|quick))(?: please)?$", "", SHORT),
    (r"^(?:(?:keep|make) it (?:short|brief))[,:.]? ", "", SHORT),
    (r"^(?:just|only) (?=(?:list|show|name|count|find)\b)", "", ""),
    #: "When did I last write something about bread": the subject is bread.
    (r"\b(write|wrote|written|say|said|jot|jotted|note|noted) something (?=about\b)", r"\1 ", ""),
)
#: "Briefly", "in short", "in a sentence" and "just tell me" are the composer's own length words
#: (`composer_body._BRIEF`): left in the question for it to read.
_COMPILED = tuple((re.compile(pattern, re.I), into, shape) for pattern, into, shape in _RULES)
_ALONE = re.compile(r"^(?:please )?(?:(?:keep|make) it (?:short|brief|shorter)|shorter|one line|in one line|just the (?:number|count))(?: please)?[.!]?$", re.I)


def alone(question: str) -> bool:
    """True for a turn that is only "keep it short" or "just the count": the turn before, asked again."""
    return bool(_ALONE.match(" ".join(str(question or "").split()).rstrip("?").rstrip()))


def read(question: str, history: Iterable[dict] = ()) -> tuple[str, frozenset[str]]:
    """(the question with its brevity words off, the shapes asked). A turn that is only "keep it short" asks
    the turn before again, shorter; with no turn before it is left as it was."""
    text = " ".join(str(question or "").split()).rstrip("?").rstrip()
    if _ALONE.match(text):
        return _again(question, text, history)
    shapes: set[str] = set()
    for pattern, into, shape in _COMPILED:
        cut = pattern.sub(into, text, count=1)
        if cut != text and (cut := cut.strip(" ,")):
            text = cut
            shapes |= {shape} - {""}
    if not shapes and text == " ".join(str(question or "").split()).rstrip("?").rstrip():
        return question, frozenset()
    return text, frozenset(shapes)


def _again(question: str, text: str, history: Iterable[dict]) -> tuple[str, frozenset[str]]:
    """"Keep it short" alone: the turn before asked again, in the shape asked."""
    before = next((str(t.get("question") or "") for t in reversed(list(history or ())) if t.get("question")), "")
    shape = COUNT if re.search(r"number|count", text, re.I) else LINE if re.search(r"line", text, re.I) else SHORT
    return (before, frozenset({shape})) if before else (question, frozenset())


_SENTENCE = re.compile(SENTENCE_END + r"\s+(?=[A-Z\[*“\"])")
_ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(\[[^\]]+\]\([^)]*\)|\*\*[^*]+\*\*|[^:–]+?)(?=[:–,]|$)")
_NUMBER = re.compile(r"\b(?:\d[\d,.]*|no|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|\w+ty(?:-\w+)?)\b", re.I)


def _one_line(paragraphs: list[str]) -> str:
    """The lead sentence and the list under it, said as one line."""
    lead = _SENTENCE.split(paragraphs[0].replace("\n", " "))[0].rstrip()
    items = [m.group(1).strip() for p in paragraphs[1:] for line in p.splitlines() if (m := _ITEM.match(line))]
    if not items:
        return lead
    #: "Here are your 4 matching notes, one short paragraph each:" says paragraphs that one line does not keep.
    lead = re.sub(r",? one (?:short )?(?:paragraph|line|sentence) each", "", lead)
    return f"{lead.rstrip('.:')}: {listed(items)}."


def bare(shapes: frozenset[str]) -> str:
    """The `persona_vary` kind of bare answer the shapes ask for, so a cut answer is never varied or dressed."""
    return "count" if COUNT in shapes else "line" if LINE in shapes else "plain" if SHORT in shapes else ""


#: A letter is written short, never cut to its subject line.
_A_LETTER = re.compile(r"(?:\*\*Subject:\*\*|(?:Dear|Hi|Hello)\b[^.!?]{0,40}$)")


def _whole(paragraphs: list[str], shapes: frozenset[str]) -> bool:
    """Whether there is nothing to cut, or a letter that would lose its point."""
    return not paragraphs or not shapes or COUNT not in shapes and bool(_A_LETTER.match(paragraphs[0]))


def shape_text(text: str, shapes: frozenset[str]) -> str:
    """The answer cut to the shape asked: a count's sentence, one line, or the lead alone."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    if _whole(paragraphs, shapes):
        return text
    if COUNT in shapes:
        sentences = [s for p in paragraphs[:2] for s in _SENTENCE.split(p.replace("\n", " "))]
        return next((s.strip() for s in sentences if _NUMBER.search(s)), paragraphs[0])
    if LINE in shapes:
        return _one_line(paragraphs)
    #: Short: the first paragraph, with the list it leads into said in one line.
    return _one_line(paragraphs) if paragraphs[0].rstrip().endswith(":") or len(paragraphs) > 1 and _ITEM.match(paragraphs[1]) else paragraphs[0]


_PASSED = {"status", "meta", "thinking", "heartbeat"}


def shaped(lines: Iterable[str], shapes: frozenset[str]) -> Iterator[str]:
    """The streamed turn's lines with its answer cut to `shapes`: the answer's deltas are held until the next
    line of another kind (or the end) and said once, cut; any answer after that is left out."""
    held: list[str] = []
    template: dict | None = None
    said = False
    for line in lines:
        try:
            event = json.loads(line)
        except (TypeError, ValueError):
            yield line
            continue
        kind = event.get("type") if isinstance(event, dict) else None
        if kind == "answer":
            if not said:
                template = template or event
                held.append(str(event.get("delta") or ""))
            continue
        if kind not in _PASSED and held and not said:
            said = True
            yield json.dumps({**template, "delta": shape_text("".join(held), shapes)}) + "\n"
        yield line
    if held and not said:
        yield json.dumps({**template, "delta": shape_text("".join(held), shapes)}) + "\n"
