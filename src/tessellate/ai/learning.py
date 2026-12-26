"""What the notebook learned from being corrected (WORLD_CLASS_PLAN 15, I7).

A correction is the record of the app getting something wrong and the person
putting it right: a note re-filed out of the category the AI chose, a
suggested link dismissed, a search result opened after a question the ranking
answered badly, a resurfacing card sent away for good. Each one is a fact
about this notebook that no model was trained on and no amount of prompting
will rediscover, so each one is written down and read back by the thing that
is about to make the same decision again.

**Where corrections are stored, and why there is no new table.** The spec
(`tests/test_learned_spec.py`) names a `corrections` table; this module keeps
them in `AuditLog`, as `action="correction"` rows, and is the layer over that.
The reason, recorded because standing order 3 says a decision is not remade:

- There is already exactly one store, and it already works. A filing
  correction has been written by `entry/manager.update_entry_with_correction`
  and read by `ai/librarian.filing_corrections` since Brief 13. A second
  table beside it would mean two places a correction can live, which is the
  shape that ends with one of them quietly going stale.
- `AuditLog` is the event log Brief 7 built up: it has the
  `ix_audit_log_entity` index, a retention rule, compaction, and a feed that
  renders it. A corrections table would need all four again.
- The spec's own header allows it: "Module and function names below are the
  contract; a session that needs a different shape changes the test in the
  same commit, with the reason." This is that reason. The *functions* are
  exactly as specified; only the storage differs.

**What a boost is.** Corrections are facts; a boost is what a pile of the
same fact adds up to. `boosts()` folds the rows into a weight per subject,
bounded at `MAX_BOOST` so fifty corrections cannot drown the signal the
ranking is supposed to be using, and `decayed()` halves a weight every
`HALF_LIFE_DAYS`, so a rule the person has stopped reasserting fades instead
of becoming permanent. Both are deliberately arithmetic rather than learned:
there is no training here, and nothing to go wrong that a person cannot see
and undo.
"""

from __future__ import annotations

import json
import logging
import math
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tessellate.ai import adapt
from tessellate.core.database import LIKE_ESCAPE, like_escape
from tessellate.core.database_models_more import AuditLog
from tessellate.core.logbuffer import safe_value

#: The most any pile of corrections is allowed to be worth. A boost is a nudge
#: to a ranking that already works, not a replacement for it: without a
#: ceiling, a question asked fifty times would pin one note to the top of
#: every search that shared a word with it.
MAX_BOOST = 1.0

#: How long a correction stays worth half of what it was. Thirty days is the
#: span over which "I always file these under Projects" stops being true
#: without anyone saying so, and it is the number the spec measures against.
HALF_LIFE_DAYS = 30.0

#: What one correction is worth before the ceiling and the decay. Small on
#: purpose: two of the same correction is the point at which a preference is
#: worth acting on, which is also what `centroid_excluded` reads.
PER_CORRECTION = 0.25

#: How many corrections away from a category make it wrong for notes like
#: these. Two, matching the spec, and matching the intuition: once is a
#: mistake, twice is a rule.
EXCLUDE_AFTER = 2

