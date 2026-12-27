"""Bookmarks: saved links to somewhere outside the notebook, create, list,
update, delete. The routes read the request and shape the answer; every
query is `repo/bookmarks.py`'s (INBOX 1499). Nothing here needs the AI.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response

from tessellate.api import library_offers, paging
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.core import activity
from tessellate.core import deps, jobs, webclip, webimage
from tessellate.core.deps import get_session
from tessellate.entry import by_address, kept_bin
from tessellate.repo import bookmarks, bookmarks_html, bookmarks_named

router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])
#: What an `<img>` loads: under `/media`, whose gate takes the cookie such a load carries. As `/bookmarks/{id}/picture` each was a
#: silent 401 on a notebook with a password, so no saved picture or icon was ever seen there.
media_router = APIRouter(prefix="/media/bookmark", tags=["bookmarks"])


class BookmarkCreate(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    title: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=2000)
    group_name: str = Field(default="", max_length=120)
    tags: list[str] = Field(default_factory=list, max_length=40)
    #: Carried on create so an Undo of a delete can put a link back exactly as
    #: it was, pin and read state included.
    pinned: bool = False
    is_read: bool = False
    icon: str = Field(default="", max_length=80)
    color: str = Field(default="", max_length=20)
    #: Fetch the page's icon and text after the save. Only the app's own Save sends it (the person pressed
    #: it with the web on); an agent, the MCP server or a script saving a link never goes online by itself.
    fetch: bool = False


class BookmarkUpdate(BaseModel):
    url: str | None = Field(default=None, min_length=1, max_length=2000)
    title: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
    pinned: bool | None = None
    is_read: bool | None = None
    group_name: str | None = Field(default=None, max_length=120)
    tags: list[str] | None = Field(default=None, max_length=40)
    icon: str | None = Field(default=None, max_length=80)
    color: str | None = Field(default=None, max_length=20)
    #: As on create: a new address is fetched only when the app's own edit asks.
    fetch: bool = False


def _to_out(bookmark, duplicate_of: int | None = None) -> dict:
    out = {
        "id": bookmark.id,
        "url": bookmark.url,
        "title": bookmark.title,
        "note": bookmark.note,
        "pinned": bookmark.pinned,
        "is_read": bool(bookmark.is_read),
        "group_name": bookmark.group_name,
        "tags": bookmarks.tag_list(bookmark.tags),
        "icon": bookmark.icon or "",
        "color": bookmark.color or "",
        #: An address, not the bytes (PR 226 review): the list stays light and the icon is cached apart.
        "favicon": f"/media/bookmark/{bookmark.id}/icon" if bookmark.has_icon else "",
        "picture": f"/media/bookmark/{bookmark.id}/picture" if bookmark.has_picture else "",
        "excerpt": bookmark.excerpt or "",
        "has_text": bool(bookmark.has_text),
        "facts": bookmarks.facts_of(bookmark),
        "opened_at": bookmark.opened_at.isoformat() if bookmark.opened_at else None,
        "created_at": bookmark.created_at.isoformat(),
    }
    if duplicate_of is not None:
        # Warn, don't block (asked for directly): re-saving a link you
        # already have is a normal thing to do by accident, not a mistake
        # worth refusing outright: so this still creates the row and just
        # tells the frontend which earlier bookmark shares its URL, for a
        # toast rather than a hard stop.
        out["duplicate_of"] = duplicate_of
    return out


#: One page of saved links. A notebook's bookmarks grow with use and nothing
#: ever trimmed this list, so the response grew with the table for ever.
BOOKMARKS_PAGE_SIZE = 200


@router.get("")
def list_bookmarks(
    response: Response,
    limit: int = Query(default=BOOKMARKS_PAGE_SIZE, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> list[dict]:
    """Pinned first, then newest first within each group, one page at a time."""
    offset = paging.start(cursor, offset)
    rows, total = bookmarks.page(session, limit=limit, offset=offset)
    response.headers["X-Total-Count"] = str(total)
    paging.finish(response, offset, limit, total)
    return [_to_out(b) for b in rows]


class BookmarksImport(BaseModel):
    #: The text of a browser's exported bookmarks file (Netscape format; every browser writes it).
    html: str = Field(min_length=1, max_length=bookmarks_html.MAX_CHARS)


@router.get("/export")
def export_bookmarks(session: Session = Depends(get_session)) -> Response:
    """Every bookmark as the bookmarks file a browser imports."""
    rows = [
        {"url": b.url, "title": b.title, "group_name": b.group_name, "tags": bookmarks.tag_list(b.tags), "created_at": b.created_at}
        for b in bookmarks.everything(session)
    ]
    return Response(
        content=bookmarks_html.render(rows),
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="tessellate-bookmarks.html"'},
    )


@router.get("/offers")
def bookmark_offers(session: Session = Depends(get_session)) -> dict:
    """Addresses the notes hold that are not bookmarks yet, a few; none from a private note, and nothing is fetched."""
    return {"offers": bookmarks_named.offers(session, library_offers.kept_back())}


@router.post("/offers/not-now")
def bookmark_offer_not_now(body: library_offers.NotNow) -> dict:
    """"Not now": this address is not offered again; `undo` offers it again."""
    return library_offers.keep_back(body)


class KnownUrls(BaseModel):
    #: The addresses on one page of notes; more than this and the rest keep their plain card.
    urls: list[Annotated[str, Field(max_length=2000)]] = Field(max_length=100)


@router.post("/known")
def known_bookmarks(body: KnownUrls, session: Session = Depends(get_session)) -> dict:
    """What the notebook already holds of these addresses, for a note's link cards. Nothing is fetched.

    A POST because addresses do not fit in one: it writes nothing."""
    return {"saved": {url: _to_out(b) for url, b in bookmarks.by_urls(session, body.urls).items()}}


@router.post("/import")
def import_bookmarks(body: BookmarksImport, session: Session = Depends(get_session)) -> dict:
    """Save the links of a browser's bookmarks file; ones already saved (by address) are skipped.

    The ids come back so the caller's Undo can take exactly these away.
    """
    with activity.track("import", "Importing bookmarks", stoppable=False):
        rows, skipped = bookmarks_html.parse(body.html)
        made, twins = bookmarks.import_rows(session, rows)
        session.commit()
    return {"added": len(made), "ids": [b.id for b in made], "duplicates": twins, "skipped": skipped, "found": len(rows)}


def _web_on() -> bool:
    return bool(deps.get_config().get_preference("web_search_enabled", False))


def _fetch(url: str) -> dict:
    """Fetch the page and return what to keep: its title, excerpt, text, icon and picture (raises `webclip.ClipRefused`)."""
    fetched = webclip.fetch_page(url)
    extracted = webclip.extract(fetched["html"], fetched["url"])
    text = extracted["markdown"]
    favicon = ""
    href = webclip.page_icon_href(fetched["html"], fetched["url"])
    if href:
        try:
            favicon = webclip.fetch_icon(href)
        except webclip.ClipRefused:
            favicon = ""
    offered = webclip.page_picture_href(fetched["html"], fetched["url"])
    picture = webimage.fetch_cover(offered) if offered else ""
    return {"title": extracted["title"], "excerpt": bookmarks.excerpt_of(text), "text": text, "favicon": favicon, "picture": picture, "facts": extracted["facts"]}


def _fetch_for(session: Session, bookmark) -> bool:
    """Fetch the link's page and keep what it found, unless its address changed meanwhile.

    The read transaction ends before the fetch (nothing is pending), so the row read after it is the
    current one: a fetch that took seconds never writes an old page's icon onto a link moved since.
    """
    url = bookmark.url
    session.commit()
    found = _fetch(url)
    session.refresh(bookmark)
    if bookmark.url != url:
        return False
    bookmarks.apply_fetch(bookmark, **found)
    session.commit()
    return True


def _refresh_after_save(bookmark_id: int) -> None:
    """Best effort, after the save has answered: a page that will not load leaves the link as it was.

    Runs on its own session (the request's is closed by now). Only when the web is on, so an offline
    notebook never makes a request it was not asked to."""
    session = deps.get_db().session()
    try:
        bookmark = bookmarks.find(session, bookmark_id)
        if bookmark is None or urlparse(bookmark.url).scheme not in ("http", "https"):
            return
        _fetch_for(session, bookmark)
    except Exception:  # noqa: BLE001 - a background refresh must never surface; the card keeps its glyph
        session.rollback()
    finally:
        session.close()


def _refresh_later(bookmark_id: int) -> None:
    #: On a listed jobs thread (the background registry), so the save answers at once and the icon follows.
    jobs.thread(f"bookmark-icon-{bookmark_id}", lambda: _refresh_after_save(bookmark_id))


@router.post("", status_code=201)
def create_bookmark(
    body: BookmarkCreate, session: Session = Depends(get_session)
) -> dict:
    fields = body.model_dump()
    fetch = fields.pop("fetch")
    bookmark, twin = bookmarks.create(session, **fields)
    session.commit()
    #: The answer is read before the background fetch starts, so it never races the fetch's own write.
    out = _to_out(bookmark, duplicate_of=twin)
    if fetch and twin is None and _web_on():
        _refresh_later(bookmark.id)
    return out


@router.get("/{bookmark_id}")
def get_bookmark(bookmark_id: int, session: Session = Depends(get_session)) -> dict:
    """One bookmark as it is kept now: a form that stood open compares with it before it saves."""
    return _to_out(bookmarks.get(session, bookmark_id))


@router.put("/{bookmark_id}")
def update_bookmark(
    bookmark_id: int, body: BookmarkUpdate, session: Session = Depends(get_session)
) -> dict:
    before = bookmarks.get(session, bookmark_id).url
    fields = body.model_dump()
    fetch = fields.pop("fetch")
    bookmark = bookmarks.update(session, bookmark_id, **fields)
    session.commit()
    out = _to_out(bookmark)
    if fetch and bookmark.url != before and _web_on():
        _refresh_later(bookmark.id)
    return out


MOVED = "The link's address changed while its page was being fetched, so nothing was kept. Fetch it again."
WEB_OFF = "Fetching a page needs the web, and the web is turned off. Allow it in Settings, Web search."


def _may_fetch(url: str) -> None:
    if not _web_on():
        raise HTTPException(status_code=403, detail=WEB_OFF)
    if urlparse(url).scheme not in ("http", "https"):
        raise HTTPException(status_code=400, detail="Only a web page can be fetched.")


class PreviewAsked(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    #: The words the note linked with: the name of a link saved by this press.
    title: str = Field(default="", max_length=200)


@router.post("/preview")
def preview_link(body: PreviewAsked, session: Session = Depends(get_session)) -> dict:
    """"Get preview" on a link card (L-general-5702): read the page once and keep its title and picture on its bookmark.

    The one shelf for what a page said, so a link already saved is filled in and another is saved by the press (`made`, for
    the caller's Undo). The page is read before anything is written: a refusal leaves the notebook as it was."""
    url = bookmarks.normalise_url(body.url)
    _may_fetch(url)
    session.commit()  # nothing pending: no read is held open for the seconds a page takes
    try:
        found = _fetch(url)
    except webclip.ClipRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    #: A page that names itself nothing comes back named by its site, which the card says already.
    named = found["title"] not in ("", urlparse(url).hostname)
    if not (named or found["picture"] or found["excerpt"]):
        raise HTTPException(status_code=422, detail="That page offers no title, words or picture, so there is no preview to keep.")
    bookmark = bookmarks.by_urls(session, [url]).get(url)
    made = bookmark is None
    if made:
        bookmark, _twin = bookmarks.create(session, url=url, title=body.title)
    bookmarks.apply_fetch(bookmark, **found)
    session.commit()
    return {"bookmark": _to_out(bookmark), "made": made}


@router.delete("/{bookmark_id}/preview")
def forget_preview(bookmark_id: int, session: Session = Depends(get_session)) -> dict:
    """What the page gave goes (icon, picture, excerpt, text, facts); the link and its name stay. `kept` is what went, for the Undo."""
    bookmark = bookmarks.get(session, bookmark_id)
    kept = {"favicon": bookmark.favicon or "", "picture": bookmark.picture or "", "excerpt": bookmark.excerpt or "", "text": bookmark.page_text or "", "facts": bookmarks.facts_of(bookmark)}
    bookmarks.forget_fetch(bookmark)
    session.commit()
    return {"bookmark": _to_out(bookmark), "kept": kept}


#: An image as `_fetch` keeps one, and nothing else: no address, no page.
_KEPT_IMAGE = r"^(?:data:image/[a-z0-9.+-]+;base64,[A-Za-z0-9+/=]+)?$"


class PreviewKept(BaseModel):
    favicon: str = Field(default="", max_length=bookmarks.MAX_FAVICON, pattern=_KEPT_IMAGE)
    picture: str = Field(default="", max_length=webimage.COVER_MAX_CHARS, pattern=_KEPT_IMAGE)
    excerpt: str = Field(default="", max_length=bookmarks.MAX_EXCERPT)
    text: str = Field(default="", max_length=bookmarks.MAX_PAGE_TEXT)
    facts: dict[str, str] = Field(default_factory=dict, max_length=len(webclip.FACTS))


@router.put("/{bookmark_id}/preview")
def put_preview_back(bookmark_id: int, body: PreviewKept, session: Session = Depends(get_session)) -> dict:
    """The Undo of Remove preview: what `forget_preview` handed out, put back. The web is not asked again."""
    bookmark = bookmarks.get(session, bookmark_id)
    bookmarks.apply_fetch(bookmark, title="", **body.model_dump())
    session.commit()
    return _to_out(bookmark)


@router.post("/{bookmark_id}/refresh")
def refresh_bookmark(bookmark_id: int, session: Session = Depends(get_session)) -> dict:
    """Fetch the page again and keep its icon, a short excerpt and its text (the link card, L3).

    The only thing here that goes online, so it asks the same switch the clipper does
    (`web_search_enabled`); with the web off nothing is requested and the card keeps the glyph of its kind.
    A page that will not answer leaves the link as it was and says why.
    """
    bookmark = bookmarks.get(session, bookmark_id)
    _may_fetch(bookmark.url)
    try:
        kept = _fetch_for(session, bookmark)
    except webclip.ClipRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    if not kept:
        raise HTTPException(status_code=409, detail=MOVED)
    return _to_out(bookmark)


@media_router.get("/{bookmark_id}/icon")
def bookmark_icon(
    bookmark_id: int, if_none_match: str | None = Header(default=None), session: Session = Depends(get_session)
) -> Response:
    """The site's icon the last fetch kept, as an image of its own (the list carries only this address)."""
    return _kept_image(bookmarks.get(session, bookmark_id).favicon, if_none_match)


@media_router.get("/{bookmark_id}/picture")
def bookmark_picture(
    bookmark_id: int, if_none_match: str | None = Header(default=None), session: Session = Depends(get_session)
) -> Response:
    """The picture the page offered at the last fetch, as the icon is served."""
    return _kept_image(bookmarks.get(session, bookmark_id).picture, if_none_match)


def _kept_image(data: str | None, if_none_match: str | None) -> Response:
    """A kept `data:` address as an image.

    An ETag over the bytes, so a card asks again cheaply and a changed icon shows; `nosniff` and a
    CSP that runs nothing, since an SVG opened from here would otherwise be a page of this origin.
    """
    head, _, payload = (data or "").partition(",")
    kind = head.removeprefix("data:").removesuffix(";base64")
    try:
        body = base64.b64decode(payload, validate=True) if head.endswith(";base64") else b""
    except (binascii.Error, ValueError):
        body = b""
    if not body or not kind.startswith("image/"):
        raise HTTPException(status_code=404, detail="This link has no such image.")
    etag = '"' + hashlib.sha256(body).hexdigest()[:16] + '"'
    headers = {
        "ETag": etag,
        "Cache-Control": "private, max-age=3600, must-revalidate",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
    }
    if if_none_match == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type=kind, headers=headers)


@router.get("/{bookmark_id}/text")
def bookmark_text(bookmark_id: int, session: Session = Depends(get_session)) -> dict:
    """The page text the last fetch kept, apart from the list so a long shelf stays light."""
    return {"text": bookmarks.get(session, bookmark_id).page_text or ""}


@router.post("/{bookmark_id}/opened")
def open_bookmark(bookmark_id: int, session: Session = Depends(get_session)) -> dict:
    """The app opened the link: it is read, and its page says when."""
    bookmark = bookmarks.opened(session, bookmark_id)
    session.commit()
    return _to_out(bookmark)


@router.get("/{bookmark_id}/named-in")
def bookmark_named_in(bookmark_id: int, session: Session = Depends(get_session)) -> dict:
    """What in the notebook names this link or points at the bookmark: `{items: [{kind, id, title, at}]}`."""
    named = bookmarks_named.naming(session, bookmarks.get(session, bookmark_id))
    return {"items": by_address.added(session, "bookmark", bookmark_id, named)}


@router.delete("/{bookmark_id}")
def delete_bookmark(bookmark_id: int, session: Session = Depends(get_session)) -> dict:
    """To the recycle bin, still attached to its notes and documents."""
    bookmarks.delete(session, bookmark_id)
    session.commit()
    return {"deleted": True}


@router.delete("/{bookmark_id}/purge")
def purge_bookmark(bookmark_id: int, session: Session = Depends(get_session)) -> dict:
    """For good; only one in the bin."""
    return kept_bin.purge_by_id(session, "bookmark", bookmark_id)
