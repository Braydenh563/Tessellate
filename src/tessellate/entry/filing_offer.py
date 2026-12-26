"""What filing offers beside the category and the tags (L-general-604).

The audit measured filing as category only: a title-less note kept no title
and a near-duplicate got no link. Filing now keeps one record on the note
(`Entry.filing_offer`, JSON): a title for a title-less note, and up to
`LINK_MAX` notes it reads most like, each with a link type and the words they
share. The card offers them with the tag suggestions, each taken or dismissed
in one press (`answer`).

**No model needed.** The title is the note's own first sentence; the model's
title is asked only when the model filed the note (it is up and answering).
The related notes come from the filing corpus the category was read from
(`lexical_filing`), so this costs no second pass over the notebook. The type
is a word the note itself says ("follow-up", "for example": `inbox.TYPE_CUES`),
else Related: a cue is a reason a person can check.

**A private note gets none made**, as its tag suggestions
(`tag_suggestions.keep_suggestions`): an offer is derived from its text.
"""

from __future__ import annotations

import json
import logging
import re
from collections import Counter

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from tessellate.core import first_line
from tessellate.core.database import LINK_TYPES, Entry
from tessellate.core.listing import listed
from tessellate.core.sentence_end import SENTENCE_END

logger = logging.getLogger("tessellate.entry.filing_offer")

#: Related notes offered at filing; more is a survey, which is the inbox's.
LINK_MAX = 3
#: The TF-IDF cosine a note must reach to be offered. Measured on the
#: audit's golf pair (tests/test_filing_offer_604.py): the near-duplicate
#: 0.83, a note that only says "golf" once among other words 0.12.
LINK_MIN = 0.3
#: A title-less note shorter than this many words is its own title.
TITLE_MIN_WORDS = 9
#: A first sentence up to this many words is the title; a longer one gives the first clause it can stop
#: at within `TITLE_CLAUSE` words, or none: cut mid-phrase it names nothing ("Ask mum whether her old yen").
TITLE_WORDS = 8
TITLE_CLAUSE = 10
#: A note that is one sentence of up to this many words is offered no title.
TITLE_ONE_SENTENCE = 12
#: A title longer than this is cut at a word.
TITLE_MAX = 60


def _empty() -> dict:
    return {"title": "", "links": [], "dropped": [], "title_dropped": False}


def read(entry) -> dict:  # noqa: ANN001
    """The kept record, whatever the column holds."""
    try:
        value = json.loads(getattr(entry, "filing_offer", "") or "{}")
    except (TypeError, ValueError):
        value = {}
    out = _empty()
    if isinstance(value, dict):
        out["title"] = str(value.get("title") or "")[:TITLE_MAX]
        out["links"] = [link for link in value.get("links") or [] if isinstance(link, dict) and isinstance(link.get("id"), int)]
        out["dropped"] = [i for i in value.get("dropped") or [] if isinstance(i, int)]
        out["title_dropped"] = bool(value.get("title_dropped"))
    return out


#: Words a title does not end on ("Bought new golf balls at the").
_TRAILING = frozenset("a an and at by for from in into of on or the to with my our your his her their".split())
_SENTENCE = re.compile(SENTENCE_END + r"\s+")
#: Where a clause stops: a mark that is not inside a figure or a time ("80,000", "19:30"), or a joining word.
_CLAUSE = re.compile(r"\s*(?:[;(]|[,:](?!\d)|\s[-\u2013]\s|\s(?=(?:and|but|because|so|while|which|unless|until)\s))")
#: A label that says what kind of note it is, not what it is about, and any one-word label: the words after it are kept.
_KIND_LABEL = re.compile(r"(?:\S+|(?:\S+ ){1,2}(?:idea|note|todo|do|reminder|quote|decision|thought|question|tip|recipe|fact))", re.I)