#: The kinds this module knows. Kept as a set so a typo in a `kind=` argument
#: is an error at the call rather than a row nothing will ever read back.
KINDS = frozenset(
    {
        "refile",
        "open_after_ask",
        "dismiss_link",
        # A suggested link the person made (GRAPH_PLAN KG9). Feeds no boost
        # family: with `dismiss_link` it feeds `signal_weights`, which signals
        # of a suggestion are worth believing in this notebook.
        "accept_link",
        # The suggestions inbox's other three kinds (KG9 part two): an entity
        # merge, a link type, a tension. Each feeds `signal_weights` through
        # its own accept and dismiss pair; a dismissal also keeps that one
        # suggestion from coming back.
        "accept_merge",
        "dismiss_merge",
        "accept_link_type",
        "dismiss_link_type",
        "accept_tension",
        "dismiss_tension",
        "dismiss_resurface",
        # The two the derived facts table writes (I9). They feed no boost
        # family: a deleted fact is already stopped from returning by its own
        # tombstone, and these rows exist so that "what has the app been
        # getting wrong" is answerable in one place rather than two.
        "delete_fact",
        "edit_fact",
        # The open questions view (I3, row 7): a question dropped, reopened,
        # or marked answered by hand. No boost family; recorded so "what has
        # the app been getting wrong" includes the answers it found.
        "drop_question",
        # The person's own name for a topic (WORLD_CLASS 23, decision 7):
        # written when they merge one category into another in Tidy, read
        # by `lexical_filing.personal_lexicon` with their refiles.
        "alias",
        "reopen_question",
        "answer_question",
        # An insight line's two buttons (CHAT_PLAN decision 60): a dismissal
        # keeps that insight and its near-variants away (`insights.memory`);
        # a confirmation is written as a fact too, and recorded here so the
        # corrections log says what the person vouched for.
        "confirm_insight",
        "dismiss_insight",
        # A cited line's two buttons (CHAT_PLAN B31 and B32, `ai/verdicts.py`):
        # the note's sentence is wrong, or is true in the person's own word.
        # The verdict rows stop or pin it; these say so in the log.
        "wrong_fact",
        "pin_fact",
        # A whole answer marked not right (audit 1028 E59): one row per note
        # it cited, against the question. `search_down` reads it: those notes
        # are read last for a question like that one, and left out once the
        # person has said so `EXCLUDE_AFTER` times.
        "wrong_answer",
        # A further category the person took off a note (L-general-695): the
        # filer never puts that one back on that note (`refused_also`).
        "also_refused",
    }
)

#: Which family of boost each kind feeds. `boosts(kind="filing")` and
#: `boosts(kind="search")` are what the spec asks for, and they are groups of
#: correction kinds rather than kinds themselves: filing learns from re-files,
#: search learns from what got opened after a question.
FAMILIES: dict[str, tuple[str, ...]] = {
    "filing": ("refile",),
    "search": ("open_after_ask",),
    "search_down": ("wrong_answer",),
    "links": ("dismiss_link",),
    "resurface": ("dismiss_resurface",),
}


@dataclass(frozen=True)
class Correction:
    """One recorded correction, in the shape the spec reads it back in.

    `from_value`/`to_value` rather than `from`/`to` because `from` is a Python
    keyword; the stored payload keeps the short names, which is what
    `librarian.filing_corrections` has always read.
    """

    id: int
    kind: str
    subject: dict[str, Any]
    from_value: str | None
    to_value: str | None
    excerpt: str
    at: Any


def _payload(row: AuditLog) -> dict:
    raw = row.payload
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def sealed_entry_ids(session: Session, ids: Iterable[int | None]) -> set[int]:
    """Which of these notes are private, or live in a private space (L-general-609).

    The reader's half of the rule: a correction's excerpt is a copy of a note's
    words, so it is quoted only while the note is public. Asked of the note,
    not of the row, so a row written before the note turned private is safe too.
    """
    from tessellate.core.database import Entry, Space

    wanted = {int(i) for i in ids if i}
    if not wanted:
        return set()
    spaces = set(session.scalars(select(Space.id).where(Space.is_private.is_(True))))
    rows = session.execute(select(Entry.id, Entry.is_private, Entry.workspace_id).where(Entry.id.in_(wanted))).all()
    return {i for i, private, space in rows if private or (space and space in spaces)}


def about_private(session: Session, ids: Iterable[int | None]) -> bool:
    """Whether any of these notes is private, or can't be seen from here (a locked private space hides its rows)."""
    from tessellate.core.database import Entry

    wanted = {int(i) for i in ids if i}
    if not wanted:
        return False
    seen = set(session.scalars(select(Entry.id).where(Entry.id.in_(wanted))))
    return seen != wanted or bool(sealed_entry_ids(session, wanted))


