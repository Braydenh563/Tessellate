"""AI tool handlers for the Documents tab: list/get/create/delete.

Split out of `ai/tools.py`'s "documents, past chats, and skills" section
(ROADMAP.md §0/§4): this is the documents quarter of it; whiteboard and
skills/chat-history handlers live in their own modules alongside it.
"""

from __future__ import annotations

import functools
from collections.abc import Callable

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

import tessellate.ai.tools.windows as windows
from tessellate.ai import loose_match, mermaid_check
from tessellate.core import cjk
from tessellate.entry import manager
from tessellate.search import document_vectors

from ._common import (
    DEFAULT_LIST_LIMIT,
    DOCUMENT_CHARS,
    PREVIEW_CHARS,
    ToolError,
    ToolSpec,
    _clip,
    _keyword_context,
    _limit_arg,
    _page,
    mark_outside,
    mark_outside_documents,
)


def _text_filter(session: Session, term: str):  # noqa: ANN202
    """The phrase, or every word anywhere in any order ("signup flow" finds "flow for sign up"): per-word, as search_files reads a query.
    Words that match no document are read by meaning: "new users registering" is the Signup flow (L-chat-464)."""
    from tessellate.core.database import LIKE_ESCAPE, Document, like_escape

    like = f"%{like_escape(term)}%"
    phrase = Document.title.ilike(like, escape=LIKE_ESCAPE) | Document.content.ilike(like, escape=LIKE_ESCAPE)
    each = [Document.title.ilike(f"%{like_escape(w)}%", escape=LIKE_ESCAPE) | Document.content.ilike(f"%{like_escape(w)}%", escape=LIKE_ESCAPE) for w in term.split() if len(w) > 1]
    typed = phrase | and_(*each) if len(each) > 1 else phrase
    if session.scalar(select(func.count(Document.id)).where(typed)):
        return typed
    texts = session.execute(select(Document.id, Document.title, Document.content)).all()
    for test in loose_match.tests(term):
        if ids := [row.id for row in texts if test(f"{row.title} {row.content or ''}")]:
            return Document.id.in_(ids)
    if ids := document_vectors.near_words(session, term):
        return Document.id.in_(ids)
    return typed


def _window_filter(session: Session, args: dict):  # noqa: ANN202
    """The kind (diagram, code, deck, document) and the made-or-edited window, read once by `everything`, so this list and list_everything cannot disagree."""
    import tessellate.ai.tools.everything as everything
    from tessellate.core.database import Document

    since, until, kind = args.get("since"), args.get("until"), str(args.get("kind") or "").strip()
    wanted = {everything.kind_of(kind)} - {""} or {"document", "diagram", "code", "deck"}
    if not wanted <= {"document", "diagram", "code", "deck"}:
        raise ToolError("kind is document, diagram, code or deck; list_everything lists the other kinds.")
    ids = {i.id for i in everything.gather(session, wanted, since, until) if windows.inside([i.made, i.edited], since, until) or not (since or until)}
    return Document.id.in_(ids)


def _document_filters(session: Session, args: dict, term: str) -> list:
    """One list of filters, applied to both the page and the count, so the total can never describe a different set than the rows."""
    #: A saved quiz or flashcard deck is the Library's own kind, not a document (L-chat-691).
    import tessellate.ai.tools.everything as everything
    from tessellate.core.database import Document

    asked_for_decks = everything.kind_of(str(args.get("kind") or "").strip()) == "deck"
    filters = [] if asked_for_decks else [or_(Document.properties.is_(None), Document.properties.notlike('%"study"%'))]
    if term:
        filters.append(_text_filter(session, term))
    if args.get("since") or args.get("until") or str(args.get("kind") or "").strip():
        filters.append(_window_filter(session, args))
    return filters


