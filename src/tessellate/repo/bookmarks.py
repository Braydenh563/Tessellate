"""Bookmarks: saved links, and the two join tables that attach one to a note or
a document. The first resource behind a repository (INBOX 1499); see
`repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core import webclip
from tessellate.entry.schemas import HEX_COLOUR
from tessellate.core.database import LIKE_ESCAPE, Bookmark, DocumentBookmark, EntryBookmark, like_escape, stamp, utcnow
from tessellate.core.jsontext import json_dict
from tessellate.entry import manager_purge
from tessellate.entry.manager import log_action
from tessellate.repo import Conflict, Invalid, NotFound, content, map_refs
from tessellate.repo.bookmarks_named import address_key

MISSING = "That bookmark could not be found."

#: The same allowlist `safeHref()` in frontend/js/app.js applies to markdown
#: links (`tests/test_markdown_link_schemes.py`): web, mail, phone. A bare
#: host with no scheme at all ("google.com") is not on this list because it
#: never reaches it, see below.
ALLOWED_URL_SCHEMES = ("http", "https", "mailto", "tel")
#: Same shape as the scheme frontend/js/notes-list.js's `safeHref()` looks for
#: (`^[a-z][a-z0-9+.-]*:`): anything before the first colon that reads as a
#: URI scheme, case-insensitively.
_SCHEME_RE = re.compile(r"^([a-z][a-z0-9+.-]*):", re.IGNORECASE)

#: The fields `update` may change, each already cleaned by `clean_fields`.
EDITABLE = ("url", "title", "note", "pinned", "is_read", "group_name", "tags", "icon", "color")

#: The highlight colours a link or folder may take by name (L5), drawn by library-links.js `LOOKS`. A link may also
#: keep a `#rrggbb` of the person's own, drawn as the shade of it that shows in light and in dark.
COLORS = ("red", "orange", "yellow", "green", "teal", "blue", "purple", "pink", "gray")
#: An icon is a Phosphor name ("ph:star") or a few emoji; markup never gets in.
_ICON_RE = re.compile(r"^ph:[a-z0-9-]{1,60}$")
MAX_EXCERPT = 400
#: The longest thing a page may say of itself (a paper's authors).
MAX_FACT = 600
MAX_PAGE_TEXT = 20_000
#: A fetched icon larger than this (as a data address) is not stored.
MAX_FAVICON = 60_000


def clean_icon(raw: str) -> str:
    """"" (automatic), a Phosphor name or a short emoji; anything else is refused."""
    icon = (raw or "").strip()
    if not icon or _ICON_RE.match(icon):
        return icon
    if len(icon) <= 16 and not any(ch in icon for ch in "<>&\"'\\") and not any(ch.isalnum() and ch.isascii() for ch in icon):
        return icon
    raise Invalid("Pick an icon from the list or an emoji.")


def clean_color(raw: str) -> str:
    color = (raw or "").strip().lower()
    if color and color not in COLORS and not HEX_COLOUR.fullmatch(color):
        raise Invalid(f"Pick a colour from: {', '.join(COLORS)}.")
    return color

#: A link's tags: how many, and how long one may be. A tag never holds a comma (the stored form is comma-joined).
MAX_TAGS = 12
MAX_TAG_CHARS = 30


def clean_tags(raw: object) -> str:
    """Tags as stored: a list or a comma-separated string, trimmed, one space between words, no '#' lead,
    without repeats (case ignored, the first spelling kept), at most `MAX_TAGS` of `MAX_TAG_CHARS`."""
    parts = raw.split(",") if isinstance(raw, str) else [str(p).replace(",", " ") for p in (raw or [])]
    seen: set[str] = set()
    out: list[str] = []
    for part in parts:
        tag = " ".join(part.split()).lstrip("#").strip()[:MAX_TAG_CHARS].strip()
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return ",".join(out[:MAX_TAGS])


def tag_list(stored: str | None) -> list[str]:
    """The stored tags as a list."""
    return [t for t in (stored or "").split(",") if t]


def normalise_url(raw: str) -> str:
    """"google.com" is what most people actually type into a bookmark box,
    requiring a scheme up front would reject the common case for no benefit,
    since a bare host is unambiguous: it's never meant as a relative path.

    A URL that *does* carry a scheme is checked against `ALLOWED_URL_SCHEMES`
    instead of being stored verbatim: this used to only prepend `https://`
    when a URL had no scheme at all, so `javascript:alert(1)` passed through
    unchanged and was stored exactly as typed. Rejecting it here (422,
    naming the allowed schemes) is the write-time half of the fix; the CSP
    was already a backstop and `library.js` now runs saved URLs through the
    frontend's own `safeHref()` before ever setting `link.href`, so a
    bookmark saved before this existed can't become a live link either.
    """
    url = raw.strip()
    if not url:
        raise Invalid("A bookmark needs a web address.")
    match = _SCHEME_RE.match(url)
    if not match:
        return f"https://{url}"
    scheme = match.group(1).lower()
    if scheme not in ALLOWED_URL_SCHEMES:
        allowed = ", ".join(f"{s}:" for s in ALLOWED_URL_SCHEMES)
        raise Invalid(
            f"Addresses starting with '{scheme}:' are not allowed. Pick one that starts with: {allowed}."
        )
    return url


def clean_fields(fields: dict) -> dict:
    """The given fields as they are stored: the address normalised, text trimmed."""
    out = dict(fields)
    if out.get("url") is not None:
        out["url"] = normalise_url(out["url"])
    for name in ("title", "note", "group_name"):
        if out.get(name) is not None:
            out[name] = out[name].strip()
    if out.get("tags") is not None:
        out["tags"] = clean_tags(out["tags"])
    if out.get("icon") is not None:
        out["icon"] = clean_icon(out["icon"])
    if out.get("color") is not None:
        out["color"] = clean_color(out["color"])
    return out


def find(session: Session, bookmark_id: int) -> Bookmark | None:
    row = session.get(Bookmark, bookmark_id)
    #: One already read in this session is answered from memory, past the bin's filter.
    return row if row is not None and row.deleted_at is None else None


def get(session: Session, bookmark_id: int) -> Bookmark:
    bookmark = find(session, bookmark_id)
    if bookmark is None:
        raise NotFound(content.said_gone(session, "bookmark", bookmark_id, MISSING))
    return bookmark


def page(session: Session, *, limit: int, offset: int) -> tuple[list[Bookmark], int]:
    """Pinned first, then newest first, one page at a time, and the total.

    The id is a tiebreaker in the ordering, not decoration: two links saved in
    the same second could otherwise swap places between two pages and hide one
    of them, which is the bug a paged list without a stable sort always has.
    """
    return first(session, limit, offset), session.scalar(select(func.count(Bookmark.id))) or 0


def first(session: Session, limit: int, offset: int = 0, among: Callable = lambda statement, _model: statement) -> list[Bookmark]:
    """`page`'s rows alone, for a list that says no total."""
    order = (Bookmark.pinned.desc(), Bookmark.created_at.desc(), Bookmark.id.desc())
    return list(session.scalars(among(select(Bookmark), Bookmark).order_by(*order).limit(limit).offset(offset)))