def _notes_named(kind: str, subject: dict[str, Any]) -> list[int]:
    """The notes a correction is about: `entry_id`, and the `a` and `b` of a link or a tension (a merge's are entities)."""
    keys = ("entry_id",) if kind.endswith("_merge") else ("entry_id", "a", "b")
    return [subject[k] for k in keys if isinstance(subject.get(k), int)]


def unsealed_rows(session: Session, rows: list[AuditLog]) -> list[AuditLog]:
    """`rows` without the ones about a private note: the reader's rule for anything quoted in a prompt."""
    sealed = sealed_entry_ids(session, [row.entity_id for row in rows])
    return [row for row in rows if row.entity_id not in sealed]


def _as_correction(row: AuditLog, sealed: frozenset[int] | set[int] = frozenset()) -> Correction:
    payload = _payload(row)
    subject = payload.get("subject")
    if not isinstance(subject, dict):
        # A row written before this module existed: `update_entry_with_correction`
        # stored the entry id on the row itself and nothing else, so the subject
        # is reconstructed rather than treated as missing. This is the whole
        # point of keeping one store: yesterday's corrections still count.
        subject = {"entry_id": row.entity_id} if row.entity_id else {}
    return Correction(
        id=row.id,
        kind=str(payload.get("kind") or "refile"),
        subject=subject,
        from_value=(payload.get("from") or None),
        to_value=(payload.get("to") or None),
        excerpt="" if row.entity_id in sealed else str(payload.get("excerpt") or ""),
        at=row.created_at,
    )


def record(
    session: Session,
    *,
    kind: str,
    subject: dict[str, Any],
    from_value: str | None = None,
    to_value: str | None = None,
    excerpt: str = "",
) -> Correction:
    """Write one correction. The only writer.

    Not routed through `events.record`: a correction must never be folded into
    the write that provoked it. `entry/manager.update_entry_with_correction`
    already says why at length, and the short version is that a correction is
    a second, separately readable fact about the same moment, and folded into
    the edit it is invisible to the query that looks for it.
    """
    if kind not in KINDS:
        logging.getLogger("tessellate.learning").warning(
            "unknown correction kind %s; known: %s", safe_value(kind, 60), sorted(KINDS)
        )
        raise ValueError("That isn't a kind of correction the notebook learns from.")
    payload: dict[str, Any] = {"kind": kind, "subject": dict(subject)}
    if from_value is not None:
        payload["from"] = from_value
    if to_value is not None:
        payload["to"] = to_value
    # L-general-665: the writer's half of the L-609 rule, for every kind that
    # quotes a note: a private note's words are never stored in the first place.
    if excerpt and not sealed_entry_ids(session, [subject.get("entry_id")]):
        payload["excerpt"] = " ".join(excerpt.split())[:200]
    row = AuditLog(
        action="correction",
        entity_type="entry",
        entity_id=subject.get("entry_id"),
        detail=f"{kind}: {from_value or ''} -> {to_value or ''}".strip(),
        payload=payload,
        actor="user",
    )
    if adapt.ignoring():  # Adapt to me is off: nothing is learned (the row is built, not kept)
        return _as_correction(row)
    session.add(row)
    session.flush()
    from tessellate.ai import adapt_feeds  # noqa: PLC0415  # it reaches config, which reaches this module

    if not adapt.quiet(sealed_entry_ids, session, _notes_named(kind, subject), otherwise=True):
        adapt_feeds.decision(kind, payload["subject"], row.id)
    return _as_correction(row)