def _list_documents(session: Session, args: dict) -> dict:
    from tessellate.core.database import Document

    limit = _limit_arg(args, default=DEFAULT_LIST_LIMIT)
    offset = max(0, int(args.get("offset") or 0))
    term = str(args.get("query") or "").strip()
    since, until = args.get("since"), args.get("until")
    filters = _document_filters(session, args, term)
    total = session.scalar(select(func.count(Document.id)).where(*filters)) or 0
    rows = list(
        session.scalars(
            select(Document)
            .where(*filters)
            .order_by(Document.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )
    )
    import tessellate.ai.tools.everything as everything

    mark_outside_documents(session, (d.id for d in rows))
    return {
        "documents": [
            {
                "id": d.id,
                "title": d.title,
                "words": cjk.prose_word_count(d.content),
                "made": everything.on(d.created_at),
                "updated_at": d.updated_at.isoformat(),
                #: **Around the match, not the start of the document.**
                #: Reported directly: "if the ai is searching for something,
                #: might keywords be flagged in certain pages... then it can
                #: use a tool or smth simpler to get the full text from
                #: those areas." This used to be `_clip(d.content,
                #: PREVIEW_CHARS)` regardless of `term`, so a search that
                #: correctly found a 40-page document because the word
                #: appeared on page 30 showed the model page one, which very
                #: likely does not mention it at all. `_keyword_context`
                #: falls back to the same head-of-document clip when there
                #: is no term (the plain "list everything" case), so this is
                #: strictly an improvement, never a behaviour change for a
                #: bare list.
                "preview": _keyword_context(d.content, term, length=PREVIEW_CHARS),
            }
            for d in rows
        ],
        "returned": len(rows),
        "total_matching": total,
        "offset": offset,
        "has_more": offset + len(rows) < total,
        "how_to_read_more": (
            "Previews only. Call get_document with an id to read one in full."
        ),
        "label": f"ph:books Listed documents{f' matching “{_clip(term, 30)}”' if term else ''}{f' ({windows.said(since, until)})' if since or until else ''}",
    }


def _best_snippets(text: str, query: str, stored: Callable | None = None) -> str | None:
    """The three paragraphs nearest the query, or None without a working embedding backend or a match."""
    # A long document blows out the model's context; when the agent
    # already knows what it's looking for, rank paragraph chunks by
    # similarity to the query and hand back only the best few instead
    # of a plain head-of-document truncation.
    from tessellate.ai.embeddings_pairs import cosine_similarity
    from tessellate.core import deps

    embeddings = deps.get_embeddings()
    #: The sections embedded in the background (L-chat-837): the query is then the one text to embed.
    if stored is not None and (spans := stored(embeddings, query)):
        return "\n\n...\n\n".join(text[start:end] for start, end in sorted(spans))
    chunks = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 20]
    if not chunks:
        return None
    q_vec = embeddings.embed_text(query)
    if q_vec is None:
        return None
    chunk_vecs = [embeddings.embed_text(c) for c in chunks]
    scored = [(cosine_similarity(q_vec, cv), c) for cv, c in zip(chunk_vecs, chunks) if cv is not None]
    if not scored:
        return None
    scored.sort(key=lambda x: x[0], reverse=True)
    return "\n\n...\n\n".join(c for _, c in scored[:3])


def _stored_sections(session: Session, document_id: int, embeddings, query: str) -> list[tuple[int, int]]:  # noqa: ANN001
    vector = embeddings.embed_text(query)
    return document_vectors.sections(session, document_id, vector, embeddings.backend_id(), 3) if vector is not None else []


