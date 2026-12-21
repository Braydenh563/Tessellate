"""The things in a notebook that are not notes, read without a model
(L-chat-384, 385): boards, mind maps, documents and diagrams, files, images
and recordings, found by title and content and counted.

"Find the Signup flow diagram", "find the picture of a sunset", "search my
boards for roadmap card": the rest of the question goes to Find anything's own
engine (`search/engine.search`, keyword path), narrowed to the kind named,
and each hit comes back with an Open button (reply-kit.js `replyOpenPanel`).
"What files have I uploaded", "how many images do I have", "how many boards
did I make this month": the things of that kind, counted and named.

`events` is the early hook (`api/chat_extra._early_events`): the edit history
(`composer_history`), then these, then the advice and the Guide readers.
"""

from __future__ import annotations

import logging
import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import activity, composer_items, composer_records

log = logging.getLogger(__name__)

#: (kind said, the words, the index kinds searched)
_NOUNS = (
    ("graph_view", r"(?:saved |graph )views?|saved graph views?", ()),
    ("diagram", r"diagrams?|flowcharts?|flow charts?", ("diagram", "document")),
    #: A code file is a document of a code type (L-documents-165); "code" alone is a note's word ("the door code").
    ("code", r"code files?|source files?|scripts?", ("code",)),
    ("document", r"documents?|docs?", ("document", "diagram", "code")),
    ("board", r"(?:white)?boards?|canvas(?:es)?", ("board",)),
    ("map", r"mind ?maps?|mindmaps?|maps?", ("map",)),
    ("image", r"pictures?|images?|photos?|photographs?|screenshots?|pics?", ("image",)),
    ("file", r"files?|pdfs?|spreadsheets?|attachments?|uploads?", ("file", "image")),
    ("recording", r"recordings?|voice memos?|voice notes?", ("recording",)),
)
_NOUN = {kind: re.compile(rf"\b(?:{words})\b", re.I) for kind, words, _ in _NOUNS}
_SEARCHED = {kind: kinds for kind, _, kinds in _NOUNS}
_WORD = {"code": "code file", "diagram": "diagram", "document": "document", "board": "board", "map": "mind map", "image": "image", "file": "file", "recording": "recording", "note": "note", "graph_view": "graph view"}

_FIND = re.compile(
    r"^(?:(?:can|could|would) you |please |pls )*(?:find|search(?: for| through)?|look (?:for|up)|show me|where(?:'s| is| are)|"
    r"locate|pull up|dig up|bring up|get me|fetch)\b\s*(?P<rest>.*)$",
    re.I,
)
#: "the board with the arrows for the launch": a kind named and what it holds, with no verb, is a find (L-chat-464).
#: Only "the" names one thing: "my documents about the harbor" asks for the list (L-chat-223).
_BARE = re.compile(r"^the (?P<rest>(?P<noun>[\w ]{2,24}?) (?:about|with|of|for|on|from|showing) .+)$", re.I)
#: "search my boards for roadmap card": the kind first, then the words.
_SEARCH_IN = re.compile(r"^(?:search|look through|look in|check) (?:my |the |all my |all the )?(?P<kind>[\w ]+?) (?:for|about) (?P<rest>.+)$", re.I)
#: The frame's own words, never searched for.
_STOP = frozenset(
    "the a an my me i i've of about with in it its from for that this those these on called named titled which "
    "mentions mention mentioning containing contains has have had any some all one ones where is are was there "
    "please thing things stuff saved uploaded added made".split()
)


def _is_code(file_type: str | None) -> bool:
    from tessellate.core import filetypes

    return filetypes.is_code(file_type)


def _kind_said(text: str) -> str | None:
    """The kind the question names; a diagram before a document, a picture before a file."""
    return next((kind for kind, _, _ in _NOUNS if _NOUN[kind].search(text)), None)


def _query(rest: str, kind: str | None) -> str:
    if kind:
        rest = _NOUN[kind].sub(" ", rest)
    rest = re.sub(r"\bpdfs?\b", " ", rest, flags=re.I)
    return " ".join(w for w in re.findall(r"[\w'-]+", rest.lower()) if w not in _STOP)


def _hit_kind(session: Session, hit) -> str:  # noqa: ANN001
    """The kind a hit is said as: a document that is a diagram, an upload that is a picture."""
    from tessellate.core.database import Attachment, Document

    if hit.kind == "document":
        doc = session.get(Document, hit.ref_id)
        return "diagram" if doc is not None and (doc.file_type or "") == "mmd" else "code" if doc is not None and _is_code(doc.file_type) else "document"
    if hit.kind == "file":
        if hit.source == "media":
            return "image"
        att = session.get(Attachment, hit.ref_id)
        return "image" if att is not None and (att.mime or "").startswith("image/") else "file"
    return hit.kind


def _wanted(said: str | None, found: str) -> bool:
    if said in (None, found):
        return True
    #: "the pdf contract" is a file; a document asked for may be a diagram, and a picture is a file too.
    return (said, found) in {("document", "diagram"), ("document", "code"), ("file", "image")}