def corrections(session: Session, kind: str | None = None, limit: int = 500, *, unfiltered: bool = False) -> list[Correction]:
    """Corrections, oldest first, optionally of one kind.

    With Adapt to me off this reads none (`unfiltered=True` is Settings, Learned from you listing what is kept).

    Oldest first because every reader of these is building a history ("you
    have moved three of these"), and a history reads forwards.

    **The kind narrows the query, not the page.** It used to filter in Python
    after taking the newest `limit` rows of *every* kind, which quietly broke
    the promise this whole module exists to keep: measured, one
    `dismiss_resurface` followed by 600 refiles, and asking for the
    dismissals returned none, so a card told "never again" came back the
    moment the notebook had been filed in enough times. This table only ever
    grows, so that was a matter of time rather than of scale.

    `detail` carries the kind as its own prefix (`record` writes
    `f"{kind}: ..."`), which is what makes the narrowing possible without a
    column: SQLite has no JSON operator here. The payload stays the
    authority, so the Python check below still runs; SQL only decides which
    rows are worth reading.
    """
    if adapt.ignoring() and not unfiltered:
        return []
    query = select(AuditLog).where(AuditLog.action == "correction")
    if kind is not None:
        narrowed = AuditLog.detail.like(f"{like_escape(kind)}:%", escape=LIKE_ESCAPE)
        if kind == "refile":
            # **The re-files the app actually records.** A move out of an
            # auto-filed category is written by `manager.update_entry` with
            # the detail "moved from A to B", not "refile: ...", so this
            # narrowing used to drop every real one: `boosts` and
            # `centroid_excluded` only ever saw the rows a test wrote through
            # `record` (found wiring I7's consumer, audit 2026-10-05, ARCH-08).
            narrowed = or_(narrowed, AuditLog.detail.like("moved from %"))
        query = query.where(narrowed)
    rows = session.scalars(query.order_by(AuditLog.id.desc()).limit(limit)).all()
    #: A dismissal the person cleared (`revive_dismissals`) is kept as a row and
    #: no longer read: "forget what I dismissed" must also stop it counting as
    #: a verdict, or the suggestion would come back and be refused again.
    sealed = sealed_entry_ids(session, [row.entity_id for row in rows])
    found = [_as_correction(row, sealed) for row in rows if not _payload(row).get("revived")]
    if kind is not None:
        found = [item for item in found if item.kind == kind]
    return list(reversed(found))


#: The corrections that are a "no" to something the app suggested: what
#: Settings, Data calls dismissed suggestions (Brief 86, decision b).
DISMISSAL_KINDS = (
    "dismiss_link",
    "dismiss_merge",
    "dismiss_link_type",
    "dismiss_tension",
    "dismiss_resurface",
    "dismiss_insight",
)


def _live_dismissal_rows(session: Session, unfiltered: bool = False) -> list[AuditLog]:
    """Every dismissal still in force, as rows (not `Correction`s: clearing
    edits the row)."""
    if adapt.ignoring() and not unfiltered:
        return []
    query = select(AuditLog).where(
        AuditLog.action == "correction",
        or_(*[AuditLog.detail.like(f"{like_escape(kind)}:%", escape=LIKE_ESCAPE) for kind in DISMISSAL_KINDS]),
    )
    return [row for row in session.scalars(query).all() if not _payload(row).get("revived")]


def dismissal_counts(session: Session) -> dict[str, int]:
    """How many of each kind of dismissal is in force, kinds with none left out."""
    counts: dict[str, int] = {}
    for row in _live_dismissal_rows(session):
        kind = str(_payload(row).get("kind") or "")
        if kind in DISMISSAL_KINDS:
            counts[kind] = counts.get(kind, 0) + 1
    return counts


def live_dismissals(session: Session, unfiltered: bool = False) -> list[tuple[int, str, dict]]:
    """Every dismissal in force as `(row id, kind, payload)`, oldest first
    (Settings, Data lists them one by one)."""
    return [
        (row.id, str(_payload(row).get("kind") or ""), _payload(row))
        for row in _live_dismissal_rows(session, unfiltered)
        if str(_payload(row).get("kind") or "") in DISMISSAL_KINDS
    ]


