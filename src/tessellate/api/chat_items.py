"""Every stored item an answer reads or a question matches, as rows of Ask's
Matching records and Chat's sources, not only notes (the owner, 2026-12-13:
"documents and graphs and all items should appear in the matching records in
the ask tab and also as sources in the chat if they are relevant or are a
match, not just notes"; then "also diagrams and recordings and files and images
and more").

A row is an `EntryOut` with `kind` set and its own table's id, built from the
one search index's text for it (`search/index_read.py`), so a binned, private
or sealed item never shows. Boards and maps are rows of the notes table and
keep `chat_pool._source_boards`.

A matched item is also read by the answer, model and composer alike (the owner:
"make sure the ai and composer can properly reference and see the new matching
records ... and properly use them"): `notes_of` gives it the shape a document
row has in the pool (`chat_pool._document_row`), its kind and index source kept."""

from __future__ import annotations

import logging
import re
import zlib
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.api import document_sources
from tessellate.entry.schemas import EntryOut
from tessellate.core import calendar_words, clock, config, docmeta
from tessellate.core.database_base import utcnow
from tessellate.core.lazyre import lazy_compile
from tessellate.repo import contacts as contacts_repo
from tessellate.repo import documents as documents_repo
from tessellate.repo import goals as goals_repo
from tessellate.repo import reminders as reminders_repo
from tessellate.search import engine
from tessellate.search.index_read import indexed, newest

#: The kinds a Document row is indexed as (`search/index_kinds._document_kind`), and each one's index source.
DOCUMENT_SOURCES = {"document": "documents", "diagram": "diagrams", "code": "code_files"}
DOCUMENT_KINDS = tuple(DOCUMENT_SOURCES)
#: Kinds no answer path reads yet, listed when their words hold the question's.
LISTED_KINDS = ("file", "image", "recording", "bookmark", "reminder", "goal")
#: How many of them one question may list, as `chat_pool.MATCHED_SOURCES` caps the read ones.
LISTED_CAP = 3
#: A saved chat or Ask turn is listed, never read: its answer was made from the notes the answer reads
#: itself (L-chat-664). Its own cap, so a busy chat history never crowds a file out.
CHAT_CAP = 2
#: Spaces, saved searches and templates, read when asked (`search/extras.py`), listed on their own cap (L-chat-665).
EXTRA_KINDS = ("space", "view", "template")
EXTRA_CAP = 2
#: What a card says it is.
LABELS = {
    "document": "Document", "diagram": "Diagram", "code": "Code file", "file": "File", "image": "Image",
    "recording": "Recording", "bookmark": "Bookmark", "reminder": "Reminder", "goal": "Goal", "chat": "Chat", "board": "Board", "map": "Mind map", "contact": "Contact",
    "space": "Space", "view": "Saved search", "template": "Template",
}
#: The kinds listed because they matched the question themselves: an answer whose notes missed keeps them.
MATCHED_KINDS = frozenset((*LISTED_KINDS, "contact", "chat", *EXTRA_KINDS))
#: A card shows the start of the item's words; the item opens for the rest.
PREVIEW_CHARS = 400
#: How much of one item the answer reads: a long transcript is cut as a long note is.
READ_CHARS = 6000
#: Kinds whose words are someone else's (a page, a file, a call), fenced for the model as from outside.
OUTSIDE_KINDS = ("file", "image", "recording", "bookmark")


def holds_every(text: str, terms: list[str]) -> bool:
    """Every term is a word (or the start of one) in `text`'s prose: a word in a path or an identifier is not
    one the person wrote, so a document is not matched by it (L-chat-718)."""
    words = re.findall(r"[a-z0-9]+", docmeta.prose(text or "").lower())
    return all(any(w.startswith(t.lower()) for w in words) for t in terms)


def _row(key: tuple[str, str, int], found: dict) -> EntryOut:
    kind, source, ref_id = key
    title = (found.get("title") or "").strip() or LABELS.get(kind, kind.title())
    body = (found.get("body") or "").strip()
    written = found.get("written") or ""
    board = kind if kind in ("board", "map") else None
    return EntryOut(
        id=ref_id,
        is_board=bool(board),
        board_kind=board,
        content=body[:PREVIEW_CHARS],
        title=title,
        category=LABELS.get(kind, kind.title()),
        tags=[],
        ai_confidence=0,
        created_at=datetime.fromisoformat(written) if written else utcnow(),
        kind=kind,
        kind_source=source,
    )


