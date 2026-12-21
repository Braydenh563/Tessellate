"""What filing offers beside the category (L-general-604): one record, read with no model.

A title for a note with no heading whose first line runs long, the note's gist when it is
long, and up to two related notes with a link type and why. The tags are the kept
suggestions (`tag_suggestions`). Offered with the "Filed under" line; nothing is written
until the person takes it: a guess shown costs a glance, a guess written is noise.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import composer_gist, inbox, learning, lexical_filing
from tessellate.core.database import LINK_TYPES, Entry
from tessellate.entry import duplicates, link_facts, manager_text
from tessellate.entry.properties import strip as strip_properties
from tessellate.repo import relations as relations_repo

#: A first line this short already reads as a title, so none is offered.
TITLE_WORDS = 8
#: A note shorter than this is its own title.
TITLE_MIN_WORDS = 6
#: A gist is offered for a note at least this long: shorter, the card shows it whole.
GIST_WORDS = 150
RELATED = 2
#: The least TF-IDF cosine (the filer's text-and-tags bag) that offers a note as related:
#: two golf notes sharing four rare words score 0.55 (tests/test_filing_offer_604.py).
RELATED_MIN = 0.18
#: At most this many shared words name why two notes are related.
SHARED_WORDS = 3

_CLAUSE = re.compile(r"[,:;(]|\s[-–]\s|\.\s")
_TRAILING = frozenset("a an and the of to for in on at with or but so by from about as is are was were".split())


def _first_line(content: str) -> str:
    for line in strip_properties(content or "").splitlines():
        words = manager_text.plain_label(line, 10_000)
        if words:
            return words
    return ""


def suggested_title(content: str) -> str:
    """A heading for a note that has none, from its own first clause; "" when it needs none."""
    if manager_text.extract_title(content or "") or len((content or "").split()) < TITLE_MIN_WORDS:
        return ""
    first = _first_line(content)
    if len(first.split()) <= TITLE_WORDS and len(first) <= 60:
        return ""
    words = _CLAUSE.split(first, maxsplit=1)[0].split()[:TITLE_WORDS]
    while words and words[-1].lower().strip(".,!?") in _TRAILING:
        words.pop()
    if len(words) < 2:
        return ""
    title = " ".join(words).rstrip(".,!?")
    return title[0].upper() + title[1:]


def link_type(content: str) -> str:
    """The one kind of link the note's own words name ("for example" is Example of), else Related."""
    kinds = [kind for kind, pattern in inbox.TYPE_CUES.items() if pattern.search(content or "")]
    return kinds[0] if len(kinds) == 1 else "related"


def _taken(session: Session, entry: Entry) -> set[int]:
    """Notes not to offer: itself, the ones it links to, its near duplicate and pairs turned down."""
    taken = {entry.id}
    if entry.filing_similar_id is not None:
        taken.add(entry.filing_similar_id)
    for link in relations_repo.touching(session, entry.id):
        taken.update((link.source_entry_id, link.target_entry_id))
    for pair in learning.boosts(session, kind="links"):
        if entry.id in pair:
            taken.update(pair)
    return taken


def _as_written(text: str) -> dict[str, str]:
    """Each token as the note wrote it: a token is a stem ("practis"), and the reason quotes words."""
    said: dict[str, str] = {}
    for raw in re.findall(r"[^\W\d_][\w'-]*", text):
        for token in lexical_filing.tokens(raw):
            said.setdefault(token, raw.lower())
    return said


def _nearest(session: Session, entry: Entry) -> list[tuple[float, int, list[str]]]:
    text = lexical_filing.clean(entry.content or "")
    bag: dict[str, float] = {}
    for word in lexical_filing.tokens(text):
        bag[word] = bag.get(word, 0.0) + 1.0
    said = _as_written(text)
    if not bag:
        return []
    with lexical_filing._corpus_lock:
        corpus = lexical_filing._corpus_for(session)
        scope = lexical_filing._scope(session)
        docs = [(i, doc) for i, doc in corpus.docs.items() if i != entry.id and not doc.board and scope(doc)]
        ids = {id(doc): i for i, doc in docs}
        found = []
        for score, doc in corpus.nearest(bag, "tagged", docs):
            if score < RELATED_MIN:
                break
            #: The reason is the rarest words the two share, the ones that made the match.
            shared = sorted((w for w in bag if w in doc.words), key=lambda w: -corpus._idf("tagged", w))
            found.append((score, ids[id(doc)], [said.get(w, w) for w in shared[:SHARED_WORDS]]))
        return found


def _because(shared: list[str]) -> str:
    if not shared:
        return ""
    quoted = [f"“{word}”" for word in shared]
    return "Both mention " + (quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " and " + quoted[-1])


def related(session: Session, entry: Entry) -> list[dict]:
    """Up to `RELATED` notes sharing the note's rare words, each with a link type and why."""
    taken = _taken(session, entry)
    kind = link_type(entry.content or "")
    found: list[dict] = []
    for score, other_id, shared in _nearest(session, entry):
        other = session.get(Entry, other_id)
        if other_id in taken or other is None or other.is_private or other.deleted_at or other.is_draft:
            continue
        #: A near copy is a duplicate, not a connection (the link suggestions' rule).
        if duplicates.similarity(entry.content or "", other.content or "") >= duplicates.DEFAULT_THRESHOLD:
            continue
        found.append({
            "id": other.id,
            "preview": manager_text.display_title(other.content or "", 60),
            "link_type": kind,
            "type_label": LINK_TYPES[kind].split(":", 1)[0],
            "reason": _because(shared) or link_facts.reason_for(session, entry.id, other.id) or "Close in wording",
            "score": round(score, 2),
        })
        if len(found) == RELATED:
            break
    return found


def offer(session: Session, entry: Entry) -> dict:
    """The record: `{title, gist, related}`; empty for a private note (the index never reads one)."""
    if entry.is_private or entry.is_draft:
        return {"title": "", "gist": "", "related": []}
    content = entry.content or ""
    long_note = len(content.split()) >= GIST_WORDS
    return {
        "title": suggested_title(content),
        "gist": composer_gist.gist(content) if long_note else "",
        "related": related(session, entry),
    }


def take_title(session: Session, entry: Entry) -> bool:
    """Write the offered title as the note's heading, through the undoable edit; False when none is offered."""
    from tessellate.ai import act_steps
    from tessellate.entry import manager

    title = suggested_title(entry.content or "")
    if not title:
        return False
    manager.update_entry(session, entry, content=act_steps.retitled(entry.content or "", title))
    return True
