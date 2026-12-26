"""A note named by its title in "what is the latest on X" (the owner, 2026-12-13: "What is the latest on Uni
is done!! :D?" led with a neighbour that only shared its tag). That note leads, told as of its own day, and
what came after it follows in date order, each led by its day. Above `composer_digest_lines`, below
`composer_digest`."""

from __future__ import annotations

import re
from datetime import date
from tessellate.core.lazyre import lazy_compile
from tessellate.ai import composer
from tessellate.ai.composer_digest_sentences import Fact, _Out, _second_person
from tessellate.ai import composer_stale
from tessellate.ai.composer_digest_lines import _LATEST_ASK, _lines, _row
from tessellate.ai.composer_digest_tense import said_then

_LATEST_ON = lazy_compile(r"\b(?:latest|newest|update) (?:on|about|with|for)\s+(?:my |the )?(?P<x>.+?)\W*$", re.I)


def titled_as_asked(question: str, view) -> bool:  # noqa: ANN001
    """Whether a "latest on X" ask types `view`'s title as X, word for word ("Uni is done!! :D")."""
    found = _LATEST_ON.search(question or "")
    #: A title the note was given, or its heading: "Uni is done!! :D" opens its own body, so the view reads it
    #: as the first line rather than a heading.
    own = getattr(view, "titled", False) or str(view.note.get("title") or "").strip()
    title = re.sub(r"^(?:my|the)\s+", "", str(view.title or ""), flags=re.I) if own else ""
    words = re.findall(r"[a-z0-9]+", title.lower())
    #: A title of a word or two ("Sourdough") is also the subject's name: "latest on sourdough" is its newest note (W7b B7).
    return bool(found and len(words) >= 3 and re.findall(r"[a-z0-9]+", found.group("x").lower()) == words)


def _same_label_asked(lead: Fact, f: Fact, question: str) -> bool:
    """Asked for "goals for Q1", a fact under Q2 is another answer."""
    if not lead.label or f.label == lead.label:
        return True
    return not _label_asked(lead.label, question)


def _label_asked(label: str, question: str) -> bool:
    """The question names this label, "Q1" in "goals for Q1". Read from the
    raw words: the subject reader takes "Q1" for a window of dates."""
    asked = set(composer._words(question))  # noqa: SLF001
    return bool(label) and {composer._stem(w) for w in label.split()} <= asked


def named_views(facts: list[Fact], question: str, latest: bool) -> set[int]:
    """The notes a "latest on X" ask names by title: they lead the rank (`composer_digest._best`)."""
    return {id(f.view) for f in facts if titled_as_asked(question, f.view)} if latest else set()


def latest_on(out: _Out, lead: Fact, facts: list[Fact], question: str, today: date) -> bool:
    """Says "the latest on <the lead's title>" and returns True; False, saying nothing, for any other ask."""
    if not (_LATEST_ASK.search(question) and titled_as_asked(question, lead.view)):
        return False
    _latest_on_named(out, lead, facts, today)
    return True


def _latest_on_named(out: _Out, lead: Fact, facts: list[Fact], today: date) -> None:
    """That note first, by what it says rather than its title said back, led by its day; then the notes
    written since, oldest first, each led by its day."""
    title = re.findall(r"[a-z0-9]+", str(lead.view.title or "").lower())
    own = sorted((f for f in facts if f.view.id == lead.view.id), key=lambda f: f.sentence.order)
    said = [f for f in own if (w := re.findall(r"[a-z0-9]+", f.body.lower())) != title[:len(w)]] or own[:1]
    line, body = said_then(said[0].view, said[0].body, today)
    out.lines.append(line)
    out.rows.append(_row(body, said[0]))
    _lines(out, said[1:], 1)
    newer: dict[int, Fact] = {}
    for f in sorted(facts, key=lambda f: (f.view.written or date.min, f.sentence.order)):
        if f.view.written and lead.view.written and f.view.written > lead.view.written:
            newer.setdefault(f.view.id, f)
    for f in list(newer.values())[:2]:
        line, said = said_then(f.view, f.body, today)
        out.lines.append(line)
        out.rows.append(_row(said, f))


def then_said(out: _Out, view, facts: list[Fact], today: date) -> bool:  # noqa: ANN001
    """One fact whose "now" is weeks old, said as of its day as any digest line is (1213): the named category's
    one note (L-chat-654, "summarise my fitness notes") reads through `_this_note`, not `_say_fact`."""
    body = _second_person(facts[0].body) if len(facts) == 1 else ""
    if not body or not composer_stale.stale(body, view.written, today):
        return False
    line, cited = said_then(view, body, today)
    out.lines.append(line)
    out.rows.append(_row(cited, facts[0]))
    return True
