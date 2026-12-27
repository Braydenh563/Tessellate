"""`POST /links/clip`: keep a web page as a note (WORLD_CLASS_PLAN D9).

The fetch, the address checks and the extraction are `core/webclip.py`; this
is the door, and the one rule that belongs at the door: **nothing goes online
unless the person has said the web may be used.** The clipper shares the web
reader's opt-in (`web_search_enabled`, Settings, Web search) rather than
having a switch of its own, because "may this app reach the web when I ask"
is one question, and two switches that answer it differently would be a
promise kept in one place and broken in the other.

The note goes through the same path as one typed into Capture
(`routes_entries.create_entry`), so it is filed, embedded and indexed like
any other, and a clipped page is found by search by its words.
"""

from __future__ import annotations

import io
from typing import Annotated
from urllib.parse import urlparse, urlunparse

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import entry_out, routes_entries, routes_files
from tessellate.entry.schemas import EntryCreate, EntryOut, EntryUpdate
from tessellate.core import deps, source_lookup, webclip, webimage
from tessellate.core.config import user_now
from tessellate.core.deps import get_session
from tessellate.entry import manager, properties as note_properties
from tessellate.repo import notes as notes_repo

router = APIRouter(prefix="/links", tags=["links"])

WEB_OFF = (
    "Clipping a page needs the web, and the web is turned off. Allow it in "
    "Settings, Web search, then clip the page again."
)


IMAGE_WEB_OFF = (
    "Fetching a picture needs the web, and the web is turned off. Allow it in "
    "Settings, Web search, then add the picture again."
)


def _note_text(extracted: dict, url: str) -> str:
    """The clip as a note: a `---` block of properties (source, site, author,
    published, clipped), then the heading, the source link and the page's text.
    The block is the same one the properties panel edits, so a clipped note
    can be found and sorted by who wrote it and when."""
    clipped = user_now(deps.get_config()).date().isoformat()
    props = webclip.note_properties(extracted, url, clipped)
    return note_properties.write(webclip.note_content(extracted, url), props)


SOURCE_WEB_OFF = (
    "Filling in a source needs the web, and the web is turned off. Allow it in "
    "Settings, Web search, then look it up again."
)


class ClipIn(BaseModel):
    url: str = Field(min_length=1, max_length=2000)


@router.get("/source")
def source(url: Annotated[str, Query(min_length=1, max_length=2000)]) -> dict:
    """Who wrote a page or a DOI's work, when and where, to fill in a citation. Nothing is kept here."""
    if not deps.get_config().get_preference("web_search_enabled", False):
        raise HTTPException(status_code=403, detail=SOURCE_WEB_OFF)
    try:
        return source_lookup.look_up(url)
    except webclip.ClipRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.post("/clip", response_model=EntryOut, status_code=201)
def clip(body: ClipIn, session: Session = Depends(get_session)) -> EntryOut:
    if not deps.get_config().get_preference("web_search_enabled", False):
        raise HTTPException(status_code=403, detail=WEB_OFF)
    try:
        fetched = webclip.fetch_page(body.url)
    except webclip.ClipRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    url = fetched["url"]
    extracted = webclip.extract(fetched["html"], url)
    note = routes_entries.create_entry(
        EntryCreate(
            content=_note_text(extracted, url),
            source_url=url,
            source_title=extracted["title"],
            defer_filing=True,
        ),
        session,
    )
    manager.log_action(session, "web_clipped", "entry", note.id, detail=url[:120])
    session.commit()
    return note


class ImageIn(BaseModel):
    url: str = Field(min_length=1, max_length=2000)


@router.post("/image", status_code=201)
def fetch_topic_image(body: ImageIn, session: Session = Depends(get_session)) -> dict:
    """A picture from a link for a map topic (MINDMAP gap 8): fetched through
    the clipper's checked hops, behind the same web opt-in, then stored by the
    one upload path as a board-only picture. Returns `/media/upload`'s answer."""
    if not deps.get_config().get_preference("web_search_enabled", False):
        raise HTTPException(status_code=403, detail=IMAGE_WEB_OFF)
    try:
        got = webimage.fetch_image(body.url)
    except webclip.ClipRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    upload = UploadFile(file=io.BytesIO(got["body"]), filename=f"link{got['suffix']}")
    return routes_files.upload_media(upload, direct=False, board=True, session=session)


