"""The sensitive hold (decision 6) and the person's own way out of it (L-general-599).

A note about health, money, the law or identity is offered, never filed, unless Settings says
otherwise. That held whole categories for good: three dentist notes filed by hand into Health &
Fitness and the fourth still waited. After two such hand filings the status offers a standing
rule for that topic ("File Health notes into Health & Fitness from now on"), kept in the
`sensitive_filing` preference and listed, with a way to stop it, in Settings."""

from __future__ import annotations

import logging
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.lexical_hold import _auto_file_sensitive, sensitive_subject

logger = logging.getLogger(__name__)

#: The preference: `{topic: category}`, the topics the person lets file themselves, and where.
PREF = "sensitive_filing"
#: This many notes of a topic filed by hand into one category earn the offer.
OFFER_AFTER = 2
#: The newest hand-filed notes read for the offer: a status call stays quick.
SCAN = 200
#: The switch's label in Settings, Notes and filing: the waits line names it.
SETTING = "File health, money and family notes by their words too"


def rules() -> dict[str, str]:
    """The standing rules, or none when there is no preference store."""
    try:
        from tessellate.core import deps

        kept = deps.get_config().get_preference(PREF, None)
    except Exception as exc:  # noqa: BLE001 - no config (a script, a bare test): no rules
        logger.debug("sensitive rules: no preference store (%s); filing goes on without standing rules", exc)
        return {}
    return {str(k): str(v) for k, v in kept.items()} if isinstance(kept, dict) else {}


def allows(topic: str | None, category: str | None) -> bool:
    """The person said notes of `topic` file into `category` from now on."""
    return bool(topic and category) and rules().get(topic) == category


def waits_line(topic: str) -> str:
    """Why a held note waits, and where the hold is turned off."""
    return f"It reads as {topic}, so it waits for you to choose. Settings can let these file themselves: “{SETTING}”."


def held(session: Session, call, entry_id: int | None) -> dict:  # noqa: ANN001
    """What the status says of a held note: its topic, the words' first choice, and the
    category a standing rule is offered for (two hand filings of the topic agree on it)."""
    return {"category": call.choices[0][0] if call.choices else None, "topic": call.held, "offer": offer(session, call.held, entry_id)}


def offer(session: Session, topic: str, exclude_entry_id: int | None = None) -> str | None:
    """The category the person has filed `OFFER_AFTER` notes of `topic` into by hand, or None."""
    from tessellate.core.database import Category, Entry
    from tessellate.entry import manager_text

    if rules().get(topic):
        return None
    rows = session.execute(
        select(Entry, Category.name).join(Category, Entry.category_id == Category.id)
        .where(Entry.user_filed == True, Entry.id != (exclude_entry_id or 0))  # noqa: E712
        .order_by(Entry.id.desc()).limit(SCAN)
    ).all()
    counts = Counter(name for entry, name in rows if subject_or_named(manager_text.readable_content(entry) or "", name) == topic)
    best = counts.most_common(1)
    return best[0][0] if best and best[0][1] >= OFFER_AFTER else None


def subject_or_named(content: str, category: str) -> str | None:
    """The sensitive topic of a note already in `category`, read as the hold reads it."""
    from tessellate.ai import taxonomy

    topic = sensitive_subject(content)
    return category if topic is None and category in taxonomy.sensitive_topics() else topic


def holds_sensitive(content: str, category: str | None = None) -> str | None:
    """The sensitive topic that keeps `content` from filing itself, or None.

    Decision 6 on every path (INBOX 770): `decide` holds a note the words
    would file; this is the same test for a category another filer chose
    (the embedder's nearest notes, the chat model's answer), so a health or
    money note is suggested, never filed, until Settings says otherwise."""
    if _auto_file_sensitive():
        return None
    from tessellate.ai import taxonomy

    topic = sensitive_subject(content)
    #: The category counts only when it is the sensitive topic itself
    #: ("Health", "Money"): a word of its name is not enough, or "Dad Jokes"
    #: would be held as Relationships (CI on e2f37a1eb, 11 tests).
    if topic is None and category in taxonomy.sensitive_topics():
        topic = category
    #: The person said where this topic goes from now on (L-general-599).
    return None if topic and allows(topic, category) else topic
