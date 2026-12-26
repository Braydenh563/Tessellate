"""What the notebook itself says about saved links (owner, 2026-12-22: the Bookmarks page "still feels barren").

`naming` is the notes, documents and chats that name a bookmark; `offers` is the addresses the notes hold that are not
bookmarks yet. Both read only text the notebook already has: nothing is fetched, and a private or binned note is never
read, open or shut. Two addresses are one page when `address_key` says so (`http`, `www.`, a closing slash, the
fragment and a tracking tag make no other page).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Collection, Iterator
from urllib.parse import parse_qsl, urlencode, urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import (
    LIKE_ESCAPE,
    Bookmark,
    Conversation,
    Entry,
    EntryBookmark,
    like_escape,
)
from tessellate.core.picture_kinds import PICTURE_ALT
from tessellate.entry.manager_text import display_title
from tessellate.repo import documents as documents_repo

#: Rows a bookmark's page lists of each kind, and notes read for addresses (the newest that hold one).
PAGE_NAMED = 20
NOTES_READ = 400
#: Addresses offered at once: a hint under a short list, not a second list.
MOST_OFFERED = 3

_ADDRESS = re.compile(r"https?://[^\s<>\"'“”‘’`|\\]+", re.I)
_LINK_WORDS = re.compile(r"(!?)\[([^\[\]\n]{0,200})\]\($")
_TRACKING = re.compile(r"^(?:utm_\w+|fbclid|gclid|mc_[ce]id|igshid)$", re.I)
_PICTURE = re.compile(rf"\.(?:{PICTURE_ALT})$", re.I)


def address_key(url: str) -> str:
    """One page, however its address was written; "" for what is not a page on the web."""
    try:
        parts = urlsplit((url or "").strip())
        host = (parts.hostname or "").removeprefix("www.")
        port = f":{parts.port}" if parts.port and parts.port not in (80, 443) else ""
    except ValueError:
        return ""
    if parts.scheme.lower() not in ("http", "https") or not host:
        return ""
    query = urlencode([pair for pair in parse_qsl(parts.query, keep_blank_values=True) if not _TRACKING.match(pair[0])])
    return f"{host}{port}{parts.path.rstrip('/')}{'?' + query if query else ''}"


def _tidy(found: str) -> str:
    """The address without the sentence round it: a full stop, a bracket it did not open."""
    while found:
        last = found[-1]
        if last in ".,;:!?*_~" or (last == ")" and found.count(")") > found.count("(")) or (last == "]" and found.count("]") > found.count("[")):
            found = found[:-1]
        else:
            break
    return found


def addresses_in(text: str) -> Iterator[tuple[str, str]]:
    """`(address, the words it was linked with)` for each one in a text, pictures left out."""
    for match in _ADDRESS.finditer(text or ""):
        url = _tidy(match.group())
        before = _LINK_WORDS.search(text[max(0, match.start() - 210) : match.start()])
        if (before and before[1]) or _PICTURE.search(urlsplit(url).path):
            continue
        words = " ".join(before[2].split()) if before else ""
        yield url, "" if words.lower().startswith(("http:", "https:")) else words


def _names(text: str, key: str) -> bool:
    return any(address_key(url) == key for url, _ in addresses_in(text))


def _visible():  # noqa: ANN202
    return Entry.is_deleted.is_(False), Entry.is_private.is_(False)


def _said_in(message: object) -> str:
    return str(message.get("content") or "") if isinstance(message, dict) else ""


def _chats(session: Session, like: str, key: str) -> list[dict]:
    rows = session.scalars(
        select(Conversation).where(Conversation.messages.ilike(like, escape=LIKE_ESCAPE)).order_by(Conversation.updated_at.desc())
    )
    found = []
    for chat in rows:
        try:
            messages = json.loads(chat.messages or "[]")
        except ValueError:
            continue
        if any(_names(_said_in(message), key) for message in messages):
            found.append({"kind": "chat", "id": chat.id, "title": chat.title, "at": chat.updated_at.isoformat()})
        if len(found) == PAGE_NAMED:
            break
    return found


def naming(session: Session, bookmark: Bookmark) -> list[dict]:
    """The notes (the ones it is attached to as well), documents and chats that name this link: `{kind, id, title, at}`."""
    attached = select(EntryBookmark.entry_id).where(EntryBookmark.bookmark_id == bookmark.id)
    key = address_key(bookmark.url)
    like = f"%{like_escape(key.split('?', 1)[0])}%"
    held = Entry.id.in_(attached)
    where = held | Entry.content.ilike(like, escape=LIKE_ESCAPE) if key else held
    kept = set(session.scalars(attached))
    notes = [
        {"kind": "note", "id": note.id, "title": display_title(note.content), "at": note.created_at.isoformat()}
        for note in session.scalars(select(Entry).where(*_visible(), where).order_by(Entry.created_at.desc(), Entry.id.desc()))
        if note.id in kept or _names(note.content, key)
    ][:PAGE_NAMED]
    if not key:
        return notes
    documents = [
        {"kind": "document", "id": doc.id, "title": doc.title or "Untitled document", "at": doc.updated_at.isoformat()}
        for doc in reversed(documents_repo.writing(session, like))
        if _names(doc.content, key)
    ][:PAGE_NAMED]
    return notes + documents + _chats(session, like, key)


def mark_of(key: str) -> str:
    """How "Not now" on an address is kept: a mark of it, so the settings file never holds what a note said."""
    return "link:" + hashlib.sha256(key.encode()).hexdigest()[:20]


def _on_this_computer(key: str) -> bool:
    host = key.split("/", 1)[0].split(":", 1)[0]
    return "." not in host or host.startswith("127.")


def offers(session: Session, kept_back: Collection[str]) -> list[dict]:
    """Addresses in the newest notes that are not saved, the one most notes hold first: `{key, url, title, notes, note}`."""
    saved = {address_key(url) for url in session.scalars(select(Bookmark.url))}
    notes = session.execute(
        select(Entry.id, Entry.content)
        .where(*_visible(), Entry.content.ilike("%http%://%"))
        .order_by(Entry.created_at.desc(), Entry.id.desc())
        .limit(NOTES_READ)
    )
    found: dict[str, dict] = {}
    for note_id, content in notes:
        seen: set[str] = set()
        for url, words in addresses_in(content):
            key = address_key(url)
            if not key or key in saved or key in seen or _on_this_computer(key) or mark_of(key) in kept_back:
                continue
            seen.add(key)
            row = found.setdefault(key, {"key": mark_of(key), "url": url, "title": "", "notes": 0, "note": {"id": note_id, "title": display_title(content)}})
            row["notes"] += 1
            row["title"] = row["title"] or words[:200]
            #: The shorter way of writing it: no closing slash, no tracking tag.
            row["url"] = min(row["url"], url, key=len)
    return sorted(found.values(), key=lambda row: -row["notes"])[:MOST_OFFERED]
