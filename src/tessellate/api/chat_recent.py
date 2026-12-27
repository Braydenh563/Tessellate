"""The two suggestion rows: the questions asked before ("Ask again") and the
starter suggestions, kept from repeating each other.

Moved whole from `routes_chat.py` (audit AR3, gods-1101): the code is
unchanged, and `routes_chat` re-exports every name here that anything
reads, so `routes_chat.STARTER_SUGGESTIONS` still works. Imports run one way, down the
layer list in `routes_chat.py`'s docstring, never back to `routes_chat`.
"""

from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from tessellate.ai import ask_again
from tessellate.api.chat_request import ChatRequest
from tessellate.core import question_seal
from tessellate.repo import chat_pool as chat_pool_repo

log = logging.getLogger("tessellate.chat")


#: **Asking and requesting are logged apart, and this is why.** Reported
#: directly: "tasks that I have put in the agent show in the 'ask' again
#: section, the things that I will ask the agent are different to what I would
#: ask if searching in my notebook."
#:
#: Every turn through this module used to write one `queried`/`chat` audit row,
#: so "Ask again", which reads that log, offered back "tag everything about
#: the trip" and "delete the draft" as though they were questions about the
#: notebook. They are instructions, they have already been carried out, and
#: running one a second time from a chip is at best pointless and at worst a
#: repeat of an action the user did not mean to repeat.
#:
#: The rule the user gave, in their words: "if I was in the chat and using the
#: 'ask' mode, then those queries should count, but only those, and my previous
#: requests in the 'ask' subtab in notes should be registered." So the two
#: reading surfaces: the Notes tab's Ask box (`notes_only`) and the Chat tab
#: in Ask mode (tools off): write `chat`; Request mode and the Ctrl+Shift+A
#: palette, both of which act, write `agent`. Both stay in the audit log, which
#: is a record of what happened and should not lose the requests; only the
#: chip row narrows.
ASK_SURFACE = "chat"


AGENT_SURFACE = "agent"


def _feature_for(body: "ChatRequest") -> str:
    """Which feature row a turn runs under: the Ask box or the Chat tab.

    Both post here. `notes_only` is set by the Notes tab's Ask box and never
    by the Chat tab (see the field), so it is the one fact that already tells
    the two apart without a second flag to keep in step.
    """
    return "ask" if body.notes_only else "chat"


def _recent_questions(session: Session, limit: int = 5) -> list[str]:
    """The last `limit` distinct questions asked at the Ask box, newest first.
    Read straight from the audit log, no extra bookkeeping.

    Scoped to `ASK_SURFACE`, so an instruction given to the agent is never
    offered back as something to ask again.

    **Clearable, without editing the log** (the owner, 2026-10-10: "There's
    no way to clear your ask history"; "no way to ... delete individual
    records??"). The log is a history, so nothing is deleted from it: Clear
    history writes a `cleared` row, and walking back stops there; forgetting
    one chip writes a `forgot` row naming it, which hides the earlier askings
    of that question and not a later one."""
    if question_seal.hiding(session):
        return []  # locked: a sealed question reads as the placeholder, an older plain one is hidden too (L-general-804)
    rows = chat_pool_repo.ask_log(session, ("queried", "forgot", "cleared", "remembered"), ASK_SURFACE, 100)
    questions: list[str] = []
    passed: set[str] = set()
    meant: set[tuple] = set()
    #: A `remembered` row is Undo of a `forgot` or `cleared` one (INBOX 898):
    #: it names that row's id, and walking back, the row it names no longer counts.
    lifted: set[str] = set()
    for row in rows:
        if row.action == "remembered":
            lifted.add(row.detail or "")
            continue
        if str(row.id) in lifted:
            continue
        if row.action == "cleared":
            break
        if row.action == "forgot":
            passed.add(_asked_key(row.detail or ""))
        elif row.detail and row.detail != question_seal.QUESTION_HIDDEN and _asked_key(row.detail) not in passed:
            #: One question however it was typed, as it was last: "What do I need" and "what do I need" stood side by side.
            passed.add(_asked_key(row.detail))
            #: Read before it is counted, so small talk does not use up a question's place ("yeah", "why"; L-general-12852).
            #: Asked in other words since, it is the same question: "where is the spare key" took all three places.
            means = ask_again.same_ask(row.detail)
            if ask_again.worth_asking_again(row.detail) and means not in meant:
                questions.append(row.detail)
                meant |= {means} - {None}
        if len(questions) == limit:
            break
    return questions


def _asked_key(question: str) -> str:
    """One spelling of a question, for comparing the two suggestion rows.

    Case, spacing and the mark at its end: "where is the key" and "Where is the key?" stood side by side. Which wordings mean
    the same is `ask_again.meaning_of`'s."""
    return " ".join(question.split()).casefold().rstrip(" ?.!") or question


