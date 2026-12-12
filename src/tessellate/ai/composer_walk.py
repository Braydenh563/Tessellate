"""The no-model answer to Trace's "Generate from path": a walk along the path.

The path is a chain the person traced on the graph, notes in the order the
route visits them, and what they want from it is those notes read in that
order with the connection between each pair said. The composer's ordinary
answer ranks the attached notes by how well they match the instruction text
("write a cohesive, publishable narrative"), which put them in the wrong order
and added a line saying no note mentions "narrative" (owner, 2026-11-30).

So this is a shape of its own, chosen by a flag the page sends (`path_steps`,
never by reading the instruction's English): one step a note, in the order
given, each saying in one sentence how it joins the note before, both named,
then its first sentence or two quoted, so every step carries a citation.

A step is the link as Trace says it (`entry/paths.py`): "linked to (reason)"
is the person's own reason and is quoted as theirs; a reason the app deduced
("..., 72% confidence, deduced") is quoted as a guess; a shared tag, a reply
thread, a similar read, and a document or entity stop between two notes
("via entity “Paris”", from the page) each get their plain sentence. The
first build said "The link between them says" for a reasoned link and nothing
at all for the rest, which named neither note (L-graph-53). A bare string from
an older page is a reason. No note outside the path is read.
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import grounding
from tessellate.ai.composer_answer import _Answer
from tessellate.ai.composer_read import read_note

#: Sentences quoted per step: enough to say what the note holds, few enough
#: that five notes stay a page long.
PER_STEP = 2

#: Each link sentence: `{a}` and `{b}` are the two notes' names, `{x}` what joins them.
LINKS: dict[str, str] = {
    "reason": "{a} links to {b} because, in your words, “{x}”.",
    "guess": "{a} links to {b}, and the app's guess at why is “{x}”.",
    "link": "{a} is linked to {b}.",
    "tag": "{a} and {b} are both tagged #{x}.",
    "thread": "{a} and {b} are in the same reply thread.",
    "similar": "{a} and {b} read alike.",
    "entity": "{a} and {b} both name {x}.",
    "document": "{a} and {b} share the attached document “{x}”.",
    "": "From {a} the path goes on to {b}.",
}

PHRASES: dict[str, str] = {
    "walk_open": "Here is the path, one note at a time and in order.\n\n",
    "walk_start": "It starts with ",
    "walk_colon": ": ",
    "walk_reads": " It reads: ",
    "walk_break": "\n\n",
    "walk_so": "So ",
    "walk_reaches": " reaches ",
    "walk_in": " in {n} links.",
}

_REASON = re.compile(r"^linked to \((?P<x>.*?)(?P<guess>, \d+% confidence, deduced)?\)$")
_VIA = re.compile(r"^via (?P<kind>entity|document) “(?P<x>.*)”$")
_TAG = re.compile(r"^shares #(?P<x>\S+) with$")
_PLAIN = {"linked to": "link", "was replied to by": "thread", "is a reply to": "thread", "is related to": "similar"}


def link_kind(step: str) -> tuple[str, str]:
    """(kind, what joins them) for one step as the page sends it."""
    step = step.strip()
    if step in _PLAIN:
        return _PLAIN[step], ""
    for pattern, kind in ((_REASON, None), (_VIA, None), (_TAG, "tag")):
        found = pattern.match(step)
        if found:
            kind = kind or found.groupdict().get("kind") or ("guess" if found.group("guess") else "reason")
            return kind, found.group("x").strip()
    return ("reason", step) if step else ("", "")


def _say(out: _Answer, key: str, **fill) -> None:
    out.parts.append(("template", PHRASES[key].format(**fill)))


def _link_into(out: _Answer, previous, view, step: str) -> None:
    """The break before a step and the one sentence saying how it joins the note before."""
    _say(out, "walk_break")
    kind, joined = link_kind(step)
    if kind in ("reason", "guess") and not joined:
        kind = "link"
    for piece in re.split(r"(\{[abx]\})", LINKS[kind]):
        if piece == "{a}":
            out.name(previous)
        elif piece == "{b}":
            out.name(view)
        elif piece == "{x}":
            out.parts.append(("term", joined, previous.id))
        elif piece:
            out.parts.append(("template", piece))


def _quote_step(out: _Answer, view) -> None:
    #: The note's own words, whatever their kind: a list item is a step too.
    said = [s for s in view.sentences if s.kind in ("prose", "item", "task")][:PER_STEP]
    for j, s in enumerate(said):
        if j:
            out.parts.append(("template", " "))
        out.q(s, [])


def walk(notes: list[dict], steps: list[str], *, today: date) -> dict | None:
    """The composer result for `notes` read in the order given, `steps[i]` being
    the link from note i to note i + 1 as Trace says it ("" for none known).
    None with fewer than two readable notes: there is no path to walk."""
    views = [view for i, note in enumerate(notes) if (view := read_note(note, i)) is not None]
    if len(views) < 2:
        return None
    out = _Answer({v.id: v for v in views}, today)
    out.voice = "natural"
    _say(out, "walk_open")
    for i, view in enumerate(views):
        if i:
            _link_into(out, views[i - 1], view, steps[i - 1] if i - 1 < len(steps) else "")
            _say(out, "walk_reads")
        else:
            _say(out, "walk_start")
            out.name(view)
            _say(out, "walk_colon")
        _quote_step(out, view)
    _say(out, "walk_break")
    _say(out, "walk_so")
    out.name(views[0])
    _say(out, "walk_reaches")
    out.name(views[-1])
    _say(out, "walk_in", n=len(views) - 1)
    return {
        "readings": [],
        "text": out.text,
        "grounding": out.rows,
        "support": grounding.support("\n\n".join(row["sentence"] for row in out.rows), out.rows),
        "shape": "walk",
        "parts": out.parts,
        "next": [],
        "next_parts": [],
        "insights": [],
        "broad": False,
    }