def revive_dismissals(session: Session, only: set[int] | None = None) -> list[int]:
    """Forget every dismissal (or just the rows in `only`): the suggestions
    they hid may be offered again.

    The rows stay, marked `revived`, so the same call can put them back
    (`restore_dismissals`) and nothing is lost to a mis-click. Returns the ids
    marked."""
    marked: list[int] = []
    for row in _live_dismissal_rows(session, True):
        payload = dict(_payload(row))
        if str(payload.get("kind") or "") not in DISMISSAL_KINDS or (only is not None and row.id not in only):
            continue
        payload["revived"] = True
        row.payload = payload  # a new dict: SQLAlchemy sees a JSON column change by assignment
        marked.append(row.id)
    session.flush()
    return marked


def restore_dismissals(session: Session, ids: list[int]) -> int:
    """Put back dismissals `revive_dismissals` marked (only those: an id that
    is not a revived dismissal is left alone)."""
    restored = 0
    if not ids:
        return restored
    for row in session.scalars(select(AuditLog).where(AuditLog.id.in_(ids), AuditLog.action == "correction")).all():
        payload = dict(_payload(row))
        if payload.get("revived") and str(payload.get("kind") or "") in DISMISSAL_KINDS:
            payload.pop("revived")
            row.payload = payload
            restored += 1
    session.flush()
    return restored


#: How many of the notes the AI filed most recently the accuracy line reads
#: (I7: "Filing accuracy 71% to 89% over the last 200 notes").
ACCURACY_WINDOW = 200
#: The fewest notes in each half before the line compares them. Under it, one
#: refile moves a half by ten points or more, which is noise said as a trend.
ACCURACY_MIN_HALF = 10


def filing_accuracy(session: Session, window: int = ACCURACY_WINDOW) -> dict:
    """The "Learned from you" line's numbers (WORLD_CLASS_PLAN row 20, I7).

    A note the AI filed is one whose `filing_state` says so (auto, stand-in,
    words) or one the person has refiled (the move sets it to `done`); it was
    filed right if the person never moved it. Over the last `window` of them,
    by id: `accuracy` for all of them, and `earlier`/`later` for the older and
    newer halves, so the line can say whether learning from the moves helped.
    Percentages are whole numbers; None where there is nothing to divide.
    """
    from tessellate.core.database import Entry
    from tessellate.entry import manager

    # The id column alone: loading whole rows built 3,000 ORM objects and
    # decoded each one's JSON to read one integer, and that allocation burst
    # is what let a full garbage collection land inside this read on CI
    # (2.7 s of thread CPU against a 36 ms read; L133).
    refiled = set(
        session.scalars(
            select(AuditLog.entity_id).where(
                AuditLog.action == "correction",
                AuditLog.entity_type == "entry",
                AuditLog.entity_id.is_not(None),
                or_(AuditLog.detail.like("moved from %"), AuditLog.detail.like("refile:%")),
            )
        )
    )
    auto_states = (manager.AUTO_FILED, manager.STAND_IN, manager.WORDS_FILED)
    filters = [Entry.filing_state.in_(auto_states)]
    if refiled:
        filters.append(Entry.id.in_(refiled))
    ids = list(
        reversed(
            session.scalars(
                select(Entry.id)
                .where(Entry.is_deleted.is_(False), or_(*filters))
                .order_by(Entry.id.desc())
                .limit(max(1, window))
            ).all()
        )
    )

    def share(part: list[int]) -> int | None:
        if not part:
            return None
        return round(100 * sum(1 for i in part if i not in refiled) / len(part))

    half = len(ids) // 2
    split = half >= ACCURACY_MIN_HALF
    total = session.scalar(
        select(func.count(AuditLog.id)).where(AuditLog.action == "correction")
    ) or 0
    return {
        "corrections": int(total),
        "refiles": sum(1 for i in ids if i in refiled),
        "notes": len(ids),
        "window": window,
        "accuracy": share(ids),
        "earlier": share(ids[: len(ids) - half]) if split else None,
        "later": share(ids[len(ids) - half :]) if split else None,
    }