#: **The two suggestion rows do not show each other's chips.** Reported (INBOX
#: 120, the owner): "the try asking and ask again suggestions are nearly
#: identical", with "Try asking:" above "Ask again:" and two of the five chips
#: below repeating the row above word for word. The rows answer different
#: questions, what you could ask and what you already asked, so neither should
#: be showing the other's answer.
#:
#: The rule, decided with the report: the history row wins a duplicate, because
#: it is a fact about this notebook rather than something generated, and the
#: generated row fills the gap with its next candidate. Which is why this is
#: settled here, on the server that builds both rows, rather than in the two
#: independent `loadSuggestions`/`loadRecentQuestions` calls in the client,
#: where it would depend on which request came back first.
SUGGESTIONS_SHOWN = 4


#: Where a suggestion names its subject, so what stands before is its kind: "What have I saved | about jokes?".
_NAMED = re.compile(r" (?:about|in|on) ")


def _fill(candidates: list[str], asked: list[str], shown: int = SUGGESTIONS_SHOWN) -> list[str]:
    """The first `shown` candidates that neither repeat each other nor ask what "Ask again" already offers, in whatever words
    ("jokes" there, "What have I saved about jokes?" here).

    Fewer than the four cards are for a list read top to bottom (the Ask page), where "What have I saved about ..." three
    times over is one suggestion: one of each kind leads."""
    said = {_asked_key(question) for question in asked}
    meant = {ask_again.meaning_of(question) for question in asked} - {frozenset()}
    picks: list[str] = []
    for candidate in candidates:
        key = _asked_key(candidate)
        if key not in said and ask_again.meaning_of(candidate) not in meant:
            said.add(key)
            picks.append(candidate)
    if shown < SUGGESTIONS_SHOWN:
        kinds = [_NAMED.split(pick)[0] for pick in picks]
        picks = [pick for n, pick in sorted(enumerate(picks), key=lambda at: kinds[: at[0]].count(kinds[at[0]]))]
    return picks[:shown]


# Shown when the chat is empty, to teach the feature (Round 1).
STARTER_SUGGESTIONS = [
    "What have I saved recently?",
    "Summarise my notes.",
    "What are my most common topics?",
    "What did I save this week?",
]


#: Shown when the notebook has no notes at all (L-chat-792): each one works with nothing saved, unlike
#: "What have I saved recently?", which can only answer "Nothing yet".
EMPTY_STARTERS = [
    "Write my first note",
    "Add example notes",
    "What can you do?",
    "How do I get started?",
]


def _about(name: str) -> str:
    """A category name as the object of "What have I saved about ...?".

    Lower-cased word by word as a noun in running text ("Travel plans" to
    "travel plans"), but a word with capitals inside it is a name and keeps
    them ("iPhone"), as does the app's own name, and a category already named
    "About X" gives "X": the seeded notebook's "About Tessellate" came out as
    "What have I saved about about ..." (the devibe pass, a 1440 still of the
    empty chat).
    """
    words = name.split()
    if len(words) > 1 and words[0].lower() == "about":
        words = words[1:]
    return " ".join(
        w if w in _NAMES or any(c.isupper() for c in w[1:]) else w.lower() for w in words
    )


#: Proper nouns `_about` keeps capitalised although they have no inner capital.
_NAMES = frozenset({"Tessellate"})


#: At most this many subjects become chips under a hello or a capability answer.
OWN_SHOWN = 3


def own_subjects(session: Session, limit: int = OWN_SHOWN) -> list[str]:
    """The notebook's own subjects, most used first: its categories, then its
    tags, each as the object of "What have I saved about ...?". Empty for an
    empty notebook. A name with a fence marker is a planted instruction, not
    a topic (L-chat-512)."""
    from tessellate.ai import fence, slash_more
    from tessellate.entry.manager import UNCATEGORISED

    names = [name for name, _n in slash_more.category_counts(session)[0] if name != UNCATEGORISED]
    names += [tag for tag, _n in slash_more.tag_counts(session).most_common(limit * 2)]
    subjects: list[str] = []
    for name in names:
        about = _about(str(name).lstrip("#")).strip()
        if about and not fence.carries_marker(about) and about.lower() not in {s.lower() for s in subjects}:
            subjects.append(about)
    return subjects[:limit]


def space_name(session: Session) -> str:
    """The name of the space the session reads, "" for All spaces or a private space (its name is not said; L-chat-868)."""
    from tessellate.repo import spaces

    space = session.info.get("workspace_id")
    row = spaces.find(session, space) if space and space != "all" else None
    return "" if row is None or row.is_private else row.name


def own_asks(session: Session) -> list[str]:
    """Next questions about the person's own notes, for a turn with no subject
    of its own (a hello, "what can you do?"): never the generic trio (the
    owner, 2026-12-13: "doesnt suggest a follow up")."""
    try:
        return [f"What have I saved about {subject}?" for subject in own_subjects(session)]
    except Exception as exc:  # noqa: BLE001  # an unreadable notebook offers the older chips
        log.debug("own_asks: notebook unreadable (%s); the older chips stand", exc)
        return []