def _opening_sentence(text: str) -> str:
    """The first line's first sentence, its list mark and markup off."""
    first = first_line.of(text)
    first = re.sub(r"^\s*(?:[-*+>]|\d+[.)])\s+", "", first)
    first = re.sub(r"[*_`~\[\]]", "", first).strip()
    return _SENTENCE.split(first, maxsplit=1)[0].strip().rstrip(".!?")


def _to_a_stop(sentence: str) -> list[str]:
    """The words up to the first clause a long sentence can stop at, or none."""
    sentence = re.sub(r"\s{3,}", "  ", sentence)  # `_CLAUSE` walks a run of blanks from each of them
    stops = [sentence[: stop.start()] for stop in _CLAUSE.finditer(sentence)]
    return next((c.split() for c in stops if len(c.split()) <= TITLE_CLAUSE and not _KIND_LABEL.fullmatch(c)), [])


def own_title(content: str) -> str:
    """The note's own first sentence as a title, or its first clause when
    the sentence is long, never ending on "the" or "at"; "" for a note short
    enough to be its own title."""
    from tessellate.entry import manager_text

    text = (content or "").strip()
    if not text or manager_text.extract_title(text) or len(text.split()) < TITLE_MIN_WORDS:
        return ""
    sentence = _opening_sentence(text)
    #: A note of one short sentence is its own title: cut, it names less than it says.
    if len(words := sentence.split()) <= TITLE_ONE_SENTENCE and " ".join(text.split()).rstrip(".!?") == " ".join(words):
        return ""
    if len(words) > TITLE_WORDS:
        words = _to_a_stop(sentence)
    while words and words[-1].casefold().strip(",;:") in _TRAILING:
        words.pop()
    name = " ".join(words).strip(" ,;:")
    if len(name) > TITLE_MAX:
        name = name[:TITLE_MAX].rsplit(" ", 1)[0].rstrip(",;:")
    if len(name.split()) < 2:
        return ""
    return name[:1].upper() + name[1:]


def _model_title(content: str) -> str:
    from tessellate.ai import drafter
    from tessellate.core import deps

    try:
        title = drafter.suggest_title(content, deps.get_model_manager(), deps.get_ollama())
    except Exception:
        logger.info("the model's title failed; using the note's own words", exc_info=True)
        return ""
    title = " ".join((title or "").split()).strip("\"'# .")
    return title[:TITLE_MAX]


def link_type(content: str) -> str:
    """The one link type the note's own words name, else "related"; two cues
    of different types say nothing (`inbox.type_candidates`' rule)."""
    from tessellate.ai import inbox

    said = {kind for kind, pattern in inbox.TYPE_CUES.items() if pattern.search(content or "")}
    return said.pop() if len(said) == 1 else "related"


def _shared_words(query: dict[str, float], bag: dict[str, float], idf) -> list[str]:  # noqa: ANN001
    from tessellate.ai import filing_noise

    return sorted(filing_noise.telling_shared(query, bag), key=lambda word: -idf(word))


def related(session: Session, entry, content: str) -> list[dict]:  # noqa: ANN001
    """Up to `LINK_MAX` notes `content` reads most like, not linked yet,
    each `{id, name, type, why}`."""
    from tessellate.ai import filing_noise
    from tessellate.entry import manager_links

    linked = {other.id for _link, other in manager_links.links_for_entry(session, entry)} if entry.id else set()
    kind = link_type(content)
    out: list[dict] = []
    for score, other_id, shared in _nearest(session, entry, content, linked):
        other = session.get(Entry, other_id)
        if other is None or other.is_deleted or getattr(other, "is_private", False) or getattr(other, "is_draft", False):
            continue
        if not re.search(r"\w", name := _name(other)):
            continue  # a note of no words ("# ") names nothing to link to
        why = f"Both mention {listed([filing_noise.said_as(word, content) for word in shared[:3]])}"
        out.append({"id": other_id, "name": name, "type": kind, "why": why, "score": round(score, 2)})
        if len(out) >= LINK_MAX:
            break
    said = Counter(link["name"] for link in out)
    for link in out:
        if said[link["name"]] > 1:
            link["name"] = _preview(session.get(Entry, link["id"]))
    return out


