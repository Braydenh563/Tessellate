"""What the user has taught the AI to remember, folded into its persona.

**This module exists because half the app was ignoring it.** The function
below used to live in `ai/agent.py` as `_persona_with_memory`, private, with
exactly one caller: `run_agent`. So a preference written through
`save_user_preference` or typed into Settings → "What it remembers" reached
the model in Request/agent mode and was silently absent from Ask, which is the
mode most questions are asked in. Nothing in the UI said so, and the setting
looked like it worked.

Prompted by the question "does the ai include those instructions??", which is
the right question and had two different answers depending on which box you
typed into. It has one now: `routes_chat` folds the stream in for the plain
librarian path, and `agent.build_agent_messages` calls the same function.

Its own module rather than `librarian.py` because both `agent` and `librarian`
need it and `agent` already imports `librarian`, putting it there and
importing it back would be the cycle CodeQL has flagged twice in this codebase.
"""

from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from tessellate.ai import adapt, directive_scope, librarian
from tessellate.core import private_turn

#: How much of the memory stream may ride along with the persona.
#:
#: `save_user_preference` lets the model write rules it will then be given back
#: on every later turn, which is a genuinely useful feature and also the one
#: shape of prompt text `agent.PROSE_BUDGET_CHARS` cannot see: that constant is
#: asserted against the *static* persona and TOOLS_GUIDE, so anything appended
#: at runtime slips past the very guard that exists to stop the system prompt
#: growing. A notebook that has been used for a year could otherwise hold
#: hundreds of these and quietly push the real question out of a 4k window.
#:
#: Newest wins when the budget is spent, a preference stated last month is
#: likelier to be current than one stated at setup.
MEMORY_STREAM_BUDGET_CHARS = 600

#: The longest single preference, by hand or by the model. One number for the
#: Settings field's `maxlength`, the route's body, the tool and the copy
#: (audit 1031 HR13: the field said 200 while a hand-written route took 2,000);
#: `tests/test_validation_copy.py` holds the field to it.
MAX_PREFERENCE_CHARS = 200

#: The recall tier (L-chat-845): facts searched per turn and carried only when they bear on the question. At most
#: this many characters and `RECALL_MAX_FACTS` facts, in the user message (the persona stays byte-stable for the prefix cache).
RECALL_BUDGET_CHARS = 450
RECALL_MAX_FACTS = 3
TIERS = ("core", "recall", "archive")
#: A question that asks for the archive tier by name reads it (L-chat-1463); no other turn does.
_ASKS_ARCHIVE = re.compile(r"\b(archive[ds]?|archiving)\b", re.I)


def persona_with_memory(session: Session, persona_prompt: str | None) -> str:
    """The persona, plus the standing preferences the user has taught the AI.

    Bounded on purpose (`MEMORY_STREAM_BUDGET_CHARS`) and newest-first: this
    text is resent on every round of every turn, and nothing downstream trims
    it, so an unbounded version is a slow leak that ends with a small model
    losing the actual question off the front of its window.

    Defensive about the query for a reason beyond tidiness, `run_agent` is
    also driven with lightweight stand-in sessions (the skill runner's, the
    test fakes'), and a notebook that predates the `user_preferences` table
    won't have one until migrations run. Losing the memory stream should cost
    the user their preferences on that turn, never the turn itself.
    """
    #: The conversation's own held directives ride on the persona (`directive_scope.prompt_line`):
    #: a private chat keeps them too, since they were said in it.
    base = " ".join(s for s in ((persona_prompt or librarian.DEFAULT_PERSONA).strip(), directive_scope.prompt_line()) if s)
    if private_turn.active() or adapt.ignoring():
        #: A private chat reads nothing it was taught (INBOX 1481); nor does a notebook with Adapt to me off.
        return base
    # Oldest-first in the prompt even though newest-first won the budget, so
    # the model reads them in the order they were taught.
    return " ".join([base, *(_core_line(row) for row in reversed(core_in_prompt(session)))]).strip()