def by_ids(session: Session, ids: list[int]) -> list[Bookmark]:
    return list(session.scalars(select(Bookmark).where(Bookmark.id.in_(ids))))


def create(session: Session, **fields) -> tuple[Bookmark, int | None]:
    """A new bookmark, and the id of an earlier one with the same address.

    Warn, don't block (asked for directly): re-saving a link you already have
    is a normal thing to do by accident, so the row is still made and the
    caller learns which earlier bookmark shares its URL, for a toast.
    """
    fields = clean_fields(fields)
    wanted = address_key(fields["url"])
    host = wanted.split("/")[0].split("?")[0]
    near = session.execute(select(Bookmark.id, Bookmark.url).where(Bookmark.url.ilike(f"%{like_escape(host)}%", escape=LIKE_ESCAPE))).all() if wanted else []
    twin = next((i for i, url in near if address_key(url) == wanted), None) if wanted else None
    if not wanted:
        twin = session.scalar(select(Bookmark.id).where(Bookmark.url == fields["url"]).limit(1))
    bookmark = Bookmark(**fields)
    session.add(bookmark)
    session.flush()
    log_action(session, "created", "bookmark", bookmark.id, bookmark.title or bookmark.url)
    return bookmark, twin


def by_urls(session: Session, urls: list[str]) -> dict[str, Bookmark]:
    """The saved link behind each address, for the addresses that have one (a note's link cards ask).

    An address is matched with and without the slash a browser adds to its end. Of twins, the one that
    kept the most (a picture, then an excerpt) answers."""
    forms = {url: {url, url.rstrip("/"), f"{url.rstrip('/')}/"} for url in urls}
    wanted = set().union(*forms.values()) if forms else set()
    rows = session.scalars(select(Bookmark).where(Bookmark.url.in_(wanted)).order_by(Bookmark.id)).all()
    rows = sorted(rows, key=lambda b: (bool(b.has_picture), bool(b.excerpt)))
    found = {b.url: b for b in rows}
    return {url: found[form] for url, spelled in forms.items() for form in spelled if form in found}


