"""When a filing waits for the person: the sensitive-topic hold and the
ask-when-unsure setting, moved whole from `lexical_filing.py` (L-chat-928).

`lexical_filing` re-exports every name here, so callers and tests keep
reading them there. Imports run one way: this module imports nothing from it.
"""

from __future__ import annotations

import logging

#: The preference that lets a sensitive note file itself (decision 6).
PREF_AUTO_FILE_SENSITIVE = "auto_file_sensitive"
#: The preference that holds an unsure filing for the person (the owner,
#: 2026-11-11, HANDOVER decision 6). Off by default.
PREF_ASK_WHEN_UNSURE = "ask_when_unsure"
#: With it on, a filing under this confidence waits and the top choices are
#: offered; the number is the chip's (words 50 to 85, calibrated for a model's
#: pick). On the 120-note fixture, leave one out, it asks about a third of
#: what it files, and about a third of its mistakes (4 of 11 wrong, 20 right).
UNSURE_LINE = 70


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
    return topic


#: A note reads as a sensitive topic only when the sensitive topics hold at
#: least this share of what it is about (`taxonomy.topic_weights`, the whole
#: note): one stray word is not the subject. INBOX 1583: "Uni is done", a
#: final assignment, gym and golf, "paid for with my bonus" was held as
#: Finance (2.0 of 6.5, 0.31), because `strong_topics` lists by score then
#: name and Finance sorts before Fitness. "Gym then the GP about my knee" is
#: an even split (0.5) and still waits: the safe side of decision 6.
SENSITIVE_SHARE = 0.5


def sensitive_subject(content: str, hits: dict | None = None) -> str | None:
    """The sensitive topic `content` is about, weighed over the whole note,
    or None. The one test `decide` and `holds_sensitive` share."""
    from tessellate.ai import taxonomy

    hits = taxonomy.topic_hits(content) if hits is None else hits
    weights = taxonomy.topic_weights(content, hits)
    sensitive_set = taxonomy.sensitive_topics()
    total = sum(weights.values())
    held = sum(weight for topic, weight in weights.items() if topic in sensitive_set)
    if not total or held < SENSITIVE_SHARE * total:
        return None
    return next((topic for topic in taxonomy.strong_topics(content, hits) if topic in sensitive_set), None)


def _preference(key: str) -> bool:
    try:
        from tessellate.core import deps

        return bool(deps.get_config().get_preference(key, False))
    except Exception:  # noqa: BLE001 - no config (a script, a test without app state): the safe default
        logging.getLogger("tessellate.lexical_filing").debug("no preference store; %s is off", key, exc_info=True)
        return False


def _auto_file_sensitive() -> bool:
    return _preference(PREF_AUTO_FILE_SENSITIVE)


def ask_when_unsure() -> bool:
    """Whether the person asked to choose where an unsure filing goes."""
    return _preference(PREF_ASK_WHEN_UNSURE)


def is_unsure(confidence: int) -> bool:
    """A filing of this confidence waits for the person: the setting is on and
    the number is a real one under the line (0 is no filing at all)."""
    return 0 < confidence < UNSURE_LINE and ask_when_unsure()
