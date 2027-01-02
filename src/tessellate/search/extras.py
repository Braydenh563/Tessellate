"""The kinds Find anything shows that the index does not hold (L-general-183): spaces, saved searches and filters,
templates, flashcard and quiz sets, meetings as a kind of their own, and contacts.

They are small lists (a few spaces, at most thirty saved searches, a handful of templates) or already a row
elsewhere (a study set is a document, a meeting a note typed Meeting), and the first three live in preferences or
under a text id, which the index's integer row ids cannot carry. So they are read when asked, by every word in
the title or the text, and merged into `GET /search` by score. A private note, a binned row and a private space
are never shown, as the index never holds them."""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core import first_line
from tessellate.entry import people_names
from tessellate.search import query

EXTRA_KINDS = ("space", "view", "template", "study", "meeting", "contact")

_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def _terms(q: str) -> list[str]:
    """The plain words of a query: an operator (`tag:x`, `-word`) is the engine's, not a name to look for.
    Signs are looked for as typed, as the engine does: "c++" read as "c" listed every space with a c in its name."""
    if letters := query.typed(q).letters:
        return [letters.lower()]
    return [word.lower() for token in q.split() if ":" not in token and not token.startswith("-") for word in _WORD.findall(token)]


def _score(terms: list[str], title: str, body: str) -> float:
    """0 unless every term is in the title or the text; a title match ranks over a text one."""
    head, rest = title.lower(), body.lower()
    if not terms or not all(term in head or term in rest for term in terms):
        return 0.0
    return 0.5 + 0.4 * (sum(term in head for term in terms) / len(terms))


def _hit(
    kind: str, source: str, ref: Any, title: str, snippet: str, score: float, *, why: str,
    space: str = "default", where: str = "", type_word: str = "", held: str = "",
) -> dict:
    facts = {"where": where, "type": type_word, "held": held}
    return {
        "kind": kind, "id": ref, "source": source, "title": title, "snippet": snippet[:160],
        "scores": {"bm25": round(score, 4), "cosine": 0.0, "graph": 0.0}, "score": round(score, 4),
        "explain": [why], "space": space, "written": "", "flags": [], "category": None,
        **{key: value for key, value in facts.items() if value},
    }


def _present(session: Session, want: set[str]) -> dict[str, list[tuple[str, str]]]:
    """What the notebook holds of the row kinds, in one statement (the 2,000-note search budget): every public space
    as (id, name) (a private one as "private", never shown), and the ids of any study-set document and Meeting-typed note, so those two are read only when one
    exists."""
    from sqlalchemy import String, case, cast, literal, union_all

    from tessellate.search.hit_facts import SPACE_NAMES

    from tessellate.core.database import EntryProperty, Space
    from tessellate.core.database_models_more import Document

    parts = []
    if "space" in want:
        parts.append(select(case((Space.is_private.is_(True), "private"), else_="space"), cast(Space.id, String), Space.name))
    if "study" in want:
        parts.append(select(literal("study"), cast(Document.id, String), literal("")).where(Document.properties.like("%study%"), Document.deleted_at.is_(None)).limit(1))
    if "meeting" in want:
        typed = (EntryProperty.key == "type", func.lower(EntryProperty.value) == "meeting")
        parts.append(select(literal("meeting"), cast(EntryProperty.entry_id, String), literal("")).where(*typed).limit(1))
    if "contact" in want:
        from tessellate.core.database_contacts import Contact

        parts.append(select(literal("contact"), cast(Contact.id, String), literal("")).where(Contact.is_private.is_(False)).limit(1))
    found: dict[str, list[tuple[str, str]]] = {}
    if parts:
        for kind, ref, name in session.execute(union_all(*(part.subquery().select() for part in parts))):
            found.setdefault(kind, []).append((ref, name or ""))
    if "space" in want:  # every space's name, private ones too, so the hits' space names need no second read
        session.info[SPACE_NAMES] = {ref: name for ref, name in [*found.get("space", []), *found.get("private", [])]}
    return found


def _spaces(rows: list[tuple[str, str]], terms: list[str]) -> list[dict]:
    out = []
    for ref, name in rows:
        score = _score(terms, name, "")
        if score:
            out.append(_hit("space", "spaces", ref, name, "", score, why="matched the name", where="Spaces", type_word="Space"))
    return out


def _views(config, terms: list[str]) -> list[dict]:  # noqa: ANN001
    out = []
    for key, where, word in (("saved_finds", "In saved searches", "Saved search"), ("saved_searches", "In saved filters", "Saved filter")):
        for item in config.get_preference(key, []) or []:
            if not isinstance(item, dict):
                continue
            name, query = str(item.get("name") or ""), str(item.get("query") or "")
            score = _score(terms, name, query)
            if score:
                out.append(_hit("view", key, name, name, query, score, why="matched the name" if _score(terms, name, "") else "matched the query", where=where, type_word=word))
    return out


def _templates(config, terms: list[str]) -> list[dict]:  # noqa: ANN001
    out = []
    for item in config.get_preference("custom_templates", []) or []:
        if not isinstance(item, dict):
            continue
        name, text = str(item.get("name") or ""), str(item.get("content") or "")
        score = _score(terms, name, f"{item.get('description') or ''}\n{text}")
        if score:
            out.append(_hit("template", "templates", name, name, first_line.of(text), score, why="matched the name" if _score(terms, name, "") else "matched the text", where="In Templates", type_word="Template"))
    return out