def everything(session: Session) -> list[Bookmark]:
    """Every saved link, oldest first (an export keeps the order it was saved in)."""
    return list(session.scalars(select(Bookmark).order_by(Bookmark.created_at, Bookmark.id)))


def import_rows(session: Session, rows: list[dict]) -> tuple[list[Bookmark], int]:
    """Save the links of a browser's export; the ones already on the shelf (by address) are skipped.

    A link keeps the day the browser saved it (`added`, seconds since 1970) when that reads as a sane
    date, so a long export does not all land on today. Returns the new rows and the number skipped as
    twins, of the shelf or of an earlier row in the same file.
    """
    have = {address_key(url) or url for url in session.scalars(select(Bookmark.url))}
    made: list[Bookmark] = []
    twins = 0
    for row in rows:
        url = row["url"]
        if (address_key(url) or url) in have:
            twins += 1
            continue
        have.add(address_key(url) or url)
        bookmark = Bookmark(
            url=url, title=row.get("title", ""), group_name=row.get("group_name", ""), tags=clean_tags(row.get("tags", ""))
        )
        stamp = str(row.get("added") or "")
        if stamp.isdigit():
            try:
                when = datetime.fromtimestamp(int(stamp), tz=timezone.utc).replace(tzinfo=None)
            except (OverflowError, OSError, ValueError):
                when = None
            if when is not None and datetime(1995, 1, 1) <= when <= utcnow().replace(tzinfo=None):
                bookmark.created_at = when
        session.add(bookmark)
        made.append(bookmark)
    session.flush()
    if made:
        log_action(session, "imported", "bookmark", made[0].id, f"{len(made)} bookmarks from a file")
    return made, twins


def update(session: Session, bookmark_id: int, **fields) -> Bookmark:
    """Change the given fields; a field passed as None is left as it was."""
    bookmark, edited = get(session, bookmark_id), False
    for name, value in clean_fields(fields).items():
        if name in EDITABLE and value is not None:
            #: Said in the log, so a sync knows which of two edits is the later. Opening a link is no edit; marking it unread is.
            edited = edited or ((name != "is_read" or not value) and value != getattr(bookmark, name))
            if name == "url" and value != bookmark.url:
                # What was fetched belongs to the old address: a kept icon here was the "saved a website but the
                # icon didn't change" bug. The next fetch (at save, or Refresh) fills it from the new page.
                forget_fetch(bookmark)
            setattr(bookmark, name, value)
    if edited:
        log_action(session, "edited", "bookmark", bookmark.id, (bookmark.title or bookmark.url)[:200])
    return bookmark


def opened(session: Session, bookmark_id: int) -> Bookmark:
    """Opened from the app: read, and when. No edit, so nothing is logged and a sync does not carry it."""
    bookmark = get(session, bookmark_id)
    bookmark.is_read, bookmark.opened_at = True, stamp()
    return bookmark


def excerpt_of(text: str) -> str:
    """The first words of a page's text, markdown marks dropped, for the card's two lines."""
    plain = re.sub(r"[#>*_`\[\]]|\(https?://[^\s)]*(?: \"[^\"\n]*\")?\)?", " ", text or "")
    return " ".join(plain.split())[:MAX_EXCERPT]


def clean_facts(facts: object) -> str:
    """What a page said of itself, as the row keeps it: the names the app knows, in words of a sane length."""
    said = facts if isinstance(facts, dict) else {}
    kept = {k: " ".join(str(said[k]).split())[:MAX_FACT] for k in webclip.FACTS if said.get(k)}
    return json.dumps(kept, ensure_ascii=False) if kept else ""


def facts_of(bookmark: Bookmark) -> dict:
    return json_dict(bookmark.facts)


def apply_fetch(bookmark: Bookmark, *, title: str, excerpt: str, text: str, favicon: str, picture: str = "", facts: dict | None = None) -> None:
    """Keep what a fetch found. The title is only filled in when the link has none (a name the person
    typed is theirs); the icon, picture, excerpt, text and facts always replace the old ones, so a changed site shows."""
    if title and not bookmark.title:
        bookmark.title = title.strip()[:200]
    bookmark.excerpt = " ".join(excerpt.split())[:MAX_EXCERPT]
    bookmark.page_text = text.strip()[:MAX_PAGE_TEXT]
    bookmark.favicon = favicon if len(favicon) <= MAX_FAVICON else ""
    bookmark.picture = picture
    bookmark.facts = clean_facts(facts)


def forget_fetch(bookmark: Bookmark) -> None:
    """Everything a fetch kept, gone; the link's own fields stay."""
    bookmark.favicon = bookmark.excerpt = bookmark.page_text = bookmark.picture = bookmark.facts = ""