def _get_document(session: Session, args: dict) -> dict:
    from tessellate.core.database import Document

    document = session.get(Document, int(args["document_id"]))
    if document is None:
        raise ToolError(f"No document with id {args.get('document_id')}")
    if manager.document_came_from_outside(session, document.id):
        mark_outside()  # SEC-02: an imported file is text from outside
    text = document.content

    query = args.get("query")
    clipped = _best_snippets(text, query, functools.partial(_stored_sections, session, document.id)) if query else None
    used_snippets = clipped is not None
    used_keyword_fallback = False
    if clipped is None and query and query.strip().lower() in text.lower():
        #: **The "or something simpler" this was asked for, by name.** The
        #: embedding path above needs a working embedding backend
        #: (`deps.get_embeddings()`), and CLAUDE.md is explicit that this
        #: project runs without one on purpose, no torch, no
        #: sentence-transformers: so `q_vec` is `None` there on every
        #: install that followed that instruction, and this used to fall
        #: straight through to a plain head-of-document clip: exactly the
        #: "keyword found the document, the returned text does not contain
        #: it" gap reported directly. A literal substring search around the
        #: query costs nothing extra to try before giving up to the
        #: head-clip, and it is the one path this tool has that works with
        #: no model and no embeddings at all.
        clipped = _keyword_context(text, query, radius=900, max_hits=4, length=DOCUMENT_CHARS)
        used_keyword_fallback = True
    part, how_much = _page(text, None if clipped else args.get("start"), DOCUMENT_CHARS, "get_document", "document_id", document.id)
    if clipped is None:
        clipped = part["content"]

    return {
        "id": document.id,
        "title": document.title,
        "content": clipped,
        "truncated": len(clipped) < len(text),
        **({"part": part["part"]} if part["truncated"] and not (used_snippets or used_keyword_fallback) else {}),
        "words": cjk.prose_word_count(text),
        "label": f"ph:file-text Read the document “{_clip(document.title, 40)}”"
        + (
            " (extracted snippets for query)"
            if used_snippets
            else " (text around your search term)"
            if used_keyword_fallback
            else f", {how_much}"
            if part["truncated"]
            else ""
        ),
    }


#: A document the agent writes. Generous next to a note's cap because a
#: document is long-form by definition, but still a cap, since the content
#: comes back through the model's own output and an unbounded one would mean a
#: single tool call could fill the window on the next round.
MAX_NEW_DOCUMENT_CHARS = 20_000


def _create_document(session: Session, args: dict) -> dict:
    """Write a long-form document.

    The asymmetry this closes: there was `list_documents` and `get_document`
    and no way to make one, so a model asked to "write this up properly" could
    read every document the user had and then had nowhere to put the result.
    Reported directly, "the agent can't create a document either" (§35J) , 
    and it was a gap nobody noticed rather than a deliberate limit, because
    §5's document work was built UI-first.

    Deliberately a separate tool from `create_note` rather than a flag on it.
    A note is a captured thought and a document is something you sat down to
    write; the database keeps them apart precisely so half-written documents
    do not turn up in search results and in the graph, and one tool covering
    both would hand the model the decision that separation exists to make.
    """
    from tessellate.core.database import Document

    title = str(args.get("title") or "").strip()[:200]
    content = str(args.get("content") or "")
    if not title:
        raise ToolError("A document needs a title.")
    if not content.strip() and not args.get("blank"):
        # `blank` is set only by the typed act ("create a document called X"), never by a model: the
        # user asked for the empty page, so there is nothing to write first. A titled empty document is the shape of a model that called the tool
        # to announce its intention. Refusing is what makes it write first.
        raise ToolError(
            "A document needs its text in `content`, write the document, then "
            "save it in one call."
        )
    if len(content) > MAX_NEW_DOCUMENT_CHARS:
        raise ToolError(
            f"That document is too long to save in one call "
            f"({len(content):,} characters, limit {MAX_NEW_DOCUMENT_CHARS:,})."
        )
    if bad := mermaid_check.refusal(content):
        raise ToolError(bad)
    document = Document(title=title, content="" if args.get("blank") else content)
    session.add(document)
    session.flush()
    manager.log_action(session, "created", "document", document.id, title[:80])
    session.commit()
    return {
        "id": document.id,
        "title": document.title,
        "words": cjk.prose_word_count(content),
        "label": f"ph:file-text Created the document “{_clip(title, 40)}”",
        # Same contract every other write follows, so the run summary can offer
        # an Undo beside it rather than listing a change nobody can take back.
        "undo": {"tool": "delete_document", "arguments": {"document_id": document.id}},
    }