def decayed(weight: float, days: float) -> float:
    """What a weight is worth `days` later. Halves every `HALF_LIFE_DAYS`."""
    return weight * math.pow(0.5, days / HALF_LIFE_DAYS)


def _boost_key(item) -> tuple | None:  # noqa: ANN001
    """What a correction teaches about, in its family's key shape; None when it names nothing usable."""
    if item.kind == "refile":
        return (item.from_value or "", item.to_value or "")
    if item.kind in ("open_after_ask", "wrong_answer"):
        question = str(item.subject.get("question") or "")
        entry_id = item.subject.get("entry_id")
        return (question, entry_id) if question and entry_id is not None else None
    if item.kind == "dismiss_link":
        a, b = item.subject.get("a"), item.subject.get("b")
        return (min(a, b), max(a, b)) if a is not None and b is not None else None
    if item.kind == "dismiss_resurface":
        entry_id = item.subject.get("entry_id")
        return (entry_id,) if entry_id is not None else None
    return None


def boosts(session: Session, kind: str) -> dict[tuple, float]:
    """The weight each subject has earned, keyed by what the reader looks up.

    `kind` here names a *family* (`filing`, `search`, `links`, `resurface`),
    because that is how a reader asks: the ranking wants "what has search
    learned", not "how many open_after_ask rows are there".

    The key shape is the family's own: filing is keyed `(from, to)` because
    the lesson is a move between two categories; search is keyed
    `(question, entry_id)` because the lesson is that one note answered one
    question; links and resurfacing are keyed by the pair or the note.
    """
    kinds = FAMILIES.get(kind)
    if not kinds:
        raise ValueError(f"unknown boost family {kind!r}; known: {sorted(FAMILIES)}")
    from tessellate.ai.facts import runner_enabled

    if adapt.ignoring() or not runner_enabled("corrections"):
        # Switched off means the corrections are kept and inert (I9). The rows
        # stay, `corrections()` still reads them, and only the thing that
        # *changes behaviour* stops, which is the difference between pausing a
        # feature and deleting somebody's history.
        return {}
    out: dict[tuple, float] = {}
    # **Read per kind, not once over everything.** `corrections()` takes the
    # newest 500 rows, and this used to ask for all kinds at once and then
    # keep the family's: with one dismissal followed by six hundred re-files,
    # the dismissal was outside the window and "never again" quietly expired.
    # This table only ever grows, so that was a matter of time rather than of
    # scale. Asking per kind gives each its own window, and the SQL narrows
    # before the limit rather than after it.
    items = [item for correction_kind in kinds for item in corrections(session, kind=correction_kind)]
    for item in sorted(items, key=lambda row: row.id):
        key = _boost_key(item)
        if key is None:
            continue
        out[key] = min(MAX_BOOST, out.get(key, 0.0) + PER_CORRECTION)
    return out


#: How far one signal's weight may move from 1.0 either way (GRAPH_PLAN KG9).
SIGNAL_WEIGHT_RANGE = (0.5, 1.5)