def delete(session: Session, bookmark_id: int) -> None:
    """To the recycle bin, still attached to its notes and documents: restored, it is back on them."""
    bookmark = get(session, bookmark_id)
    bookmark.deleted_at = utcnow()
    log_action(session, "deleted", "bookmark", bookmark.id)
    session.flush()


def restore(session: Session, bookmark: Bookmark) -> None:
    bookmark.deleted_at = None
    log_action(session, "restored", "bookmark", bookmark.id)
    session.flush()


content.BOOKMARKS.own_restore = restore


def purge(session: Session, bookmark: Bookmark) -> None:
    """A binned saved link for good, and the two join tables that attach it.

    `EntryBookmark` and `DocumentBookmark` hold real foreign keys with no
    cascade, and `PRAGMA foreign_keys=ON` is set, so a bookmark attached to a
    note or a document could not be deleted at all: the delete raised
    `FOREIGN KEY constraint failed`, answered 500, and the link stayed in the
    list. The join row goes, not the thing at the other end of it: a note does
    not disappear because a link saved on it did.
    """
    if bookmark.deleted_at is None:
        raise Conflict("Only a bookmark in the bin can be deleted for good.")
    log_action(session, "purged", "bookmark", bookmark.id)
    manager_purge.empty_events(session, ("bookmark",), [bookmark.id])
    map_refs.let_go(session, "link", {bookmark.id: bookmark.title or bookmark.url})
    session.execute(sa_delete(EntryBookmark).where(EntryBookmark.bookmark_id == bookmark.id))
    session.execute(sa_delete(DocumentBookmark).where(DocumentBookmark.bookmark_id == bookmark.id))
    session.delete(bookmark)
    session.flush()


def attached_to_entry(session: Session, entry_id: int) -> list[Bookmark]:
    """A note's References, in the order they were attached."""
    return list(session.scalars(
        select(Bookmark)
        .join(EntryBookmark, EntryBookmark.bookmark_id == Bookmark.id)
        .where(EntryBookmark.entry_id == entry_id)
        .order_by(EntryBookmark.created_at)
    ))


def attach_to_entry(
    session: Session, entry_id: int, bookmark_id: int, *, created_at: datetime | None = None
) -> bool:
    """Attach once (True when a row was added); `created_at` puts an undone
    detach back in its place in the list."""
    get(session, bookmark_id)
    if _entry_join(session, entry_id, bookmark_id) is not None:
        return False
    row = EntryBookmark(entry_id=entry_id, bookmark_id=bookmark_id)
    if created_at is not None:
        row.created_at = created_at.replace(tzinfo=None)
    session.add(row)
    session.flush()
    return True


def detach_from_entry(session: Session, entry_id: int, bookmark_id: int) -> datetime | None:
    """Detach, answering when it was attached (None if it was not), so Undo
    puts it back in its place."""
    row = _entry_join(session, entry_id, bookmark_id)
    attached = row.created_at if row is not None else None
    session.execute(sa_delete(EntryBookmark).where(
        EntryBookmark.entry_id == entry_id, EntryBookmark.bookmark_id == bookmark_id
    ))
    return attached


def _entry_join(session: Session, entry_id: int, bookmark_id: int) -> EntryBookmark | None:
    return session.scalar(select(EntryBookmark).where(
        EntryBookmark.entry_id == entry_id, EntryBookmark.bookmark_id == bookmark_id
    ).limit(1))


def attached_to_document(session: Session, document_id: int, *, by_title: bool = False) -> list[Bookmark]:
    """A document's bookmarks, in attach order (or by title, for Connections)."""
    order = Bookmark.title if by_title else DocumentBookmark.created_at
    return list(session.scalars(
        select(Bookmark)
        .join(DocumentBookmark, DocumentBookmark.bookmark_id == Bookmark.id)
        .where(DocumentBookmark.document_id == document_id)
        .order_by(order)
    ))


def attach_to_document(session: Session, document_id: int, bookmark_id: int) -> bool:
    """Attach once (True when a row was added)."""
    get(session, bookmark_id)
    already = session.scalar(select(DocumentBookmark.id).where(
        DocumentBookmark.document_id == document_id, DocumentBookmark.bookmark_id == bookmark_id
    ).limit(1))
    if already is not None:
        return False
    session.add(DocumentBookmark(document_id=document_id, bookmark_id=bookmark_id))
    session.flush()
    return True


def detach_from_document(session: Session, document_id: int, bookmark_id: int) -> None:
    session.execute(sa_delete(DocumentBookmark).where(
        DocumentBookmark.document_id == document_id, DocumentBookmark.bookmark_id == bookmark_id
    ))