def _nearest(session: Session, entry, content: str, linked: set[int]) -> list[tuple[float, int, list[str]]]:  # noqa: ANN001
    """The notes in scope `content` reads most like, at `LINK_MIN` or more: (score, id, the words they share)."""
    from tessellate.ai import filing_noise, lexical_filing

    words = lexical_filing.note_words(content)
    if not words:
        return []
    query = {word: float(n) for word, n in Counter(words).items()}
    with lexical_filing._corpus_lock:
        corpus = lexical_filing._corpus_for(session)
        scope = lexical_filing._scope(session)
        docs = [(i, doc) for i, doc in corpus.docs.items() if i != entry.id and i not in linked and not doc.board and scope(doc)]
        ids = {id(doc): i for i, doc in docs}
        near = [
            (score, ids[id(doc)], _shared_words(query, doc.tagged, lambda w: corpus._idf("tagged", w)))
            for score, doc in (corpus.nearest(query, "tagged", docs)[: LINK_MAX * 2] if docs else [])
            if score >= LINK_MIN
        ]
    return [row for row in near if len(row[2]) >= filing_noise.PAIR_WORDS]


def _preview(entry) -> str:  # noqa: ANN001
    from tessellate.entry import manager_text

    return manager_text.preview(entry.content or "")[:TITLE_MAX]


def _name(entry) -> str:  # noqa: ANN001
    from tessellate.entry import manager_text

    content = entry.content or ""
    return manager_text.extract_title(content) or own_title(content) or _preview(entry)


def derive(session: Session, entry, filed_by: str | None) -> dict | None:  # noqa: ANN001
    """The record to keep, or None when none is made (a private note, a
    board). What the person dismissed before stays dismissed."""
    if getattr(entry, "is_private", False) or getattr(entry, "is_board", False):
        return None
    from tessellate.entry import manager_text

    content = manager_text.readable_content(entry) or ""
    kept = read(entry)
    title = ""
    if kept["title_dropped"]:
        title = kept["title"]
    elif not manager_text.extract_title(content):
        title = (_model_title(content) if filed_by == "llm" else "") or own_title(content)
    #: A dismissed title or link stays in the record, hidden (`shown`), so its Undo can bring it back.
    return {"title": title, "links": related(session, entry, content), "dropped": kept["dropped"], "title_dropped": kept["title_dropped"]}


def keep(session: Session, entry, filed_by: str | None) -> None:  # noqa: ANN001
    value = derive(session, entry, filed_by)
    if value is not None:
        entry.filing_offer = json.dumps(value)


def scrub(session: Session, entry_id: int) -> None:
    """A note turned private: its own offer goes (a title drawn from its text), and no other note's offer keeps
    a link to it, whose `name` is its first line (audit 2026-12-21, B1)."""
    from tessellate.core.database import Entry

    session.execute(update(Entry).where(Entry.id == entry_id).values(filing_offer=""))
    needle = f'"id": {entry_id}'
    for row in session.scalars(select(Entry).where(Entry.id != entry_id, Entry.filing_offer.contains(needle))):
        kept = read(row)
        value = json.loads(row.filing_offer)
        value["links"] = [link for link in kept["links"] if link["id"] != entry_id]
        value["dropped"] = [i for i in kept["dropped"] if i != entry_id]
        row.filing_offer = json.dumps(value)


def waiting(entry) -> bool:  # noqa: ANN001
    """Whether the record may still offer something, told without a query (`shown` says what)."""
    if getattr(entry, "is_private", False) or not (getattr(entry, "filing_offer", "") or ""):
        return False
    kept = read(entry)
    return bool(kept["title"] and not kept["title_dropped"]) or any(link["id"] not in kept["dropped"] for link in kept["links"])


def live_ids(session: Session, entries: list) -> set[int]:
    """Of every note `entries` offer a link to, the ones still there and not private: one read for a whole page."""
    return _still_there(session, {link["id"] for entry in entries if waiting(entry) for link in read(entry)["links"]})


