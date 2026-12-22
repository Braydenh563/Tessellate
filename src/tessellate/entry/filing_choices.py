"""The categories a waiting note is offered, as its card and Tidy's row say them.

Both read the note's own status (`service._offered_categories`), so the card, the Capture line and Tidy
never disagree (L-general-618).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.entry import manager, service


def card_choices(session: Session, entry) -> dict | None:  # noqa: ANN001
    """What a card that waits for a category offers in one press: at most two categories the note's
    words point to, and a new one where they point to none it has. A note filed without being sure
    (`manager.needs_check`) is offered its runner-up, with the reason to look as `check` (L-general-3201).
    None for any other note."""
    if entry.is_private or entry.is_deleted:
        return None
    category = manager.category_name_for(session, entry)
    if category != manager.UNCATEGORISED:
        return _check_choice(session, entry, category) if manager.needs_check(entry) else None
    if entry.user_filed or entry.filing_state == "pending":
        return None
    names, reasons, proposal, _held, _why = service._offered_categories(session, entry, category)  # noqa: SLF001
    pointed = [name for name in names if reasons.get(name) and reasons[name] != service.RECENT_WHY]
    if not pointed and proposal is None:
        return None
    return {"categories": [{"name": name, "why": reasons[name]} for name in pointed[:2]], "new": proposal}


def _check_choice(session: Session, entry, category: str) -> dict:  # noqa: ANN001
    """What an unsure filing offers: its runner-up, if its words point to one, and the reason to look."""
    names, reasons, _proposal, _held, _why = service._offered_categories(session, entry, category)  # noqa: SLF001
    runner = service.runner_up(names, reasons)
    return {
        "categories": [{"name": runner, "why": reasons[runner]}] if runner else [],
        "new": None, "check": service.check_why(entry, runner),
    }


def by_hand_offer(session: Session, entry) -> tuple[str, str]:  # noqa: ANN001
    """`(detail, change)` of Tidy's row for a note nothing filed, read from the note's own
    status so the two never disagree: Tidy said "No clear match" where the card offered
    Work, Hobbies and People (L-general-618). Only choices the note's words point to count;
    which of them is right is the person's to say, so the row is never ticked."""
    category = manager.category_name_for(session, entry)
    names, reasons, _proposal, _held, why = service._offered_categories(session, entry, category)  # noqa: SLF001
    names = [name for name in names if reasons.get(name) and reasons[name] != service.RECENT_WHY]
    if not names:
        return "No clear match in your other notes", "File it by hand"
    offered = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]
    return why or reasons[names[0]], f"File it by hand: {offered}"