# --- the page the browser sends (row 24, fully local) ------------------------
#
# The bookmarklet in Settings, Import & export opens `clip.html` beside the
# page being read and hands it that page: its address, its title, its HTML as
# the browser has it (pages behind a sign-in the person can see included),
# and any text they had selected. Nothing is fetched, so the web switch above
# does not apply: the page is already on this computer.
#
# The text is somebody else's. It is stored with its `source_url`, which is
# what `manager.came_from_outside` reads, so the agent treats a turn that
# reads it as tainted and the prompt fences it as a note from outside.

CLIP_PAGE_MAX_SELECTION = 200_000
NOT_A_PAGE = "Only a web page's address (http or https) can be clipped."


class ClipPageIn(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    title: str = Field(default="", max_length=1000)
    html: str = Field(default="", max_length=webclip.CLIP_MAX_BYTES)
    selection: str = Field(default="", max_length=CLIP_PAGE_MAX_SELECTION)


class ClipPageOut(BaseModel):
    entry: EntryOut
    #: The page was clipped before: this is the note it made then.
    existing: bool
    #: A repeat clip's new selection was added to that note (L-world-class-942),
    #: and `before` is the note as it was, the way back for the window's Undo.
    highlighted: bool = False
    before: str | None = None


def _page_address(raw: str) -> str:
    url = webclip.clean_url(raw)
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=400, detail=NOT_A_PAGE)
    # The fragment names a place on the page, not a different page.
    return urlunparse(parsed._replace(fragment=""))


def _plain_title(raw: str, url: str) -> str:
    return " ".join(raw.split())[:300] or urlparse(url).hostname or "Clipped page"


def _flat(text: str) -> str:
    return " ".join(text.replace("\n>", "\n").split())


def _highlight(session: Session, note, selection: str, response: Response) -> ClipPageOut:  # noqa: ANN001
    """A page clipped again: a new selection goes under its note as a dated
    highlight, the way Readwise and the Evernote clipper keep each passage; one
    already there, or a repeat with nothing selected, changes nothing."""
    before = note.content or ""
    if not selection or _flat(selection) in _flat(before):
        return ClipPageOut(entry=entry_out.to_out(session, note), existing=True)
    day = user_now(deps.get_config()).date().isoformat()
    quote = "\n".join(f"> {line}" if line.strip() else ">" for line in selection.splitlines())
    content = f"{before.rstrip()}\n\n### Highlight, {day}\n\n{quote}\n"
    entry = routes_entries.update_entry(note.id, EntryUpdate(content=content), response, session, if_match=None)
    manager.log_action(session, "web_clipped", "entry", note.id, detail="a highlight added to the clipped page")
    session.commit()
    return ClipPageOut(entry=entry, existing=True, highlighted=True, before=before)


@router.post("/clip-page", response_model=ClipPageOut, status_code=201)
def clip_page(body: ClipPageIn, response: Response, session: Session = Depends(get_session)) -> ClipPageOut:
    url = _page_address(body.url)
    already = notes_repo.by_source_url(session, url)
    selection = body.selection.strip()
    if already is not None:
        response.status_code = 200
        return _highlight(session, already, selection, response)
    if selection:
        extracted = {
            "title": _plain_title(body.title, url),
            "markdown": selection,
            "words": len(selection.split()),
            "facts": webclip.page_facts(body.html) if body.html.strip() else {},
        }
    elif body.html.strip():
        extracted = webclip.extract(body.html, url)
    else:
        #: Nothing sent but the address: a bookmarklet fired on a blank page
        #: filled the notebook with hollow notes (audit 1030 Y12).
        raise HTTPException(status_code=422, detail="This page sent no text to clip. Reload it and clip again.")
    note = routes_entries.create_entry(
        EntryCreate(
            content=_note_text(extracted, url),
            source_url=url,
            source_title=extracted["title"],
            defer_filing=True,
        ),
        session,
    )
    manager.log_action(session, "web_clipped", "entry", note.id, detail=f"from the browser: {url[:100]}")
    session.commit()
    return ClipPageOut(entry=note, existing=False)
