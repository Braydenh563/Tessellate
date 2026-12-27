"""What the worked-figure readers (`composer_worked`) share: the live notes, a note's sentences, which note a
question is about, how an amount is said and the reply that names its note. No model, and no sum of anything a
note does not write.
"""

from __future__ import annotations

from tessellate.ai import composer_frame, composer_study, study
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.core import task_line
from tessellate.core.lazyre import lazy_compile

#: "£1,150", "82.4", "260": the figure and its sign.
AMOUNT = r"(?P<cur>[£$€])?\s?(?P<n>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
_SPLIT = lazy_compile(r"(?<=[.!?])\s+(?=[A-Z0-9(£$€\-])|\n+")
_MARK = lazy_compile(rf"^\s*(?:[-*]\s*)?(?:{task_line.BOX}\s*)?")
_TICKED = lazy_compile(rf"^\s*(?:[-*]\s*)?\[{task_line.DONE}\]")


def number(text: str) -> float:
    return float(text.replace(",", ""))


def said(value: float, cur: str = "") -> str:
    """A figure as written in a note: whole numbers bare, else two places for money and one decimal otherwise."""
    whole = abs(value - round(value)) < 0.005
    if whole:
        return f"{cur}{round(value):,}"
    return f"{cur}{value:,.2f}" if cur else f"{value:,.2f}".rstrip("0").rstrip(".")


def live(ctx: Ctx) -> list[dict]:
    return [n for n in ctx.notes if not n.get("archived") and not n.get("draft")]


def title(note: dict) -> str:
    return composer_frame.note_title(str(note.get("content") or ""))


def sentences(note: dict, ticked: bool = True) -> list[str]:
    """The note's lines and sentences, list marks off; `ticked` False leaves out what is ticked off."""
    out = []
    for raw in _SPLIT.split(str(note.get("content") or "")):
        if not ticked and _TICKED.match(raw):
            continue
        if text := _MARK.sub("", raw).strip():
            out.append(text)
    return out


def stems(text: str) -> set[str]:
    return {w[:-2] if w.endswith("'s") else w for w in study.content_stems(text)}


_ASKING = "what whats how much many does do did is are was were am be my our the of me i we a an"


def noise(words: str) -> frozenset:
    """The words of an ask that name no note, each as written and as `stems` gives it."""
    every = f"{_ASKING} {words}".split()
    return frozenset(every) | frozenset(x for w in every for x in stems(w))


def overlap(wanted: set[str], note: dict) -> int:
    """How much the note is about the asked words: a title word counts twice."""
    return 2 * len(wanted & stems(title(note))) + len(wanted & stems(str(note.get("content") or "")))


def best(notes: list[dict], wanted: set[str]) -> dict | None:
    """The note most about `wanted`, the newest on a tie; None when none holds any of them."""
    scored = [(overlap(wanted, n), -i, n) for i, n in enumerate(notes)]
    top = max(scored, key=lambda s: s[:2], default=None)
    return top[2] if top and top[0] else None


def reply(line: str, *cited: tuple[dict, str]) -> Reply:
    """The line, naming the note it was worked from, with that note as the turn's grounding."""
    notes = list({n["id"]: n for n, _s in cited}.values())
    named = " and ".join(composer_study._link(n) for n in notes)  # noqa: SLF001
    out = Reply(f"{line} From your {named} note{'s' if len(notes) > 1 else ''}.")
    out.cites = [{"note_id": n["id"], "sentence": s} for n, s in cited]
    return out