def _rows(session: Session, keys: list[tuple[str, str, int]]) -> list[EntryOut]:
    """The rows for (kind, source, id) keys, in order, each once; one the index lacks is left out."""
    found = indexed(session, keys) if keys else {}
    found.update(_contacts_found(session, [ref_id for kind, _, ref_id in keys if kind == "contact"]))
    return timed(session, [_row(key, found[key]) for key in dict.fromkeys(keys) if key in found])


def _exact_writing(session: Session, rows: list[EntryOut]) -> None:
    """The index keeps a document's UTC day, a day early on a morning east of Greenwich: its card takes the
    moment itself, which the page says on the person's clock."""
    ids = [row.id for row in rows if row.kind in DOCUMENT_KINDS]
    own = {d.id: d for d in documents_repo.by_ids(session, ids)} if ids else {}
    for row in rows:
        if row.kind in DOCUMENT_KINDS and (doc := own.get(row.id)) is not None and doc.created_at:
            row.created_at = clock.aware_utc(doc.created_at)


def timed(session: Session, rows: list[EntryOut]) -> list[EntryOut]:
    """A reminder's one fact is when it is due, to the minute, and whether it is done:
    the index keeps its day only, so both are read from the reminder itself."""
    _exact_writing(session, rows)
    ids = [row.id for row in rows if row.kind == "reminder"]
    if not ids:
        return rows
    own = reminders_repo.by_ids(session, ids)
    for row in rows:
        if row.kind == "reminder" and (rem := own.get(row.id)) is not None:
            row.created_at = clock.aware_utc(rem.due_at)
            row.state = "done" if rem.done else "open"
    return rows


def document_rows(session: Session, notes: list[dict]) -> list[EntryOut]:
    """The documents, diagrams and code files the answer read (named, matched or
    made in the window asked about), never one the person attached: that keeps its chip."""
    ids = list(dict.fromkeys(n["id"] for n in notes if n.get("kind") == "document" and not n.get("attached")))
    return _rows(session, [(kind, source, i) for i in ids for kind, source in DOCUMENT_SOURCES.items()])


Matched = list[tuple[tuple[str, str, int], dict]]


