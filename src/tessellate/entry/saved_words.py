"""A saved search, a saved filter or a document's ```query block that names a tag, category, space or group follows its
rename (L-general-3329). Each kept the old word and found nothing from then on.

`follow` rewrites them and answers what it did; `restore` puts that back and answers its own opposite, so one shape
serves Undo and Redo. A locked private document is left as it is, as a link rename leaves it."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable

from sqlalchemy.orm import Session

from tessellate.core import deps
from tessellate.core.database import Document, utcnow
from tessellate.repo import documents as documents_repo

#: The two lists in the preferences, and the words each reads before a name of this kind. `in:` is a space in the search
#: and a category in the Notes filter (notes-list.js `parseNoteQuery`).
_SEARCH = {"tag": "tags?", "category": "cat|category", "space": "space|in", "group": "group"}
_WORDS = {"saved_finds": _SEARCH, "saved_searches": {**_SEARCH, "category": "cat|category|in", "space": "space"}}
QUERY_CAP = 200  # routes_settings.SavedSearch
_BLOCK = re.compile(r"^(```query[^\S\n]*\n)(.*?)(^```)", re.MULTILINE | re.DOTALL)
#: A block's line that is not a query typed in place: the name of a saved one, or how many to show.
_NOT_TYPED = re.compile(r"\s*(?:saved|limit)\s*:", re.IGNORECASE)


def _key(name: str) -> str:
    return " ".join(name.split()).casefold()


def renamed_query(query: str, kind: str, moves: dict[str, str], words: dict[str, str] = _SEARCH) -> str:
    """`query` with the names in `moves` (old to new) as they are now. A tag nested under a renamed one goes with it."""
    wanted = {_key(old): new for old, new in moves.items()}

    def now(name: str) -> str | None:
        if _key(name) in wanted:
            return wanted[_key(name)]
        parent, slash, rest = name.rpartition("/") if kind == "tag" else ("", "", "")
        under = now(parent) if slash and parent else None
        return None if under is None else f"{under}/{rest}"

    def swap(match: re.Match) -> str:
        said = match["quoted"] if match["quoted"] is not None else match["bare"]
        new = now(said)
        if new is None or '"' in new:
            return match.group(0)
        return f'{match["lead"]}"{new}"' if re.search(r"\s", new) else f'{match["lead"]}{new}'

    text = re.sub(rf'(?<!\S)(?P<lead>-?(?:{words[kind]}):#?)(?:"(?P<quoted>[^"]*)"|(?P<bare>[^\s"]+))', swap, query, flags=re.IGNORECASE)
    if kind == "tag":  # `#garden`, which has no spelling for a name of two words
        text = re.sub(
            r"(?<!\S)(?P<minus>-?)#(?P<bare>[^\s\"]+)",
            lambda m: m.group(0) if (new := now(m["bare"])) is None or '"' in new else f'{m["minus"]}tag:"{new}"' if re.search(r"\s", new) else f'{m["minus"]}#{new}',
            text,
        )
    return text


def _renamed_blocks(text: str, kind: str, moves: dict[str, str]) -> str:
    def block(match: re.Match) -> str:
        lines = [line if _NOT_TYPED.match(line) else _line(line) for line in match[2].splitlines(keepends=True)]
        return match[1] + "".join(lines) + match[3]

    def _line(line: str) -> str:
        head = re.match(r"\s*(?:search\s*:\s*)?", line, re.IGNORECASE).end()
        return line[:head] + renamed_query(line[head:], kind, moves)

    return _BLOCK.sub(block, text)


def _fingerprint(text: str) -> str:
    return hashlib.sha256((text or "").encode()).hexdigest()


def _write(session: Session, document: Document, text: str, said: str) -> dict:
    kept = documents_repo.name_version(session, document, said).id
    document.content, document.updated_at = text, utcnow()
    return {"id": document.id, "revision_id": kept, "wrote": _fingerprint(text)}


def _answer(saved: list[dict], documents: list[dict]) -> dict:
    """What followed; empty when nothing did, so an answer without it says so by leaving it out."""
    return {"saved": saved, "documents": documents} if saved or documents else {}


def follow(session: Session, kind: str, olds: Iterable[str], new: str) -> dict:
    """The saved queries and query blocks that name any of `olds`, written with `new`, in one commit. For after the
    rename's own commit: a rename that failed leaves them alone."""
    moves = {old: new for old in olds if _key(old) != _key(new)}
    if not moves:
        return {}
    config, saved = deps.get_config(), []
    for name, words in _WORDS.items():
        rows = [dict(row) for row in config.get_preference(name, []) or []]
        changed = []
        for row in rows:
            now = renamed_query(row["query"], kind, moves, words)
            if now != row["query"] and len(now) <= QUERY_CAP:
                changed.append({"list": name, "name": row["name"], "was": row["query"], "now": now})
                row["query"] = now
        if changed:
            config.set_preference(name, rows)
            saved += changed
    documents = []
    for document in documents_repo.writing(session, "%```query%"):
        text = _renamed_blocks(document.content, kind, moves)
        if text != document.content:
            documents.append(_write(session, document, text, "Before a rename"))
    session.commit()
    return _answer(saved, documents)


def _put_back(rows: list[dict], items: list[dict]) -> list[dict]:
    """These queries as they were, each only while it says what the rename wrote. The opposite of each one put back."""
    back = []
    for item in items:
        for row in rows:
            if row["name"] == item["name"] and row["query"] == item["now"]:
                row["query"] = item["was"]
                back.append({**item, "was": item["now"], "now": item["was"]})
    return back


def restore(session: Session, saved: list[dict], documents: list[dict]) -> dict:
    """What `follow` (or this) did, put back: a query or document changed since is left. Answers its own opposite."""
    config, back = deps.get_config(), []
    for name in _WORDS:
        rows = [dict(row) for row in config.get_preference(name, []) or []]
        put = _put_back(rows, [item for item in saved if item["list"] == name])
        if put:
            config.set_preference(name, rows)
        back += put
    editable = {row.id: row for row in documents_repo.writing(session, "%```query%")}
    wrote = []
    for item in documents:
        document = editable.get(item["id"])
        version = next((row for row in documents_repo.revisions(session, item["id"]) if row.id == item["revision_id"]), None)
        if document is not None and version is not None and _fingerprint(document.content) == item["wrote"]:
            wrote.append(_write(session, document, version.content or "", "Before undoing a rename"))
    session.commit()
    return _answer(back, wrote)


def put_back(session: Session, held: object) -> dict:
    """`restore` for what `follow` answered, as an Undo's own arguments hold it."""
    lists = [held.get(key) for key in ("saved", "documents")] if isinstance(held, dict) else []
    return restore(session, *([row for row in rows or [] if isinstance(row, dict)] for rows in lists)) if lists else {}


def undo_of(session: Session, undo: dict) -> int:
    """One of `tidy._UNDO_STEPS`: the queries that followed its merges. A plain rename's follow its own undo, and none is counted."""
    for held in reversed(undo.get("queries") or []):
        restore(session, held["saved"], held["documents"])
    return 0