def signal_weights(
    session: Session, accept: str = "accept_link", dismiss: str = "dismiss_link", prior: float = 1.0
) -> dict[str, float]:
    """What each kind of suggestion evidence is worth in this notebook.

    `accept` and `dismiss` name the pair of kinds read: a link suggestion's
    by default, an entity merge's or a link type's for the inbox (KG9).
    `prior` is the smoothing's pseudo-count per side. The inbox passes 3: its
    rows rest on one signal each, so at 1 a single "no" to one "Background"
    would silence every cue of that type, where once is a mistake and twice
    is a rule (`EXCLUDE_AFTER`).

    Every accepted or dismissed suggestion carries the signals it was offered
    for (`subject["signals"]`, from `ai/relations`). A signal's weight is
    twice its acceptance rate, Laplace smoothed so one decision moves it a
    little and none leaves it at 1.0, bounded to `SIGNAL_WEIGHT_RANGE`, with
    each decision decayed over `HALF_LIFE_DAYS` like every other boost here.
    Only signals somebody decided about are in the answer.
    """
    from tessellate.ai.facts import runner_enabled

    if not runner_enabled("corrections"):
        return {}
    now = None
    tally: dict[str, list[float]] = {}
    for kind, slot in ((accept, 0), (dismiss, 1)):
        for item in corrections(session, kind=kind):
            signals = item.subject.get("signals")
            if not isinstance(signals, list):
                continue
            weight = 1.0
            if item.at is not None:
                if now is None:
                    from tessellate.core.database import utcnow

                    now = utcnow()
                try:
                    weight = decayed(1.0, max(0.0, (now - item.at).total_seconds() / 86400))
                except TypeError:
                    weight = 1.0
            for signal in {str(name) for name in signals}:
                tally.setdefault(signal, [0.0, 0.0])[slot] += weight
    low, high = SIGNAL_WEIGHT_RANGE
    return {
        signal: min(high, max(low, 2.0 * (accepted + prior) / (accepted + dismissed + 2.0 * prior)))
        for signal, (accepted, dismissed) in tally.items()
    }


def centroid_excluded(session: Session, category: str, text: str) -> bool:
    """Has this category been corrected away from, for notes like this one?

    The filing centroid is a similarity score and has no memory; this is the
    memory. Two moves out of a category (`EXCLUDE_AFTER`) mean the centroid
    may not choose it again for a note that reads like the ones that were
    moved, which is the specific failure the owner reported: "the model files
    work notes about a side project under Work, the user moves them to Side
    project every single time, and the next note goes back under Work".

    "Reads like" is word overlap against the corrected notes' own excerpts,
    not an embedding: the excerpts are short, the comparison has to be exact
    and explainable, and a cosine here would make a rule the person can see
    into a rule they cannot.
    """
    wanted = _words(text)
    if not wanted:
        return False
    moved_away = 0
    for item in corrections(session, kind="refile"):
        if (item.from_value or "").strip().lower() != category.strip().lower():
            continue
        excerpt = _words(item.excerpt)
        # An excerpt-less correction still counts: the older rows carry one,
        # and a correction with no words to compare is still a move out of
        # this category.
        if not excerpt or excerpt & wanted:
            moved_away += 1
    return moved_away >= EXCLUDE_AFTER


def refused_also(session: Session, entry_id: int | None) -> set[str]:
    """The further categories taken off this note by hand: the filer's second category skips them."""
    if not entry_id:
        return set()
    rows = session.scalars(select(AuditLog).where(
        AuditLog.action == "correction", AuditLog.entity_id == entry_id, AuditLog.detail.like(f"{like_escape('also_refused')}:%", escape=LIKE_ESCAPE),
    ))
    return {str(p["from"]) for p in map(_payload, rows) if p.get("kind") == "also_refused" and p.get("from")}


def excluded_categories(session: Session, text: str) -> set[str]:
    """Every category `centroid_excluded` would refuse for `text`, from one
    read of the corrections rather than one per category.

    What filing by meaning asks before it chooses (`janitor._semantic_category`):
    the categories the person has moved notes like this one out of at least
    `EXCLUDE_AFTER` times. Empty when the corrections runner is switched off,
    which keeps the corrections and makes them inert, as `boosts` does.
    """
    from tessellate.ai.facts import runner_enabled

    if not runner_enabled("corrections"):
        return set()
    wanted = _words(text)
    if not wanted:
        return set()
    moved_away: dict[str, int] = {}
    spelled: dict[str, str] = {}
    for item in corrections(session, kind="refile"):
        source = (item.from_value or "").strip()
        if not source:
            continue
        excerpt = _words(item.excerpt)
        if not excerpt or excerpt & wanted:
            key = source.lower()
            spelled.setdefault(key, source)
            moved_away[key] = moved_away.get(key, 0) + 1
    out: set[str] = set()
    for key, count in moved_away.items():
        if count >= EXCLUDE_AFTER:
            out.add(spelled[key])
    return out


