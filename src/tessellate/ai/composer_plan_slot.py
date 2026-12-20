"""A plan asked for with no range gets one question, not a guess or a refusal (L-chat-701).

"Make a plan" and "build me a schedule" name no days, so the app asks which, with the likely answers as chips.
The chips say the whole ask ("Plan my week"), so a tap is a typed ask; a typed range ("next Monday", "the 3 days
after Christmas") is read against the question the last answer asked and becomes "plan <range>".
"""

from __future__ import annotations

import re
from dataclasses import replace

from tessellate.ai.composer_study_base import Ctx, Reply

MARK = "Which days should I plan?"
CHIPS = ["Plan my day", "Plan my week", "Plan next week"]
_BARE = re.compile(
    r"^(?:(?:please|can you|could you|can i get|i need|i want|help me)\s+)*(?:make|build|write|create|give|draw up|put together|set up|plan)\s+(?:me\s+|us\s+)?"
    r"(?:a|my)\s+(?:(?:study|weekly|daily|work|revision)\s+)?(?:plan|schedule|timetable|routine)(?:\s+for me)?(?:\s+please)?\W*$", re.I)
_PLAN = re.compile(r"^plan\s+(?:my\s+|the\s+)?(?:day|week|weekend|month)\W*$", re.I)


def asks(text: str) -> bool:
    """A plan with no range in it: "make a plan", "build me a study timetable"."""
    said = " ".join((text or "").split())
    return bool(_BARE.match(said)) and not _PLAN.match(said)


def question() -> Reply:
    return Reply(f"{MARK} Pick one or type your own, like “next Monday”.", asks=list(CHIPS))


def filled(ctx: Ctx) -> Ctx | None:
    """`ctx` with the typed range said as a plan ("next Monday" becomes "plan next Monday"), when the last answer asked for it."""
    said = " ".join((ctx.asked or ctx.question or "").split())
    if MARK not in (ctx.last_answer or "") or not said or len(said) > 60 or _BARE.match(said):
        return None
    return replace(ctx, question=f"plan {said}", asked=f"plan {said}")


def answer(ctx: Ctx) -> Reply | None:
    """The range question for a bare plan ask."""
    return question() if asks(ctx.asked or ctx.question or "") else None