def _flat(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _holding(session: Session, terms: list[str], kinds: list[str]) -> Matched:
    """The items of `kinds` whose own words hold every term, best first. Found by the one search
    index and then checked whole, as `chat_pool._matched_rows` checks a document, so a partial
    match does not list one."""
    hits = engine.search(session, " ".join(terms), kinds=kinds, limit=8, hybrid=False)
    keys = [(hit.kind, hit.source, hit.ref_id) for hit in hits]
    found = indexed(session, keys) if keys else {}
    return [(k, found[k]) for k in dict.fromkeys(keys) if k in found and holds_every(f"{found[k]['title']} {found[k]['body']}", terms)]


def _contacts_found(session: Session, ids: list[int] | None = None) -> dict:
    """Contacts as the index would give an item: they are read when asked (`search/extras.py`), not indexed."""
    from tessellate.search import extras

    if ids is not None and not ids:
        return {}
    return {
        ("contact", "contacts", c.id): {"title": c.name, "body": words, "written": config.loaded_users_clock(c.created_at).date().isoformat() if c.created_at else ""}
        for c, words in extras.contacts(session, ids)
    }


def _contacts_matched(session: Session, terms: list[str], question: str) -> Matched:
    """The contacts the question names ("Marek Nowak's phone number") or whose words hold all of its
    terms; asked for as a kind alone ("show my contacts"), the last changed, listed and not read."""
    rest = [t for t in terms if t not in ("contact", "contacts")]
    if not rest and len(rest) == len(terms):
        return []
    every = list(_contacts_found(session).items())
    if not rest:
        return [(key, {**found, "by_kind": True}) for key, found in every[:LISTED_CAP]]
    asked = f" {_flat(question)} "
    return [(key, found) for key, found in every if f" {_flat(found['title'])} " in asked or holds_every(f"{found['title']} {found['body']}", rest)][:LISTED_CAP]


def said_by(body) -> tuple[str, ...]:  # noqa: ANN001
    """This chat's earlier questions, so the saved chat they are in is not listed as its own match (L-chat-664)."""
    return tuple(turn.question for turn in body.history)


def _asked_here(found: dict, question: str, said: tuple[str, ...]) -> bool:
    """A chat or Ask turn this one repeats (one of its questions is this one, word for word) or
    continues (the chat whose first question is this chat's first, `said`): listing it would list
    the answer itself. A question is a line of its own in a chat's indexed words, an Ask turn's title."""
    lines = {_flat(line) for line in str(found.get("body") or "").splitlines()} | {_flat(found.get("title") or "")}
    first = _flat(said[0]) if said else ""
    return _flat(question) in lines or bool(first and _flat(found.get("body") or "").startswith(first))


#: A word that names a kind picks the kind, never a word to find in it (the owner, 2026-12-13: "notes with a
#: file" listed no file, since "cab432_lecture_agents.pdf" does not hold the word "file").
KIND_WORDS = {
    **dict.fromkeys(("file", "files", "attachment", "attachments"), "file"),
    **dict.fromkeys(("image", "images", "photo", "photos", "picture", "pictures", "screenshot", "screenshots"), "image"),
    **dict.fromkeys(("recording", "recordings"), "recording"), **dict.fromkeys(("bookmark", "bookmarks"), "bookmark"),
    **dict.fromkeys(("reminder", "reminders"), "reminder"), **dict.fromkeys(("goal", "goals"), "goal"),
}


def _of_named_kinds(session: Session, terms: list[str]) -> Matched:
    """The kinds the question names, holding its other words, or with none the newest of them,
    listed and not read (a kind alone says nothing for the answer to read); [] when no kind is named."""
    kinds = list(dict.fromkeys(KIND_WORDS[t] for t in terms if t in KIND_WORDS))
    rest = [t for t in terms if t not in KIND_WORDS and t not in ("note", "notes")]
    if not kinds:
        return []
    if rest:
        return _holding(session, rest, kinds)[:LISTED_CAP]
    return [(key, {**found, "by_kind": True}) for key, found in newest(session, kinds, LISTED_CAP).items()]


def matched(session: Session, terms: list[str], question: str, said: tuple[str, ...] = ()) -> Matched:
    """Files, images, recordings, bookmarks, reminders and goals whose own words
    (a name, a caption, read text, what was said) hold every term of the question,
    each with its indexed text; then the saved chats and Ask turns that do, never
    the one this question repeats or continues (`said`: this chat's earlier questions)."""
    if not terms or len(question or "") > 300:
        return []
    items = _of_named_kinds(session, terms)
    items = items or _holding(session, terms, list(LISTED_KINDS))[:LISTED_CAP]
    items += _by_meaning(session, question, {key for key, _ in items})[: LISTED_CAP - len(items)]
    items += _contacts_matched(session, terms, question)
    chats = [item for item in _holding(session, terms, ["chat"]) if not _asked_here(item[1], question, said)]
    return items + chats[:CHAT_CAP]


#: How many stored items one question compares by meaning, newest first; each is embedded once, then kept.
MEANING_POOL = 120


def _by_meaning(session: Session, question: str, have: set) -> Matched:
    """The listed kinds' items nearest the question in meaning that no word brought (L-chat-666), kept
    as the note search keeps a note only meaning found (`engine._nearest_by_meaning`): past the floor and
    well clear of this question's scores over the pool. None while the search model is off or loading."""
    import numpy as np

    from tessellate.core import deps
    from tessellate.search import search_manager

    try:
        embeddings = deps.get_embeddings()
        vector = search_manager.query_vector(embeddings, question)
        floor, _margin = search_manager.configured_thresholds()
    except Exception:  # noqa: BLE001  # a model failure leaves the words-only list
        logging.getLogger(__name__).debug("records by meaning: no embedding, words only", exc_info=True)
        return []
    if vector is None or not float(np.linalg.norm(vector)):
        return []
    pool = list(newest(session, list(LISTED_KINDS), MEANING_POOL).items())
    vectors = _item_vectors(embeddings, pool)
    scored = [(float(np.dot(v, vector) / (np.linalg.norm(v) * np.linalg.norm(vector))), item) for v, item in zip(vectors, pool, strict=True) if v is not None and np.linalg.norm(v)]
    if not scored:
        return []
    values = np.asarray([score for score, _ in scored])
    small = len(scored) < engine.MEANING_MIN_NOTES
    bar = max(floor, engine.MEANING_SMALL_NOTEBOOK if small else float(values.mean() + engine.MEANING_Z * values.std()))
    #: Listed, never read (`notes_of`): nearness alone is a weaker sign than every word, and a picture's reading
    #: must not take a note's place in the prompt (`test_chat_attachments`, a sidebar screenshot under a timeline question).
    return [(key, {**found, "by_meaning": True}) for score, (key, found) in sorted(scored, key=lambda pair: -pair[0]) if score >= bar and key not in have]


def _item_vectors(embeddings, pool: Matched) -> list:  # noqa: ANN001
    """Each item's vector (its title and the start of its words), from the cache while its text is unchanged."""
    cache = embeddings.__dict__.setdefault("_item_vectors", {})
    keys = [(embeddings.backend_id(), key, str(found.get("written") or "")) for key, found in pool]
    missing = [n for n, key in enumerate(keys) if key not in cache]
    if missing:
        made = embeddings.embed_many([f"{pool[n][1].get('title') or ''}\n{str(pool[n][1].get('body') or '')[:600]}" for n in missing])
        for n, vector in zip(missing, made, strict=True):
            cache[keys[n]] = vector
        while len(cache) > 4 * MEANING_POOL:
            cache.pop(next(iter(cache)))
    return [cache.get(key) for key in keys]


def rows_of(items: Matched) -> list[EntryOut]:
    """The Matching records rows of matched items."""
    return [_row(key, found) for key, found in items]


def notes_of(items: Matched) -> list[dict]:
    """Matched items as rows of the answer's pool: the title then the words, the
    kind's label as the category the prompt shows (" [Recording]"), and the index
    source, so a citation names the one table the id is in. A chat, or an item only meaning or its kind found, is listed, not read."""
    out = []
    for (kind, source, ref_id), found in items:
        if kind == "chat" or found.get("by_meaning") or found.get("by_kind"):
            continue
        title = (found.get("title") or "").strip() or LABELS.get(kind, kind.title())
        body = (found.get("body") or "").strip()
        out.append({
            "id": ref_id, "kind": kind, "source": source, "title": title,
            "content": f"{title}\n\n{body}"[:READ_CHARS] if body else title,
            "created_at": found.get("written") or None, "category": LABELS.get(kind, kind.title()),
            "from_outside": kind in OUTSIDE_KINDS, "attached": False, "named": True, "connected": False, "match_info": None,
        })
    return out


#: What Chat's Attach offers beside notes, documents, files and boards, each with its index source, and how one is named.
THINGS = {"goal": "goals", "reminder": "reminders", "bookmark": "bookmarks", "recording": "recordings", "contact": "contacts"}
THING_REF = rf"^({'|'.join(THINGS)}):[1-9]\d{{0,17}}$"


def _goal_facts(session: Session, goal: goals_repo.Goal) -> str:
    own = goals_repo.shape(goal, goals_repo.items_of(session, goal.id))
    day = date.fromisoformat(own["target_date"]) if own["target_date"] else None
    target = f" Due {calendar_words.day_said(day, config.loaded_user_now().date())}." if day else ""
    steps = [f"- [{'x' if item['done'] else ' '}] {item['text']}" for item in own["items"]]
    state = "Achieved" if own["done_at"] else f"{own['progress']['done']} of {own['progress']['total']} steps done" if steps else "Not done"
    return "\n".join([f"{state}.{target}", *steps])


def _thing_facts(session: Session, kind: str, ref_id: int) -> str:
    """What a goal, a reminder or a contact says of itself, which the index keeps in part: how far it is, when it is due, when they were born."""
    if kind == "reminder" and (rem := reminders_repo.by_ids(session, [ref_id]).get(ref_id)) is not None:
        due = clock.aware_utc(rem.due_at).astimezone(config.loaded_user_now().tzinfo)
        return f"{'Done' if rem.done else 'Not done'}. Due {calendar_words.day_said(due.date(), config.loaded_user_now().date())} at {due.strftime('%H:%M')}." + "".join(f"\n{more}" for more in (rem.location, rem.description) if more)
    if kind == "goal" and (goal := goals_repo.find(session, ref_id)) is not None:
        return _goal_facts(session, goal)
    if kind == "contact" and (contact := contacts_repo.find(session, ref_id)) is not None:
        return f"Birthday: {contact.birthday}" if contact.birthday else ""
    return ""


def _things(session: Session, refs: list[str]) -> Matched:
    """What "kind:id" refs name, in order, each once. One that is gone, binned or private is not in the index, so never here."""
    pairs = [ref.split(":", 1) for ref in dict.fromkeys(refs)]
    keys = [(kind, THINGS[kind], int(ref_id)) for kind, ref_id in pairs if kind in THINGS]
    found = indexed(session, [key for key in keys if key[0] != "contact"])
    found.update(_contacts_found(session, [ref_id for kind, _, ref_id in keys if kind == "contact"]))
    return [(key, found[key]) for key in keys if key in found]


def attached(session: Session, refs: list[str]) -> list[dict]:
    """The goals, reminders, bookmarks, recordings and contacts a person attached, as rows of the answer's pool."""
    out = []
    for key, found in _things(session, refs):
        facts = _thing_facts(session, key[0], key[2])
        #: Everything the index has of a goal or a reminder is in its facts.
        words = facts if key[0] in ("goal", "reminder") else "\n".join(part for part in (facts, (found.get("body") or "").strip()) if part)
        out += [{**row, "attached": True, "named": False} for row in notes_of([(key, {**found, "body": words})])]
    return out


#: "How far is it", "what is left": how an attached goal or reminder stands, which no sentence of its own says.
_HOW_IT_STANDS = lazy_compile(r"\b(?:how far|how(?:'s| is) (?:it|this|that) (?:going|coming)|left|remain(?:s|ing)?|progress|next step|what(?:'s| is) next|finished|done|complete[d]?)\b", re.I)


def standing(session: Session, refs: list[str], question: str) -> list[dict] | None:
    """The answer, with no model, to how the attached goals and reminders stand; None for any other question."""
    if not refs or not _HOW_IT_STANDS.search(question or ""):
        return None
    said = []
    for (kind, _, ref_id), found in _things(session, refs):
        if kind in ("goal", "reminder"):
            state, _, rest = _thing_facts(session, kind, ref_id).partition("\n")
            said.append(f"**{(found.get('title') or '').strip()}**: {state[:1].lower()}{state[1:]}" + (f"\n\n{rest}" if rest else ""))
    return [{"type": "answer", "delta": "\n\n".join(said)}] if said else None


def thing_cards(session: Session, refs: set[str]) -> dict[str, dict]:
    """The cards of a saved message's attached things, by ref, as they are called now."""
    return {f"{kind}:{ref_id}": {"id": ref_id, "kind": kind, "name": (found.get("title") or "").strip() or LABELS[kind]}
            for (kind, _, ref_id), found in _things(session, sorted(refs))}


def sourced(rows: list[dict], notes: list[dict]) -> None:
    """A composed answer's row for a matched item names the index source its id is in, as a
    model's does (`chat_attach.cited_by_kind`), so its mark opens that item; a document's names the line it opens at."""
    documents = {("document", n.get("id")): n for n in notes if n.get("kind") == "document"}
    source = {(n.get("kind"), n.get("id")): n["source"] for n in notes if n.get("source")}
    for row in rows:
        if (key := (row.get("kind"), row.get("note_id"))) in source:
            row.setdefault("kind_source", source[key])
        if key[0] == "document" and key in documents and (line := document_sources.line_of(documents[key], row)):
            row["line"] = line


#: What an empty board or map is called where the answer names it.
_BOARD_NOUNS = {"map": "mind map", "board": "board"}


def with_empty_boards(text: str, notes: list[dict], question: str | None) -> str:
    """An empty board or map the question matched by its title is named as empty (L-chat-667): it has no
    sentence to quote, so a composed answer read past it. Where the answer already links it ("The other is
    X.", or one of a list), the link says so; else a line of its own, first when the question is its title, else last."""
    asked = {w for w in re.findall(r"[a-z0-9]+", (question or "").lower())}
    for row in notes:
        title = str(row.get("content") or "").strip()
        if row.get("kind") not in _BOARD_NOUNS or not title or "\n" in title:
            continue
        noun, link = _BOARD_NOUNS[row["kind"]], f"[**{title}**](#/library/board/{row['id']})"
        if link in text:  # what it is comes with the link's own words below, and is said once
            text = text.replace(f"the {noun} {link}", link, 1)
        if f"{link}." in text:
            text = text.replace(f"{link}.", f"{link}, a {noun} with nothing on it yet.", 1)
        elif link in text:  # one of a list ("The others are X and Y.")
            text = text.replace(link, f"{link} (a {noun} with nothing on it yet)", 1)
        elif title.lower() not in text.lower():
            line = f"Your {noun} {link} has nothing on it yet."
            named = set(re.findall(r"[a-z0-9]+", title.lower())) <= asked
            text = f"{line}\n\n{text}" if named else f"{text}\n\n{line}"
    return text


def _extra_row(hit: dict) -> EntryOut:
    """A space, saved search or template as a row: a number for `id` (the space's, or one made from
    the name, stable across turns) and its own text id as `kind_ref`; a saved search's words are its query."""
    text_id = str(hit["id"])
    return EntryOut(
        id=int(text_id) if text_id.isdigit() else zlib.crc32(f"{hit['source']}:{text_id}".encode()) & 0x7FFFFFFF,
        content=str(hit.get("snippet") or ""), title=str(hit.get("title") or ""),
        category=hit.get("type") or LABELS[hit["kind"]], tags=[], ai_confidence=0, created_at=utcnow(),
        kind=hit["kind"], kind_source=hit["source"], kind_ref=text_id,
    )


def extra_rows(session: Session, terms: list[str], question: str) -> list[EntryOut]:
    """The spaces, saved searches and templates whose name (or a search's query, a template's text)
    holds every term of the question (L-chat-665): never a private space, as Find anything shows them."""
    from tessellate.core import deps
    from tessellate.search import extras

    if not terms or len(question or "") > 300:
        return []
    return [_extra_row(hit) for hit in extras.find(session, deps.get_config(), " ".join(terms), list(EXTRA_KINDS))[:EXTRA_CAP]]


def ref(row) -> int | str:  # noqa: ANN001
    """How a saved Ask turn names a row: a note's (or a board's) id, or "kind:source:id"."""
    kind = getattr(row, "kind", None)
    if kind in EXTRA_KINDS:
        return f"{kind}:{row.kind_source}:{getattr(row, 'kind_ref', None) or row.id}"
    return f"{kind}:{row.kind_source}:{row.id}" if kind and kind not in ("board", "map") else row.id


def _private_documents(session: Session, keys: list[tuple[str, str, int]]) -> dict:
    """The private documents among these, as the index, which leaves them out, would give them."""
    asked = {key[2]: key for key in keys if key[0] in DOCUMENT_KINDS}
    own = documents_repo.by_ids(session, list(asked)) if asked else []
    return {asked[d.id]: {"title": d.title, "body": d.content, "written": d.created_at.isoformat() if d.created_at else ""} for d in own if d.is_private}


def rows_from_refs(session: Session, refs: list, private: bool = False) -> dict[str, EntryOut]:
    """The item rows a saved turn named, by their ref, as they read now; a space, saved search or
    template found again by its name, as it reads now (gone, it is left out)."""
    keys, extra = [], []
    for item in refs:
        kind, source, ref_id = (str(item).split(":", 2) + ["", ""])[:3] if isinstance(item, str) else ("", "", "")
        if kind and source and ref_id.isdigit() and kind not in EXTRA_KINDS:
            keys.append((kind, source, int(ref_id)))
        elif kind in EXTRA_KINDS and source and ref_id:
            extra.append((kind, source, ref_id))
    opened = _private_documents(session, keys) if private else {}
    rows = _rows(session, keys) + timed(session, [_row(key, held) for key, held in opened.items()]) + [row for key in extra if (row := _extra_again(session, *key)) is not None]
    return {ref(row): row for row in rows}


def _extra_again(session: Session, kind: str, source: str, ref_id: str) -> EntryOut | None:
    from tessellate.core import deps
    from tessellate.repo import spaces as spaces_repo
    from tessellate.search import extras

    name = ref_id
    if kind == "space":
        space = spaces_repo.find(session, ref_id)
        name = space.name if space is not None else ""
    hits = extras.find(session, deps.get_config(), name, [kind]) if name else []
    return next((_extra_row(hit) for hit in hits if hit["source"] == source and str(hit["id"]) == ref_id), None)