def closest(texts: list[str], text: str) -> list[int]:
    """The places in `texts` (newest first) of those that read like `text`, closest first; one with no telling word of
    it is left out. A word many of them say counts for less: "exam" in one says more than "today" in twelve."""
    from tessellate.ai.lexical_filing import tokens, without_pictures

    wanted = set(tokens(without_pictures(text)))
    if not wanted:
        return []
    shared = [wanted.intersection(tokens(without_pictures(each))) for each in texts]
    said = Counter(word for words in shared for word in words)
    scores = [sum(1.0 / said[word] for word in words) for words in shared]
    return sorted((i for i, score in enumerate(scores) if score), key=lambda i: (-scores[i], i))


def related_moves(session: Session, text: str, limit: int) -> list[Correction]:
    """The refile corrections of notes that read like `text`, closest first."""
    moves = corrections(session, kind="refile")[::-1]
    return [moves[i] for i in closest([move.excerpt or "" for move in moves], text)[:limit]]


#: How many of the newest notes are read whole as possible neighbours of a note being filed.
NEWEST_READ = 200


def filing_evidence(
    session: Session, text: str, limit: int = 5, exclude_entry_id: int | None = None
) -> list[dict]:
    """What the next filing decision about `text` should see.

    Two kinds of row, deliberately in one list: the corrections that moved
    notes like this one, and the notes already filed that read like it. A
    prompt built from only the first has rules with no examples; from only the
    second, examples with no rules.

    Read by `librarian.filing_prompt` (WORLD_CLASS_PLAN I7's evidence half).
    A private note is never an example, since the rows end up in a prompt,
    and `exclude_entry_id` keeps a note being re-filed from being its own
    nearest neighbour.
    """
    from tessellate.entry import manager
    from tessellate.entry import manager_text

    out: list[dict] = [
        {"kind": "correction", "from": move.from_value or "", "to": move.to_value or "", "excerpt": move.excerpt}
        for move in related_moves(session, text, limit)
    ]
    from tessellate.core.database import Entry

    from tessellate.ai.lexical_filing import nearest_filed, without_pictures

    quotable = select(Entry).where(
        Entry.is_deleted.is_(False),
        Entry.is_board.is_(False),
        Entry.is_private.is_(False),
        Entry.id != (exclude_entry_id or 0),
    )
    rows = session.scalars(quotable.order_by(Entry.id.desc()).limit(NEWEST_READ)).all()
    #: Past those, the ones that read most like it: the note that says where this goes may be years old.
    older = set(nearest_filed(session, text, exclude_entry_id)) - {entry.id for entry in rows}
    rows += session.scalars(quotable.where(Entry.id.in_(older)).order_by(Entry.id.desc())).all()

    texts = [" ".join(without_pictures(manager_text.readable_content(entry)).split()) for entry in rows]
    for i in closest(texts, text)[:limit]:
        entry = rows[i]
        out.append(
            {
                "kind": "neighbour",
                "entry_id": entry.id,
                "category": manager.category_name_for(session, entry),
                "excerpt": texts[i],
            }
        )
    return out


#: Words too common to say two notes are about the same thing. Deliberately
#: tiny: a stop list that grows becomes a second, invisible ranking.
_STOP = frozenset(
    "the a an and or but of in on at to for with from is are was were be been "
    "it its this that these those my your our their about into over under".split()
)


def _words(text: str) -> set[str]:
    return {
        word
        for word in "".join(c.lower() if c.isalnum() else " " for c in (text or "")).split()
        if len(word) > 2 and word not in _STOP
    }
