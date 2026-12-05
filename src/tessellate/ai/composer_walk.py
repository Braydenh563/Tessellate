"""The no-model answer to Trace's "Generate from path": a walk along the path.

The path is a chain the person traced on the graph, notes in the order the
route visits them, and what they want from it is those notes read in that
order with the connection between each pair said. The composer's ordinary
answer ranks the attached notes by how well they match the instruction text
("write a cohesive, publishable narrative"), which put them in the wrong order
and added a line saying no note mentions "narrative" (owner, 2026-11-30).

So this is a shape of its own, chosen by a flag the page sends (`path_steps`,
never by reading the instruction's English): one step a note, in the order
given, each opening with a short joining phrase, the note named, and its first
sentence or two quoted, so every step carries a citation. A link's reason is
the person's own words and is quoted as theirs; a connection the app only
inferred ("shares a tag") is not a claim worth making here and is left out.
No note outside the path is read.
"""

from __future__ import annotations

from datetime import date

from tessellate.ai import grounding
from tessellate.ai.composer_answer import _Answer
from tessellate.ai.composer_read import read_note

#: Sentences quoted per step: enough to say what the note holds, few enough
#: that five notes stay a page long.
PER_STEP = 2

PHRASES: dict[str, str] = {
    "walk_open": "Here is the path, one note at a time and in order.\n\n",
    "walk_start": "It starts with ",
    "walk_next": "From there it reaches ",
    "walk_end": "It ends at ",
    "walk_colon": ": ",
    "walk_link": "The link between them says ",
    "walk_stop": ". ",
    "walk_break": "\n\n",
}


def _say(out: _Answer, key: str) -> None:
    out.parts.append(("template", PHRASES[key]))


def _link_into(out: _Answer, previous, reason: str) -> None:
    """The break before a step, and the person's own reason for the link if they gave one."""
    _say(out, "walk_break")
    reason = reason.strip()
    if reason:
        _say(out, "walk_link")
        out.parts.append(("term", f"“{reason}”", previous.id))
        _say(out, "walk_stop")


def _quote_step(out: _Answer, view) -> None:
    #: The note's own words, whatever their kind: a list item is a step too.
    said = [s for s in view.sentences if s.kind in ("prose", "item", "task")][:PER_STEP]
    for j, s in enumerate(said):
        if j:
            out.parts.append(("template", " "))
        out.q(s, [])


def walk(notes: list[dict], steps: list[str], *, today: date) -> dict | None:
    """The composer result for `notes` read in the order given, `steps[i]` being
    the reason the person gave the link from note i to note i + 1 ("" for none).
    None with fewer than two readable notes: there is no path to walk."""
    views = [view for i, note in enumerate(notes) if (view := read_note(note, i)) is not None]
    if len(views) < 2:
        return None
    out = _Answer({v.id: v for v in views}, today)
    out.voice = "natural"
    _say(out, "walk_open")
    for i, view in enumerate(views):
        if i:
            _link_into(out, views[i - 1], steps[i - 1] if i - 1 < len(steps) else "")
        _say(out, "walk_start" if i == 0 else "walk_end" if i == len(views) - 1 else "walk_next")
        out.name(view)
        _say(out, "walk_colon")
        _quote_step(out, view)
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
