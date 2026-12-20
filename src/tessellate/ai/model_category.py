"""A model's category name at the bar (L-general-600, 601, 619).

A name is cleaned by `clean_category_name`; "Uncategorised" and junk are no
answer; a name the notebook lacks is a proposal chip, never a write.
"""

from __future__ import annotations

import contextvars
import logging

from tessellate.core.logbuffer import safe_value
from tessellate.entry.cleantext import clean_category_name

logger = logging.getLogger("tessellate.janitor")

#: The name the filing pass on this thread should carry to the note's chip.
_model_proposal: contextvars.ContextVar[str | None] = contextvars.ContextVar("model_proposal", default=None)


def take_model_proposal() -> str | None:
    """The name proposed on this thread, once."""
    name = _model_proposal.get()
    _model_proposal.set(None)
    return name


def remember_proposal(session, entry_id: int, name: str) -> None:  # noqa: ANN001
    """Keep the name with the note (`Entry.filing_proposal`), so a restart keeps the chip.
    Flushes; the caller's commit makes it final."""
    from tessellate.core.database import Entry

    entry = session.get(Entry, entry_id)
    if entry is not None and entry.filing_proposal != name:
        entry.filing_proposal = name
        session.flush()


def forget_proposal(entry) -> None:  # noqa: ANN001
    """The person chose a category (this one or another): the chip is answered."""
    if getattr(entry, "filing_proposal", ""):
        entry.filing_proposal = ""


def proposal_for(entry) -> str | None:  # noqa: ANN001
    return getattr(entry, "filing_proposal", "") or None


def known_category(existing: list[str], raw: object) -> tuple[str | None, str | None]:
    """`(name the notebook has, new name to propose)` for a model's answer."""
    clean = clean_category_name(raw if isinstance(raw, str) else str(raw or ""))
    if clean is None:
        return None, None
    key = clean.casefold()
    for name in existing:
        if name.casefold() == key:
            return name, None
    return None, clean


def known_category_or_propose(raw: object, existing: list[str]) -> str | None:
    """The notebook's category for the answer, or None with a new name left on
    this thread as a proposal."""
    known, proposed = known_category(existing, raw)
    if known is None and proposed is not None:
        _model_proposal.set(proposed)
        logger.info("janitor: the model named '%s', which the notebook lacks: proposed, not made", safe_value(proposed, 60))
    return known