def _study(session: Session, terms: list[str], space: str) -> list[dict]:
    from tessellate.entry import study_sets
    from tessellate.repo import study as study_repo

    out, shown = [], study_repo.open_sources(session)
    for doc in study_repo.marked_rows(session):
        record = study_sets.marked(doc)
        if record is None or doc.is_private or (space and (doc.workspace_id or "default") != space) or not shown(doc):
            continue
        score = _score(terms, doc.title or "", doc.content or "")
        if score:
            kind = study_sets.KINDS[record["kind"]]
            out.append(_hit("study", "study", doc.id, doc.title, _first_other(doc.content, doc.title), score, why="matched the name" if _score(terms, doc.title or "", "") else "matched a card", space=doc.workspace_id or "default", where="In the Library", type_word=kind))
    return out


def _first_other(body: str | None, title: str | None) -> str:
    from tessellate.entry.properties import strip as strip_properties

    for line in strip_properties(body or "").splitlines():
        flat = line.strip().lstrip("# ").strip()
        if flat and flat != (title or "").strip():
            return flat
    return ""


def meetings(session: Session, terms: list[str], space: str) -> list[dict]:
    """Notes typed Meeting, found by their text and tags."""
    from tessellate.core.database import EntryProperty
    from tessellate.core import database as db
    from tessellate.entry import meetings as shape
    from tessellate.search import index as search_index

    typed = select(EntryProperty.entry_id).where(EntryProperty.key == "type", func.lower(EntryProperty.value) == "meeting")
    out = []
    for entry in session.scalars(select(db.Entry).where(db.Entry.id.in_(typed), db.Entry.is_private.is_(False), db.Entry.is_deleted.is_(False))):
        if (space and (entry.workspace_id or "default") != space) or search_index._in_private_space(entry):  # noqa: SLF001
            continue
        title = search_index._first_line(entry.content)  # noqa: SLF001
        score = _score(terms, title, f"{entry.content or ''} {search_index._tagstext(entry.tags)}")  # noqa: SLF001
        if score:
            #: Its day, and its first line of words rather than the word "Agenda" (L-general-12004: a meeting and the next
            #: one, same name and people, read as one row printed twice).
            words = "\n".join(line for line in (entry.content or "").splitlines() if not line.lstrip().startswith("## "))
            out.append(_hit(
                "meeting", "meetings", entry.id, title, _first_other(words, title), score,
                why="matched the title" if _score(terms, title, "") else "matched the text",
                space=entry.workspace_id or "default", where="In Notes", type_word="Meeting",
                held=shape.meeting_day(entry.content),
            ))
    return out


def _detail_words(stored: str | None) -> list[str]:
    """The values of a contact's details or fields (a JSON list of `{label, value}`), one line each."""
    try:
        rows = json.loads(stored or "[]")
    except ValueError:
        return []
    return [f"{row.get('label') or row.get('kind') or ''} {row.get('value') or ''}".strip() for row in rows if isinstance(row, dict)]


def contacts(session: Session, ids: list[int] | None = None) -> list[tuple[Any, str]]:
    """Every contact a list may name (or those of `ids`) with its words, newest change first:
    never a private one, one of a private space, or any for an outside client held to some notes."""
    from tessellate.core import mcp_scope
    from tessellate.core.database_contacts import Contact
    from tessellate.search.index_core import _in_private_space

    if mcp_scope.current.get() is not None:
        return []
    query = select(Contact).where(Contact.is_private.is_(False), *([] if ids is None else [Contact.id.in_(ids)]))
    out = []
    for contact in session.scalars(query.order_by(Contact.updated_at.desc(), Contact.id.desc())):
        if _in_private_space(contact):
            continue
        lines = [contact.description or "", *_detail_words(contact.details), *_detail_words(contact.fields)]
        out.append((contact, "\n".join(line for line in lines if line.strip())))
    return out


def _contacts(session: Session, terms: list[str], space: str) -> list[dict]:
    out = []
    others = {e.id: people_names.names_of(e) for e in people_names.with_other_names(session)}
    for contact, words in contacts(session):
        called = [name for name in others.get(contact.entity_id, []) if name.casefold() != (contact.name or "").casefold()]
        words = "\n".join(line for line in (f"Also called {', '.join(called)}" if called else "", words) if line)
        score = _score(terms, contact.name or "", words)
        if score and (not space or (contact.workspace_id or "default") == space):
            out.append(_hit("contact", "contacts", contact.id, contact.name, words.replace("\n", " · "), score, why="matched its details", space=contact.workspace_id or "default", where="In Contacts", type_word="Contact"))
    return out


def find(session: Session, config, q: str, kinds: list[str], space: str = "") -> list[dict]:  # noqa: ANN001
    """The extra kinds' hits for `q`, best first; `kinds` limits them (none asks for all)."""
    terms = _terms(q)
    if not terms:
        return []
    want = set(kinds) & set(EXTRA_KINDS) if kinds else set(EXTRA_KINDS)
    present = _present(session, want)
    out: list[dict] = _spaces(present.get("space", []), terms)
    if "view" in want:
        out += _views(config, terms)
    if "template" in want:
        out += _templates(config, terms)
    if present.get("study"):
        out += _study(session, terms, space)
    if present.get("meeting"):
        out += meetings(session, terms, space)
    if present.get("contact"):
        out += _contacts(session, terms, space)
    return sorted(out, key=lambda hit: -hit["score"])
