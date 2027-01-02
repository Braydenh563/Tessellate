"""Whether a filing is asked about, and why (L-general-3201). Everything that asks reads it here: `manager` passes
the line and the verdict on, `service` the reason."""

from __future__ import annotations

from sqlalchemy import and_, or_

from tessellate.core.database import Category, Entry, UNCATEGORISED

#: `Entry.filing_state`: filed by the notebook's own words with no model (`ai/lexical_filing.py`,
#: INBOX 434): not the AI's decision, and said so, but like one in that a
#: later move by hand is a correction the next filing learns from.
WORDS_FILED = "words"
#: The reason given for a category offered only because it was used lately.
RECENT_WHY = "A category you used recently, not matched to this note."
#: Below this a filing is worth a person's look: the one line behind the card's "Check this" chip, the review
#: queue, `is:review` and the saved line (L-general-3201). Every reader calls `needs_check` or `unsure_filing`,
#: and the page is told the verdict, never the number. Measured 2026-12-22 on the filing sets in tests/fixtures
#: (315 words filings, 23 wrong): the old 50 caught none; 64, with a kind or an opening the words contradict
#: lowered under it (`filing_first.file_first`), catches 7 of the 23 and bothers 21 of the 292 right ones; 70
#: catches 11 and bothers 75. A small local model's filings of 60 held-out notes (53 filed, 12 wrong): 64 catches 4
#: and bothers 6 of the 41 right ones, and 70 catches no more and bothers 9. Held by tests/test_filing_check_1222.py.
REVIEW_CONFIDENCE = 64
#: What a words filing is worth once an edit took its words away: under the line, so the card and the queue ask.
EDITED_AWAY_CONFIDENCE = 40


def needs_check(entry) -> bool:  # noqa: ANN001
    """The app filed this note, is not sure of it, and nobody has settled it. A note still being filed is not one yet."""
    if entry.user_filed or (getattr(entry, "filing_state", "") or "") == "pending":
        return False
    return 0 < (entry.ai_confidence or 0) < REVIEW_CONFIDENCE


def unsure_filing():  # noqa: ANN201
    """`needs_check`'s number, as a query's clause."""
    return and_(Entry.ai_confidence > 0, Entry.ai_confidence < REVIEW_CONFIDENCE)


def waiting():  # noqa: ANN201
    """The notes waiting for a person to look at their filing, over `Entry` outer-joined to `Category`: the app was
    unsure or left them in Uncategorised, and nobody has settled it since. The one clause behind the queue, its count
    and the Statistics page's "notes to check". Not an archived note, which is out of the lists, nor a private one,
    which nothing files; nor one still being filed."""
    return and_(
        Entry.is_deleted.is_(False),
        Entry.is_draft.is_(False),
        Entry.is_board.is_(False),
        Entry.archived_at.is_(None),
        Entry.is_private.is_(False),
        Entry.user_filed.is_(False),
        or_(Entry.filing_state.is_(None), Entry.filing_state != "pending"),
        or_(Entry.category_id.is_(None), Category.name == UNCATEGORISED, unsure_filing()),
    )


#: Why an unsure filing is worth a look when no other category stands out.
LITTLE_WHY = "Little in your other notes says where this goes."
#: And when an edit took the words it was filed by away (`editing._reread_filing`).
EDITED_WHY = "You edited it after it was filed, and its words point elsewhere now."


def runner_up(names: list[str], reasons: dict[str, str]) -> str | None:
    """The first offered category the note's own words point to; one only used lately is not a runner-up."""
    return next((name for name in names if reasons.get(name) and reasons[name] != RECENT_WHY), None)


def check_why(entry, runner: str | None) -> str:  # noqa: ANN001
    """Why the app asks about a filing it is not sure of (L-general-3201), in one line."""
    if entry.filing_state == WORDS_FILED and entry.ai_confidence <= EDITED_AWAY_CONFIDENCE:
        return EDITED_WHY
    return f"It also reads like your {runner} notes." if runner else LITTLE_WHY