def _core_line(row) -> str:  # noqa: ANN001  # a UserPreference
    return f"USER PREFERENCE: {(row.content or '').strip()}"


def core_in_prompt(session: Session) -> list:
    """The always-sent rows that fit the budget, newest first: what the prompt holds, and what Settings says it holds.

    A row that does not fit is passed over, not the end of the list: one long rule used to drop every older short one."""
    try:
        from sqlalchemy import select

        from tessellate.core.database import UserPreference

        rows = session.scalars(
            select(UserPreference)
            .where(UserPreference.active == True, UserPreference.tier == "core")  # noqa: E712
            .order_by(UserPreference.created_at.desc(), UserPreference.id.desc())
        ).all()
    except Exception:  # noqa: BLE001  # see `persona_with_memory`: never fail the turn
        logging.getLogger("tessellate.agent").debug(
            "memory stream unavailable for this turn", exc_info=True
        )
        return []
    kept, spent = [], 0
    for row in rows:
        size = len(_core_line(row))
        if (row.content or "").strip() and spent + size <= MEMORY_STREAM_BUDGET_CHARS:
            kept.append(row)
            spent += size + 1
    return kept


def told(session: Session, question: str, profile: str = "") -> list[str]:
    """What the model is told of the person beside their notes: the profile, the standing rows and the recalled ones."""
    core = [] if private_turn.active() or adapt.ignoring() else [(row.content or "").strip() for row in core_in_prompt(session)]
    return [text for text in (profile.strip(), *core, recalled_for(session, question).removeprefix(_RECALLED).strip()) if text]


#: Ahead of the recalled facts in the prompt.
_RECALLED = "Remembered from before, use only if it applies: "


def recalled_for(session: Session, question: str) -> str:
    """The recall-tier facts that share a word with the question, best first, inside `RECALL_BUDGET_CHARS` ("" for none).

    Active, answered facts only: an archived one is sent only when the question asks for the archive and a proposal is not yet a fact. A private chat reads
    nothing it was taught, as the persona's memory stream does not (INBOX 1481)."""
    if private_turn.active() or adapt.ignoring() or not (question or "").strip():
        return ""
    try:
        from sqlalchemy import select

        from tessellate.core.database import UserPreference

        tiers = ("recall", "archive") if _ASKS_ARCHIVE.search(question) else ("recall",)
        rows = session.scalars(
            select(UserPreference).where(
                UserPreference.active == True, UserPreference.proposed == False, UserPreference.tier.in_(tiers)  # noqa: E712
            )
        ).all()
    except Exception:  # noqa: BLE001  # never fail the turn over memory
        logging.getLogger("tessellate.agent").debug("recall tier unavailable for this turn", exc_info=True)
        return ""
    asked = _words(question)
    scored = sorted(((len(asked & _words(row.content or "")), -row.id, row) for row in rows), key=lambda t: t[:2], reverse=True)
    kept, spent = [], 0
    for score, _, row in scored[:RECALL_MAX_FACTS]:
        if score == 0 or spent + len(row.content) > RECALL_BUDGET_CHARS:
            continue
        kept.append((row.content or "").strip())
        spent += len(row.content)
    return _RECALLED + " | ".join(kept) + "\n\n" if kept else ""


def _words(text: str) -> set:
    """Lower-case words of four letters or more, with a plural s folded: "dentist" meets "dentists"."""
    return {w[:-1] if w.endswith("s") and len(w) > 4 else w for w in re.findall(r"[a-z]{4,}", (text or "").lower())}


def with_recalled(messages: list[dict], recalled: str) -> list[dict]:
    """The recall tier on the turn's own user message (the last one), ahead of the notes; the system prompt is untouched."""
    if recalled and messages and messages[-1].get("role") == "user":
        messages[-1]["content"] = f"{recalled}{messages[-1]['content']}"
    return messages