def shown(session: Session, entry, linked_ids: set[int], live: set[int] | None = None) -> dict:  # noqa: ANN001
    """The record as the card shows it: no title once the note has one, no
    link already made, none to a note gone since (binned, made private).
    `live` is `live_ids` of the page the note is on, so a page asks once."""
    from tessellate.entry import manager

    out = {"title": "", "links": []}
    if manager.note_is_sealed(getattr(entry, "is_private", False)) or getattr(entry, "is_private", False):
        return out
    kept = read(entry)
    from tessellate.entry import manager_text

    if kept["title"] and not kept["title_dropped"] and not manager_text.extract_title(entry.content or ""):
        out["title"] = kept["title"]
    wanted = [link for link in kept["links"] if link["id"] not in linked_ids and link["id"] not in kept["dropped"]]
    out["links"] = _live(wanted, _still_there(session, {link["id"] for link in wanted}) if live is None else live)
    return out


def _still_there(session: Session, ids: set[int]) -> set[int]:
    if not ids:
        return set()
    return {
        row.id for row in session.query(Entry.id).filter(
            Entry.id.in_(ids), Entry.is_deleted.is_(False), Entry.is_private.is_(False)
        )
    }


def _live(wanted: list[dict], live: set[int]) -> list[dict]:
    """The offered links whose notes are still there and not private, as the card shows them."""
    return [
        {**{k: link.get(k) for k in ("id", "name", "type", "why")}, "type_label": _label(link.get("type"))}
        for link in wanted if link["id"] in live
    ]


def _label(kind: str | None) -> str:
    return (LINK_TYPES.get(kind or "related") or LINK_TYPES["related"]).split(":", 1)[0]


def titled(entry) -> str | None:  # noqa: ANN001
    """The note's text with the offered title as its first line (a title is
    that line, `extract_title`), or None when no title is offered."""
    title = read(entry)["title"]
    if not title:
        return None
    return _heading(title) + (entry.content or "")


def untitled(entry) -> str | None:  # noqa: ANN001
    """`titled` undone: the text without the heading a take wrote, or None when the note no longer opens with it."""
    head = _heading(read(entry)["title"])
    content = entry.content or ""
    return content[len(head):] if read(entry)["title"] and content.startswith(head) else None


def _heading(title: str) -> str:
    return "# " + re.sub(r"[\r\n]+", " ", title) + "\n\n"


def answer(session: Session, entry, *, drop_title: bool = False, restore_title: bool = False,  # noqa: ANN001, PLR0913
           take_link: int | None = None, drop_link: int | None = None, restore_link: int | None = None,
           unlink: bool = False) -> None:
    """Settle one part of the offer: the title (taken by the caller's save,
    `titled`, or dismissed), or one link, made with its type and its why as
    the reason, or dismissed. Neither is offered again until restored (an
    Undo), and `unlink` removes the link a take made. Commits."""
    kept = read(entry)
    if drop_title or restore_title:
        kept["title_dropped"] = drop_title
    link = next((link for link in kept["links"] if link["id"] in (take_link, drop_link, restore_link)), None)
    if link is not None:
        _answer_link(session, entry, link, take=take_link is not None, unlink=restore_link is not None and unlink)
        dropped = {*kept["dropped"]} - {restore_link} | ({link["id"]} if restore_link is None else set())
        kept["dropped"] = sorted(dropped)
    entry.filing_offer = json.dumps(kept)
    session.commit()


def _answer_link(session: Session, entry, link: dict, *, take: bool, unlink: bool) -> None:  # noqa: ANN001
    """Make the offered link (never to a binned or private note), or remove the one a take made."""
    from tessellate.entry import manager_links

    target = session.get(Entry, link["id"])
    if target is None:
        return
    if take and not target.is_deleted and not getattr(target, "is_private", False):
        manager_links.create_link(session, entry, target, reason=link.get("why"), link_type=link.get("type") or "related")
    if unlink:
        manager_links.remove_link(session, entry, target)
