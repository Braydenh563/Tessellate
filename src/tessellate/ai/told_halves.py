"""One job of a line that names two: "I called the vet", of the plan "renew the passport and call the vet" (L-chat-7963).

The line is one tick, so ticking it for one of its jobs would lose the other, and saying that no job is about it was
untrue. The line stays open and what is left of it is named, with a reminder for that part one press away."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import factgraph, open_jobs, promises_deeds, promises_read, task_acts, told_done, told_undone

_AND = re.compile(r"\s*(?:,\s*(?:and |then )?|\band then\b|\band\b|\bthen\b|&|;)\s*", re.I)


def _is_doing(part: str) -> bool:
    """"call the vet": a doing and its thing. "Pepper" and "the milk" are more of the thing before."""
    verb, words = open_jobs.verb_and_words(part)
    first = part.split(" ", 1)[0].casefold()
    known = verb and (promises_deeds.is_known(verb) or told_undone.is_chore(first) or factgraph.is_verb(first))
    return bool(known and words - promises_read.words_of(verb))


def parts(line: str) -> list[str]:
    """The jobs a line names, or none of a line that is one job."""
    out: list[str] = []
    for piece in filter(None, _AND.split(line.strip().rstrip("."))):
        if _is_doing(piece):
            out.append(piece)
        elif out:
            out[-1] = f"{out[-1]} and {piece}"
        else:
            return []
    return out if len(out) > 1 else []


def split(session: Session, text: str, title) -> list[tuple[dict, list[str]]]:  # noqa: ANN001
    """The open jobs the message settles a part of, each with the parts still to do."""
    deeds = told_done.deeds(text)
    if not deeds:
        return []
    jobs = [*task_acts.open_items(session, title), *(p for d in deeds for p in open_jobs.of_plans(session, d.words, title, verb=d.verb))]
    found: list[tuple[dict, list[str]]] = []
    for job in (j for n, j in enumerate(jobs) if j not in jobs[:n]):
        named = parts(job["text"])
        left = [p for p in named if not any(told_done.settled(d, {"text": p}) for d in deeds)]
        if left and len(left) < len(named):
            found.append((job, left))
    return found


def offer(job: dict, left: list[str]) -> tuple[str, list[str]]:
    """What Chat says to it, and its buttons: what is left as a reminder, or the whole line ticked."""
    rest = " and ".join(p[:1].lower() + p[1:] for p in left)
    text = job["text"].strip().rstrip(".")
    whole = [] if len(text) > 60 else [f"Tick off {text[:1].lower()}{text[1:]}"]
    return f"That is part of it: {told_done.named(job)} stays open, with {rest} left.", [f"Remind me to {rest} tomorrow at 9am", *whole]