def _say_list(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _name(kind: str, ident: int, title: str) -> str:
    """The thing as a link the peek previews (lane P); a saved graph view has no address and stays bold."""
    return activity._link("document" if kind in ("diagram", "code") else kind, ident, title)


def _card(kind: str, ident: int, title: str) -> dict:
    """The Open button's item: a diagram or a code file opens as the document it is."""
    return {"kind": "document" if kind in ("diagram", "code") else kind, "id": ident, "title": title}


_FIND_SHOWN = 5


def _panel(items: list[dict]) -> dict:
    """The Open buttons (reply-kit.js `replyOpenPanel`), the open act's panel (`ai/open_acts.panel`) with no verb read."""
    return {"type": "panel", "panel": "open_items", "items": items}


def _find_asked(text: str, inside: re.Match | None) -> re.Match | None:
    """The find frame the text matches. "list my documents by number of words, highest to lowest" is a sort of the
    kind, the records reader's, not a find (L-chat-1604)."""
    asked = _FIND.match(text) or _bare(text) or _shown(text)
    if asked and not inside and composer_records._SORT.search(text) and _kind_said(asked.group("rest")):
        return None
    return asked


def _asked(text: str, today: date, titled: bool = False) -> tuple[str | None, str] | None:
    """(the kind named, the words to search) of a find question, or None when it is not one. `titled`: the
    question names a kind and a title ("find the document Test Document"), which the open act answers with its
    own "I found no document called" line (`api/chat_extra`, which reads it with `open_acts`)."""
    inside = _SEARCH_IN.match(text)
    asked = _find_asked(text, inside)
    if not (inside or asked) or len(text) > 160 or activity._window(text, today) or _HELD.search(text):
        return None
    if titled:
        return None
    if inside:
        said = _kind_said(inside.group("kind"))
        return (said, inside.group("rest")) if said else None
    rest = asked.group("rest")
    said = _kind_said(rest)
    if said is None and re.search(r"\bnotes?\b", rest, re.I):
        return None
    return said, rest


#: "The key points of the document I have open", "this board": the one open or attached, its readers', never a find
#: over the kind's titles for "key points open" (tests/test_starter_acts_tabs.py).
_HELD = re.compile(r"\b(?:i have|i've got|i'm in|i am in|that's|that is|currently) open\b|\b(?:this|the open|the attached|my open) "
                   r"(?:document|doc|board|whiteboard|mind ?map|diagram)\b", re.I)
_SHOW = re.compile(r"^(?:(?:can|could) you |please )*(?:show|list|give me|get) (?P<rest>(?:my|the|all my|all the) .+)$", re.I)


def _shown(text: str) -> re.Match | None:
    """"Show my images about garden": a bare show is a find only when it names a kind."""
    found = _SHOW.match(text)
    return found if found and _kind_said(found.group("rest")) else None


def _bare(text: str) -> re.Match | None:
    """A kind and what it holds said with no verb: the noun is only a kind ("the photo", not "the photo album trip")."""
    found = _BARE.match(text)
    said = _kind_said(found.group("noun")) if found else None
    return found if said and said != "graph_view" and _NOUN[said].fullmatch(found.group("noun").strip()) else None


def _searched(session: Session, query: str, said: str | None, meaning: bool = False) -> list | None:
    """Find anything's hits for the words, or None when the question is the notes' (no kind named and a note
    among the first hits) or the search failed. `meaning` adds the related words and the model's meaning."""
    from tessellate.search import engine

    try:
        hits = engine.search(session, query, kinds=list(_SEARCHED[said]) if said else None, limit=12, hybrid=meaning)
    except Exception:  # noqa: BLE001  # the search's own failure leaves the question to the older readers
        log.debug("find-anything search failed; the older readers answer", exc_info=True)
        return None
    #: A past chat that said the words is not a thing found (Ask's own turn is indexed before Chat asks the same).
    hits = [h for h in hits if h.kind != "chat"]
    if not said and (not hits or any(h.kind in ("note", "reminder", "bookmark") for h in hits[:3])):
        return None
    return hits


def _matching(session: Session, hits: list, said: str | None) -> list[tuple[str, object]]:
    """(kind, hit) for each hit of the kind asked; a diagram asked with only plain documents matching says them."""
    kinds = [(_hit_kind(session, hit), hit) for hit in hits if hit.kind not in ("chat", "reminder", "bookmark", "note", "goal") and hit.source != "snippets"]
    found = [(kind, hit) for kind, hit in kinds if _wanted(said, kind)]
    if not found and said == "diagram":
        found = [(_hit_kind(session, h), h) for h in hits if h.kind == "document"]
    return found


def _address(kind: str, hit) -> str:  # noqa: ANN001
    """A picture on a note is said as an image but addressed as the attachment it is (`#/library/file/N`)."""
    return "file" if kind == "image" and hit.source not in ("media", "media_images") else kind


def _found_said(found: list[tuple[str, object]]) -> str:
    shown = found[:_FIND_SHOWN]
    kinds_found = {k for k, _ in shown}
    one = next(iter(kinds_found)) if len(kinds_found) == 1 else ""
    names = [(_name(_address(k, h), h.ref_id, h.title) if one else f"the {_WORD[k]} {_name(_address(k, h), h.ref_id, h.title)}") for k, h in shown]
    if len(found) == 1:
        return f"I found one {_WORD[one]}: {names[0]}."
    noun = f"{_WORD[one]}s" if one else "things"
    lead = f"I found {activity._n(len(found))} {noun} that match: {_say_list(names)}."
    if len(found) > _FIND_SHOWN:
        lead += f" Find anything (Ctrl+P) lists the other {activity._n(len(found) - _FIND_SHOWN)}."
    return lead


#: "List my boards in a table", "the board with the most things on it": the records reader's table or measure of the
#: kind, never a find for the words "table" or "most" (L-chat-636).
_AS_TABLE = re.compile(r"\b(?:as|in|into) (?:a )?table\b|\bwith the (?:most|fewest|least|biggest|smallest|largest|highest|lowest)\b", re.I)


def find(session: Session, typed: str, today: date, titled: bool = False) -> list[dict] | None:
    """"Find the Signup flow diagram": the things of the kind named whose title or content holds the rest of the
    question, each with an Open button. With no kind named, only when no note matches (the notes' own readers
    answer those)."""
    text = " ".join(str(typed or "").replace("?", " ").split())
    if _AS_TABLE.search(text) or (asked := _asked(text, today, titled)) is None:
        return None
    said, rest = asked
    if not _SEARCH_IN.match(text) and (several := _several(session, rest, today)) is not None:
        return several
    query = _query(rest, said)
    if said == "graph_view":
        return _views(query)
    if not query:
        return None
    hits = _searched(session, query, said)
    if hits is None:
        return None
    found = _matching(session, hits, said)
    if not found and said:
        #: The words as typed found none of that kind: by meaning, "the photo of the purchase slip" is the till receipt (L-chat-464).
        found = _matching(session, _searched(session, query, said, meaning=True) or [], said)
    if not found:
        if not said:
            return None
        return [{"type": "answer", "delta": f"No {_WORD[said]} matches “{query}”. Find anything (Ctrl+P) searches every kind at once."}]
    return [{"type": "answer", "delta": _found_said(found)}, *_panels(session, [(k, h) for k, h in found[:_FIND_SHOWN]])]


def _src(session: Session, kind: str, hit) -> str:  # noqa: ANN001
    """The notebook's own address of a found picture or file (`/media/NAME` for an upload, `/files/ID` for an
    attachment), or "" when its row is gone."""
    from tessellate.core.database import Attachment, MediaUpload

    if hit.source in ("media", "media_images"):
        row = session.get(MediaUpload, hit.ref_id)
        return f"/media/{row.filename}" if row is not None and row.filename else ""
    return f"/files/{hit.ref_id}" if session.get(Attachment, hit.ref_id) is not None else ""


def _panels(session: Session, found: list[tuple[str, object]]) -> list[dict]:
    """The found things drawn: a picture or a file as the item card with its thumbnail or name (L-chat-655), the
    rest as Open buttons."""
    cards: list[dict] = []
    buttons: list[dict] = []
    for kind, hit in found:
        src = _src(session, kind, hit) if kind in ("image", "file") else ""
        if src:
            cards.append(composer_items.found_card(kind, hit.ref_id, hit.title, src))
        else:
            buttons.append(_card(_address(kind, hit), hit.ref_id, hit.title))
    return ([_panel(buttons)] if buttons else []) + ([composer_items.panel(cards)] if cards else [])


def _views(query: str) -> list[dict]:
    """Saved graph views by name (L-chat-422): the page mirrors the names, and the Open button applies the view
    from the browser's own copy."""
    from tessellate.ai.tools._common import graph_view_names

    words = query.split()
    names = [(n, name) for n, name in enumerate(graph_view_names()) if all(w in name.lower() for w in words)]
    if not names:
        return [{"type": "answer", "delta": f"No graph view is saved{f' as “{query}”' if query else ''}. Graph, Save this view, keeps one."}]
    noun = "graph view" if len(names) == 1 else "graph views"
    said = f"I found {activity._n(len(names))} {noun}: " + _say_list([f"**{name}**" for _, name in names[:_FIND_SHOWN]]) + "."
    return [{"type": "answer", "delta": said}, _panel([_card("graph_view", n, name) for n, name in names[:_FIND_SHOWN]])]


def _several(session: Session, rest: str, today: date) -> list[dict] | None:
    """"Find the diagram with confirm email and the board about Harbor": each part found on its own, the
    sentences said in turn and the Open buttons in one panel. Only when every part names a kind."""
    parts = re.split(r"\s+and (?:also )?(?=(?:the|my|a|an) )", rest, flags=re.I)
    if len(parts) < 2 or any(_kind_said(p) is None for p in parts):
        return None
    said: list[str] = []
    items: dict[str, list[dict]] = {"open_items": [], "items": []}
    for part in parts:
        found = find(session, f"find {part}", today) or []
        said += [e["delta"] for e in found if e.get("type") == "answer"]
        _gather(items, found)
    if not said:
        return None
    out: list[dict] = [{"type": "answer", "delta": " ".join(said)}]
    if items["open_items"]:
        out.append(_panel(items["open_items"]))
    if items["items"]:
        out.append(composer_items.panel(items["items"]))
    return out


def _gather(items: dict[str, list[dict]], events: list[dict]) -> None:
    """Each part's panels joined by kind: the Open buttons together, the item cards together."""
    for e in events:
        if e.get("type") == "panel" and e.get("panel") in items:
            items[e["panel"]] += [i for i in e.get("items", []) if i not in items[e["panel"]]]


# The inventory -------------------------------------------------------------


def _aware(at: datetime | None) -> datetime | None:
    return at.replace(tzinfo=timezone.utc) if at is not None and at.tzinfo is None else at


def _boards(session: Session, kind: str) -> list[dict]:
    from tessellate.core.database import Entry

    rows = session.scalars(select(Entry).where(Entry.is_board == True, Entry.is_deleted == False, Entry.is_private == False)).all()  # noqa: E712
    return [{"id": e.id, "title": activity._title_of(e.content), "made": e.created_at, "edited": e.updated_at} for e in rows if activity._entry_kind(e) == kind]


def _documents(session: Session, kind: str) -> list[dict]:
    from tessellate.core.database import Document

    #: A saved quiz or flashcard deck is a Document row too, shown under Quizzes and Flashcards (repo/study.py).
    return [{"id": d.id, "title": (d.title or "Untitled").strip(), "made": d.created_at, "edited": d.updated_at}
            for d in session.scalars(select(Document).where(Document.deleted_at.is_(None))).all()
            if '"study"' not in (d.properties or "") and (kind == "document" or (kind == "diagram" and (d.file_type or "") == "mmd") or (kind == "code" and _is_code(d.file_type)))]


def _images(session: Session, kind: str) -> list[dict]:
    from tessellate.core.database import MediaUpload
    from tessellate.search import index_kinds

    #: A picture by its stored file's extension, as the Library sorts them: a PDF upload is no image (L-chat-651).
    return [{"id": m.id, "title": m.original_name or m.filename, "made": m.created_at, "card": "image"}
            for m in session.scalars(select(MediaUpload)).all()
            if not getattr(m, "board_only", False) and index_kinds._media_is_image(m.filename)]  # noqa: SLF001


def _files(session: Session, kind: str) -> list[dict]:
    from tessellate.core.database import Attachment, Entry

    rows = session.execute(select(Attachment, Entry).join(Entry, Entry.id == Attachment.entry_id).where(Entry.is_private == False)).all()  # noqa: E712
    return [{"id": a.id, "title": a.filename, "made": a.created_at, "on": activity._title_of(e.content)}
            for a, e in rows if not (a.mime or "").startswith("image/")]


def _recordings(session: Session, kind: str) -> list[dict]:
    from tessellate.core.database import Recording

    return [{"id": r.id, "title": (r.title or "Untitled recording").strip(), "made": r.created_at}
            for r in session.scalars(select(Recording).where(Recording.deleted_at.is_(None))).all()]


_ROWS = {"board": _boards, "map": _boards, "document": _documents, "diagram": _documents, "code": _documents, "image": _images, "file": _files, "recording": _recordings}


def rows_of(session: Session, kind: str) -> list[dict]:
    """{id, title, made, on} for each thing of `kind`, newest first."""
    out = _ROWS[kind](session, kind) if kind in _ROWS else []
    out.sort(key=lambda r: _aware(r["made"]) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return out


_KIND_WORDS = r"(?P<kind>code files?|source files?|scripts?|(?:white)?boards?|mind ?maps?|maps?|files?|pdfs?|attachments?|uploads?|images?|pictures?|photos?|recordings?|voice (?:memos?|notes?)|diagrams?|documents?)"
_HAVE = r"(?:do i have|have i (?:got|made|uploaded|added|saved|created|recorded)|are there|did i (?:make|add|upload|save|create|record))"
_INVENTORY = tuple(
    re.compile(pattern + r"(?P<tail>(?: [\w' ]+)?)$", re.I)
    for pattern in (
        rf"^(?:what|which) (?:are )?(?:all )?(?:of )?(?:my |the )?{_KIND_WORDS}(?: {_HAVE})?(?P<more> and how many(?: (?:are there|do i have))?)?",
        #: "my files", "all my images": the kind alone (lane P).
        rf"^(?:all )?(?:of )?my {_KIND_WORDS}(?P<more>)",
        rf"^how many {_KIND_WORDS}(?: {_HAVE})?(?P<more> and (?:what are they|which (?:are they|ones)|list them|name them))?",
        rf"^(?:list|show(?: me)?|give me|name|find) (?:all )?(?:of )?(?:my |the )?{_KIND_WORDS}(?: (?:that )?i(?:'ve| have)? (?:made|uploaded|added|saved|created|recorded))?(?P<more>)",
        #: "files", "the images": the kind alone, typed bare (the owner, 2026-12-13: "files" quoted a note on a file dialogue).
        rf"^(?P<bare>)(?:all )?(?:the )?{_KIND_WORDS}(?P<more>)",
    )
)
#: The kinds whose listing is answered here; the rest have readers of their own (`activity.boards`, notebook_stats).
_LISTED_HERE = {"file", "image", "recording", "code", "diagram"}
#: "with the date of each", "and when did I make them", "and on what dates": each thing said with the day it was made.
_DATED = re.compile(
    r",? ?(?:(?:and|with) (?:the )?(?:dates?|days?|when)(?: (?:of|for) (?:each|them)(?: one)?)?|and (?:on )?(?:what|which) (?:dates?|days?)|"
    r"and when (?:did|were) (?:i )?(?:make|made|upload|uploaded|add|added|create|created|record|recorded|save|saved)(?: (?:them|each(?: one)?|it))?)$"
)
#: "how many boards, maps, documents and images do I have": several kinds counted in one line.
_COUNTS = re.compile(
    r"^how many ((?:[a-z ]+?, )*[a-z ]+?,? and [a-z ]+?)(?: (?:do i have|have i got|are there|in my notebook|in total))*$"
)
_INVENTORY_SHOWN = 12


def _inventory_match(text: str) -> re.Match | None:
    """The inventory pattern `text` matches; a bare kind only as the whole message ("files about tax" is a
    find, "photos from the trip" a note)."""
    m = next((found for pattern in _INVENTORY if (found := pattern.match(text))), None)
    return None if m is None or ("bare" in m.re.groupindex and (m.group("tail") or "").strip()) else m


def _asked_kind(text: str, today: date) -> tuple[str, tuple | None, bool, bool] | None:
    """(kind, the time window or None, dated, typed bare) of an inventory question, or None when it is not one."""
    if (m := _inventory_match(text)) is None:
        return None
    bare = "bare" in m.re.groupindex
    kind = _kind_said(m.group("kind"))
    tail = (m.group("tail") or "").strip()
    dated = bool(_DATED.search(tail))
    tail = _DATED.sub("", tail).strip()
    window = activity._window(tail, today) if tail else None
    #: Only a time may follow: "which documents did I edit between ..." asks for edits, the recap's (activity.py).
    if tail and (not window or re.sub(r"\b(?:in|from|during|over|since|so far)\b", " ", tail.replace(window[0].lower(), " ")).strip()):
        return None
    if kind not in _LISTED_HERE and not (window or m.group("more") or dated):
        return None
    return kind, window, dated, bare


def _in_window(rows: list[dict], window: tuple, today: date) -> tuple[list[dict], str]:
    phrase, span = window
    start, end = span[0], span[1]
    lo = datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc)
    hi = datetime.combine(min(end, today) + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    return [r for r in rows if r["made"] and lo <= _aware(r["made"]) < hi], " " + _window_phrase(phrase, start, end)


def _library_besides(session: Session, kind: str) -> str:
    """" Your library also holds one note, three documents and one board.": what a bare kind word leaves out, counted."""
    parts = []
    for other in ("note", "document", "board", "map", "image", "file", "recording"):
        if other == kind:
            continue
        n = _notes_count(session) if other == "note" else len(rows_of(session, other))
        if n:
            parts.append(f"{activity._n(n)} {_WORD[other]}{'s' if n != 1 else ''}")
    return f" Your library also holds {_say_list(parts)}." if parts else ""


def inventory(session: Session, typed: str, today: date) -> str | None:
    """"What files have I uploaded", "how many images do I have", "how many boards did I make this month",
    "what boards do I have and how many": the things of a kind, counted and named."""
    text = " ".join(str(typed or "").lower().replace("?", " ").replace(".", " ").split())
    if (several := counts(session, text)) is not None:
        return several
    if (asked := _asked_kind(text, today)) is None:
        return None
    kind, window, dated, bare = asked
    if bare:
        return _listing(session, kind, today, also_images=False) + _library_besides(session, kind)
    return _listing(session, kind, today, window, dated)


#: "my top 3 most used documents", "the last board I edited": a kind ranked by when it was edited (L-chat-673, L-chat-674).
_TOP = r"(?:(?:(?:top|first) )?(?P<n>\d+|one|two|three|four|five|ten) )?"
_RANKED = (
    re.compile(rf"^(?:(?:show|list|give|get) (?:me )?)?(?:my |the |all my )?{_TOP}(?:most (?:used|opened|edited|worked on)|(?:most )?(?:often|frequently) (?:used|opened|edited)) {_KIND_WORDS}$", re.I),
    re.compile(rf"^(?:what (?:was|is) |which (?:was|is) |show me |give me )?(?:my |the )?(?P<last>last|most recent(?:ly edited)?|(?:latest|newest)(?=.* i (?:edited|opened|changed|worked on|updated|used)$)) {_KIND_WORDS}(?: (?:that )?i (?:edited|opened|changed|worked on|updated|used))?$", re.I),
)
_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10}


def ranked(session: Session, typed: str, today: date) -> str | None:
    """"Top 3 most used documents": no usage record is kept, so the kind is ranked by when it was last edited, and the
    answer says so. "The last board I edited" is the last whiteboard, a newer mind map named beside it."""
    text = " ".join(str(typed or "").lower().replace("?", " ").replace(".", " ").split())
    m = next((found for pattern in _RANKED if (found := pattern.match(text))), None)
    kind = _kind_said(m.group("kind")) if m else None
    if kind not in ("document", "board", "map", "diagram", "code"):
        return None
    #: "My newest board" is the board made last, with its items (the kinds' records, L-chat-636); only "the latest board I edited" is read here.
    last = "last" in m.re.groupindex and m.group("last")
    rows = sorted(rows_of(session, kind), key=lambda r: _edited_at(r) or _EPOCH, reverse=True)
    word = _WORD[kind]
    if not rows:
        return f"You have no {word}s yet."
    if last:
        return _last_edited(session, kind, word, rows)
    n = m.group("n")
    count = int(n) if n and n.isdigit() else _NUMBER_WORDS.get(n or "", len(rows)) if n else len(rows)
    shown = rows[:max(count, 1)]
    names = "\n".join(f"- {_name(kind, r['id'], r['title'])}{_edited_on(r)}" for r in shown)
    return (f"The app keeps no usage record for {word}s yet, so these are your {len(shown)} most recently edited, last edited first:\n\n{names}")


_EPOCH = datetime.min.replace(tzinfo=timezone.utc)


def _edited_at(row: dict) -> datetime | None:
    return _aware(row.get("edited") or row["made"])


def _edited_on(row: dict) -> str:
    day = row.get("edited") or row["made"]
    return f" ({day.day} {day:%B})" if day else ""


def _last_edited(session: Session, kind: str, word: str, rows: list[dict]) -> str:
    top = rows[0]
    said = f"Your last {word} edited: {_name(kind, top['id'], top['title'])}{_edited_on(top)}."
    if kind == "board":
        newer = [r for r in rows_of(session, "map") if _edited_at(r) and _edited_at(r) > (_edited_at(top) or _EPOCH)]
        if newer:
            newest = max(newer, key=_edited_at)
            said += f" You edited the mind map {_name('map', newest['id'], newest['title'])} after it."
    return said


def _listing(session: Session, kind: str, today: date, window: tuple | None = None, dated: bool = False, also_images: bool = True) -> str:
    """The things of `kind`, counted and named with links, in a window when one was asked."""
    rows = rows_of(session, kind)
    word = _WORD[kind]
    when = ""
    if window:
        rows, when = _in_window(rows, window, today)
    if not rows:
        return f"You made no {word}s{when}." if window else f"You have no {word}s yet."
    names = [_name(kind, r["id"], r["title"]) + _beside(r, today, dated) for r in rows[:_INVENTORY_SHOWN]]
    count = f"one {word}" if len(rows) == 1 else f"{activity._n(len(rows))} {word}s"
    verb = {"file": "uploaded", "image": "added", "recording": "recorded"}.get(kind, "made")
    lead = f"You {verb} {count}{when}" if window else f"You have {count}"
    line = f"{lead}: {_say_list(names)}."
    if len(rows) > _INVENTORY_SHOWN:
        line += f" The Library lists the other {activity._n(len(rows) - _INVENTORY_SHOWN)}."
    if kind == "file" and not window and also_images and (pictures := len(rows_of(session, "image"))):
        line += f" You also have {activity._n(pictures)} image{'s' if pictures != 1 else ''}."
    return line


def _beside(row: dict, today: date, dated: bool) -> str:
    """" (9 November, on the note Harbor launch plan)": the day it was made, when asked, and the note it is on."""
    said = []
    if dated and row.get("made"):
        day = row["made"]
        said.append(f"{day.day} {day:%B}" + (f" {day.year}" if day.year != today.year else ""))
    if row.get("on"):
        said.append(f"on the note {row['on']}")
    return f" ({', '.join(said)})" if said else ""


def counts(session: Session, text: str) -> str | None:
    """"How many boards, maps, documents and images do I have": "You have two boards, two mind maps, four
    documents and two images." Every part must name a kind, or the question is someone else's."""
    m = _COUNTS.match(text)
    if not m:
        return None
    kinds: list[str] = []
    for part in re.split(r",? and |, ", m.group(1)):
        kind = _kind_said(part.strip()) if part.strip() else None
        if kind is None and re.fullmatch(r"notes?", part.strip()):
            kind = "note"
        if kind is None:
            return None
        if kind not in kinds:
            kinds.append(kind)
    if len(kinds) < 2:
        return None
    said = []
    for kind in kinds:
        n = _notes_count(session) if kind == "note" else len(rows_of(session, kind))
        said.append(f"{activity._n(n) if n else 'no'} {_WORD[kind]}{'' if n == 1 else 's'}")
    return f"You have {_say_list(said)}."


def _notes_count(session: Session) -> int:
    from sqlalchemy import func

    from tessellate.core.database import Entry

    return int(session.scalar(select(func.count(Entry.id)).where(
        Entry.is_deleted == False, Entry.is_board == False, Entry.is_private == False)) or 0)  # noqa: E712


def _window_phrase(phrase: str, start: date, end: date) -> str:
    from tessellate.ai import composer

    return composer.window_said(phrase, (start, end))


def besides_notes(session: Session) -> str:
    """"Besides notes, you have 2 boards, 2 mind maps, 4 documents, 2 files and 2 images.": the other kinds a
    "what's in my notebook" names (L-chat-384), or "" when there are none."""
    parts = []
    for kind in ("board", "map", "document", "file", "image", "recording"):
        n = len(rows_of(session, kind))
        if n:
            parts.append(f"{activity._n(n)} {_WORD[kind]}{'s' if n != 1 else ''}")
    return f"Besides notes, you have {_say_list(parts)}." if parts else ""


# A pick and a subject over every kind (lane P) --------------------------------

_ACTS = r"(?:delete|remove|archive|edit|rename|pin|unpin|move|merge|tag|add|write|create|make|append|share|export|draw)"
#: "a random board", "pick a random image for me": one thing of the kind, as /random picks a note.
_RANDOM = re.compile(rf"^(?!.*\b{_ACTS}\b)(?:[\w' ,]*\b)?(?:a|one|any) random {_KIND_WORDS}(?: (?:for me|please))?$", re.I)


def picked(session: Session, typed: str, now: datetime) -> str | None:
    """"A random board": one of the kind's things, picked by the clock, said as /random says a note."""
    text = " ".join(str(typed or "").lower().replace("?", " ").replace(".", " ").split())
    m = _RANDOM.match(text)
    kind = _kind_said(m.group("kind")) if m else None
    if kind is None or kind == "graph_view":
        return None
    rows = rows_of(session, kind)
    word = _WORD[kind]
    if not rows:
        return f"You have no {word}s yet."
    pick = rows[int(now.timestamp() * 1000) % len(rows)]
    lead = f"Here is one of your {len(rows)} {word}s, picked at random:" if len(rows) > 1 else f"You have one {word}, so it is the pick:"
    return f"{lead}\n\n- {_name(kind, pick['id'], pick['title'])}"


#: "surprise me": one thing from the notebook, not a question back (L-chat-708).
_SURPRISE = re.compile(r"^(?:(?:please|pls|can you|could you)\s+)*(?:surprise me|show me something random|pick something (?:for me|at random))\W*$", re.I)


def surprised(session: Session, typed: str, now: datetime) -> str | None:
    """"Surprise me": one note or document, picked as /random picks a note (by the clock, so a pinned clock
    pins the pick), never an answer from nothing: an empty notebook says so."""
    from tessellate.core.database import Entry

    if not _SURPRISE.match(" ".join(str(typed or "").split())):
        return None
    notes = session.scalars(select(Entry).where(Entry.is_board == False, Entry.is_deleted == False, Entry.is_private == False).order_by(Entry.id)).all()  # noqa: E712
    pool = [("note", e.id, activity._title_of(e.content)) for e in notes] + [("document", r["id"], r["title"]) for r in sorted(_documents(session, "document"), key=lambda r: r["id"])]
    if not pool:
        return "You have no notes or documents yet, so there is nothing to pick. Make a note with “note:” and your words."
    kind, ident, title = pool[int(now.timestamp() * 1000) % len(pool)]
    return f"Here is one of your {len(pool)} notes and documents, picked at random:\n\n- {_name(kind, ident, title)}"


#: "show me smth cool": one thing from the notebook, never a question back (L-chat-1649).
_SHOW_SOMETHING = re.compile(
    r"^(?:(?:please|pls|can you|could you)\s+)*(?:show|give|get|find|pick|tell) me (?:smth|something|somethin|sumthing)"
    r"(?: (?:cool|fun|nice|interesting|neat|new|different|good|awesome|special|random))?(?: for me| now| please)?\W*$", re.I)


def _show_pool(session: Session, notes: list, today: date) -> tuple[list, list[tuple[int, int]]]:
    """The notes written on this day in an earlier year, and the linked pairs of public notes."""
    from tessellate.core.database import EntryLink

    same_day = [e for e in notes if e.created_at and (e.created_at.month, e.created_at.day) == (today.month, today.day) and e.created_at.year < today.year]
    ids = {e.id for e in notes}
    pairs = [(a.source_entry_id, a.target_entry_id) for a in session.scalars(select(EntryLink).order_by(EntryLink.id)) if a.source_entry_id in ids and a.target_entry_id in ids]
    return same_day, pairs


def show_something(session: Session, typed: str, now: datetime) -> str | None:
    """One thing worth a look, by the clock among what the notebook has: a note written on this day in an
    earlier year, the oldest note (the forgotten one), two notes that are linked. An empty notebook says so."""
    from tessellate.core.database import Entry

    if not _SHOW_SOMETHING.match(" ".join(str(typed or "").split())):
        return None
    notes = session.scalars(select(Entry).where(Entry.is_board == False, Entry.is_deleted == False, Entry.is_private == False).order_by(Entry.created_at, Entry.id)).all()  # noqa: E712
    if not notes:
        return "You have no notes yet, so there is nothing to show. Make one with “note:” and your words."
    today = now.date()
    same_day, pairs = _show_pool(session, notes, today)
    angles = [name for name, have in (("day", same_day), ("old", notes), ("link", pairs)) if have]
    tick = int(now.timestamp() * 1000)
    angle = angles[tick % len(angles)]
    by_id = {e.id: e for e in notes}

    def named(e) -> str:
        return _name("note", e.id, activity._title_of(e.content))

    if angle == "day":
        e = same_day[tick % len(same_day)]
        years = today.year - e.created_at.year
        return f"On this day {years} year{'s' if years != 1 else ''} ago you wrote:\n\n- {named(e)}"
    if angle == "link":
        a, b = pairs[tick % len(pairs)]
        return f"Two of your notes are linked, and you may not have seen them together:\n\n- {named(by_id[a])}\n- {named(by_id[b])}"
    days = (today - notes[0].created_at.date()).days if notes[0].created_at else 0
    return f"Here is your oldest note, written {days} day{'s' if days != 1 else ''} ago:\n\n- {named(notes[0])}"


def not_a_list(typed: str) -> bool:
    """"A random board" (one picked) or "notes with a table" (a content filter, `composer_holding`): never the
    records list of the kind named."""
    from tessellate.ai import composer_holding

    return random_asked(typed) or composer_holding.asked(typed) is not None


def random_asked(typed: str) -> bool:
    """True for "a random board": the records reader leaves it to `picked` (it would list every board)."""
    return bool(_RANDOM.match(" ".join(str(typed or "").lower().replace("?", " ").replace(".", " ").split())))


#: "what do I have about garden", "everything about garden": every kind that holds the words.
_ABOUT = re.compile(
    r"^(?:(?:what|which things?|anything|what else) (?:do|did) i (?:have|got|keep|save|saved|make|made) (?:about|on)"
    r"|(?:show me |find |list )?(?:everything|anything|all) (?:i have |i've got )?(?:about|on)) (?P<rest>.+)$", re.I)
_ABOUT_ORDER = ("note", "board", "map", "document", "code", "diagram", "image", "file", "recording")
_ABOUT_SHOWN = 4


def about(session: Session, typed: str) -> str | None:
    """Every kind about the words, grouped: only when something besides notes holds them (the notes' own
    readers answer a subject only notes hold)."""
    text = " ".join(str(typed or "").replace("?", " ").split())
    m = _ABOUT.match(text)
    query = _query(m.group("rest"), None) if m else ""
    if not query:
        return None
    hits = _about_hits(session, query)
    if not hits:
        return None
    groups = _about_groups(session, hits)
    kinds = [k for k in _ABOUT_ORDER if k in groups]
    counted = [f"{activity._n(len(groups[k]))} {_WORD[k]}{'' if len(groups[k]) == 1 else 's'}" for k in kinds]
    lines = []
    for kind in kinds:
        names = [_name(_address(kind, h), h.ref_id, h.title) for h in groups[kind][:_ABOUT_SHOWN]]
        noun = (_WORD[kind] if len(groups[kind]) == 1 else f"{_WORD[kind]}s").capitalize()
        lines.append(f"- {noun}: {_say_list(names)}")
    return f"About “{query}” you have {_say_list(counted)}:\n\n" + "\n".join(lines)


def _about_hits(session: Session, query: str) -> list:
    """The hits the every-kind list names, or [] when only notes hold the words (the notes' own readers say those)."""
    hits = [h for h in _all_hits(session, query) if h.kind == "note" or _named_for(h, query)]
    return [] if all(h.kind == "note" for h in hits) else hits


def _named_for(hit, query: str) -> bool:
    """A board found by its cards' words is the board reader's, which quotes the cards ("Cards for the operating
    systems exam, from your board Revision board"); the list names a board titled for the subject (L-chat-652)."""
    if hit.kind != "board":
        return True
    title = str(hit.title or "").lower()
    return all(w in title for w in re.findall(r"[a-z0-9]+", query.lower()))


def _about_groups(session: Session, hits: list) -> dict[str, list]:
    groups: dict[str, list] = {}
    for hit in hits:
        kind = "note" if hit.kind == "note" else _hit_kind(session, hit)
        if kind in _ABOUT_ORDER and hit.source != "snippets":
            groups.setdefault(kind, []).append(hit)
    return groups


def _all_hits(session: Session, query: str) -> list:
    from tessellate.search import engine

    try:
        return [h for h in engine.search(session, query, limit=24, hybrid=False) if h.kind not in ("chat", "reminder", "bookmark")]
    except Exception:  # noqa: BLE001  # the search's own failure leaves the question to the notes' readers
        log.debug("every-kind search failed", exc_info=True)
        return []


def listed(session: Session, typed: str, now: datetime, titled: bool = False, *, finds: bool = True) -> list[dict] | None:
    """The kinds' own answers, the same with a model or none (decision 75): a count or list of a kind, a random
    pick, everything about a subject, a find."""
    from tessellate.ai import composer_holding

    #: "notes with a table": what the notes hold, before "documents" reads as the list of a kind (lane NT).
    if (holding := composer_holding.answer(session, typed)) is not None:
        return holding
    today = now.date()
    for said in (ranked(session, typed, today), inventory(session, typed, today), picked(session, typed, now), surprised(session, typed, now), show_something(session, typed, now), about(session, typed)):
        if said is not None:
            return [{"type": "answer", "delta": said}]
    return find(session, typed, today, titled) if finds else None


def events(session: Session, typed: str, now: datetime, titled: bool = False) -> list[dict] | None:
    """The early readers of the things that are not notes, and of edits, advice and the Guide, or None."""
    try:
        return _events(session, typed, now, titled)
    except Exception:  # noqa: BLE001  # a reader's failure leaves the question to the older readers
        log.exception("chat: the kinds reader failed")
        return None


def _events(session: Session, typed: str, now: datetime, titled: bool) -> list[dict] | None:
    from tessellate.ai import composer_advice, composer_guide, composer_history

    if (said := composer_history.answer(session, typed, now)) is not None:
        return [{"type": "answer", "delta": said}]
    #: "Show me my tables", "the checklist in <note>": the items inside notes, before the kinds' finds and counts.
    if (items := composer_items.answer(session, typed)) is not None:
        return items
    if (found := listed(session, typed, now, titled)) is not None:
        return found
    if (advised := composer_advice.answer(session, typed, now)) is not None:
        return [{"type": "answer", "delta": advised}]
    if (guided := composer_guide.answer(session, typed)) is not None:
        return [{"type": "answer", "delta": guided}]
    return None