def _delete_document(session: Session, args: dict) -> dict:
    """Move a document to the recycle bin, as the Documents list does. Destructive in the user's eyes, so they confirm it first.

    Exists mainly so `create_document` has an inverse. Binned, not deleted: its history, links and
    attachments stay, and the Undo (`restore_document`) brings back the same row. A private document is
    not the AI's to touch (the same refusal a private note gets)."""
    from tessellate.core.database import Document, utcnow

    document = session.get(Document, int(args.get("document_id") or 0))
    if document is None:
        raise ToolError(f"No document with id {args.get('document_id')}")
    if document.is_private:
        raise ToolError(f"Document #{document.id} is private, so it isn't available to the AI")
    title = document.title
    document.deleted_at = utcnow()
    manager.log_action(session, "deleted", "document", document.id, title[:80])
    session.commit()
    return {"title": title, "label": f"ph:trash Moved the document “{_clip(title, 40)}” to the recycle bin", "undo": {"tool": "restore_document", "arguments": {"document_id": document.id}}}


def _edit_document(session: Session, args: dict) -> dict:
    """Replace a document's text (L-world-class-181). A change, so it parks for a Confirm card.

    The card draws the edit as a suggestion, one hunk per change, and the press can
    skip hunks (`ToolExecuteBody.skip_hunks`, narrowed with `core/linediff` before
    this runs). The old text goes into the document's history first, as a save from
    the editor does, and the Undo is this same tool with the old text."""
    from tessellate.ai.tools.tool_write import _refuse_stale
    from tessellate.core.database import Document, utcnow
    from tessellate.repo import documents as document_repo

    document = session.get(Document, int(args.get("document_id") or 0))
    if document is None or document.deleted_at is not None:
        raise ToolError(f"No document with id {args.get('document_id')}")
    if document.is_private:
        raise ToolError(f"Document #{document.id} is private, so it isn't available to the AI")
    _refuse_stale(document, args, "document")
    content = str(args.get("content") or "")
    if not content.strip():
        raise ToolError("Send the whole new text in `content`; to remove a document use delete_document.")
    if len(content) > MAX_NEW_DOCUMENT_CHARS:
        raise ToolError(f"That text is too long to save in one call ({len(content):,} characters, limit {MAX_NEW_DOCUMENT_CHARS:,}).")
    if bad := mermaid_check.refusal(content, document.content):
        raise ToolError(bad)
    before = document.content
    if content == before:
        return {"id": document.id, "title": document.title, "changed": False, "label": f"ph:file-text “{_clip(document.title, 40)}” already says that"}
    document_repo.record_revision(session, document, "ai", content, quiet_seconds=300, keep=40)
    document.content = content
    document.updated_at = utcnow()
    manager.log_action(session, "edited", "document", document.id, document.title[:80])
    session.commit()
    return {
        "id": document.id,
        "title": document.title,
        "changed": True,
        "words": cjk.prose_word_count(content),
        "label": f"ph:file-text Edited the document “{_clip(document.title, 40)}”",
        "undo": {"tool": "edit_document", "arguments": {"document_id": document.id, "content": before}},
    }


#: Its schema beside it, the way ARCHIVE_SPEC sits beside archive_note (tool_table.py is capped).
EDIT_DOCUMENT_SPEC = ToolSpec(
    "edit_document",
    "Replace a document's whole text, by id, after get_document. The app shows the "
    "user each change to accept or skip before it is saved.",
    {
        "type": "object",
        "properties": {
            "document_id": {"type": "integer", "description": "The document's id"},
            "content": {"type": "string", "description": "The whole new text, in Markdown"},
        },
        "required": ["document_id", "content"],
    },
    _edit_document,
)
