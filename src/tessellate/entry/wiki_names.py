"""What a `[[name]]` means when the thing changes or is not there: a rename's
rewrite (notes, boards, maps, documents) and a missing target's explanation."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core import vault
from tessellate.core.database import like_escape, utcnow
from tessellate.entry import manager_wiki
from tessellate.entry.manager import log_action, record_revision, update_entry
from tessellate.entry.manager_text import plain_label
from tessellate.repo import documents as documents_repo
from tessellate.repo import references as references_repo


def _claimed(session: Session, name: str, kind: str, item_id: int) -> bool:
    """Whether another item that `[[name]]` would have found before this one
    still answers to the name: boards first, then notes, then documents, as
    the screen resolves. Then the links were never this item's to rewrite."""
    wanted = name.strip().lower()
    like = f"%{like_escape(wanted)}%"
    for entry in references_repo.entries_holding(session, like):
        if entry.id == item_id and kind != "document":
            continue
        if kind == "board" and not entry.is_board:
            continue
        if manager_wiki.wiki_opening(entry.content) == wanted:
            return True
    if kind != "document":
        return False
    return any(doc.id != item_id for doc in documents_repo.titled(session, wanted))


def holders(session: Session, name: str, *, kind: str, item_id: int) -> tuple[list, list]:
    """The other notes and the documents whose text has `[[name]]` in one of its forms."""
    if not name or len(name) > 120 or _claimed(session, name, kind, item_id):
        return [], []
    pattern = manager_wiki._wiki_name_pattern(name)
    like = f"%[[%{like_escape(name.strip())}%"
    notes = [
        row
        for row in references_repo.entries_holding(session, like)
        if not (kind != "document" and row.id == item_id) and pattern.search(row.content or "")
    ]
    documents = [
        row
        for row in documents_repo.writing(session, like)
        if not (kind == "document" and row.id == item_id) and pattern.search(row.content or "")
    ]
    return notes, documents


def offer(session: Session, old: str, new: str, *, kind: str, item_id: int) -> dict | None:
    """What a rename leaves behind: {old, new, notes, documents}, or None."""
    old, new = old.strip(), new.strip()
    if not old or not new or old.lower() == new.lower():
        return None
    notes, documents = holders(session, old, kind=kind, item_id=item_id)
    if not notes and not documents:
        return None
    return {"old": old, "new": new, "notes": len(notes), **({"documents": len(documents)} if documents else {})}


def rewrite(session: Session, old: str, new: str, *, kind: str, item_id: int) -> dict:
    """Rewrite `[[old]]` as `[[new]]` everywhere it is written (GRAPH_PLAN 518).

    Each holder keeps its alias and part and gets a revision first; the answer
    names each with the version it held before, which is how one Undo puts
    every one of them back (INBOX 898)."""
    pattern = manager_wiki._wiki_name_pattern(old)
    notes, documents = holders(session, old, kind=kind, item_id=item_id)
    changed_notes, changed_documents = [], []
    for holder in notes:
        revision = record_revision(session, holder)
        changed_notes.append({"id": holder.id, "revision_id": revision.id})
        update_entry(session, holder, content=pattern.sub(lambda _m: f"[[{new.strip()}", holder.content))
        manager_wiki.sync_wiki_links(session, holder)
    for document in documents:
        documents_repo.record_revision(
            session, document, "edit", quiet_seconds=0, keep=documents_repo.MAX_DOCUMENT_REVISIONS
        )
        changed_documents.append({"id": document.id, "revision_id": documents_repo.revisions(session, document.id)[0].id})
        document.content = pattern.sub(lambda _m: f"[[{new.strip()}", document.content)
        document.updated_at = utcnow()
    total = len(changed_notes) + len(changed_documents)
    if total:
        entity = "document" if kind == "document" else "entry"
        log_action(session, "edited", entity, item_id, f"renamed [[{old}]] in {total} places")
    session.commit()
    return {"rewritten": total, "notes": changed_notes, "documents": changed_documents}


def missing(session: Session, name: str) -> dict:
    """Why `[[name]]` found nothing: {binned, unchecked}.

    `binned` names a note or document in the bin that answers to it, never a
    private one. `unchecked` says locked private items were not looked
    through: it depends only on there being some, never on their names."""
    wanted = manager_wiki.wiki_target(name).lower()
    binned = None
    note = manager_wiki.find_by_wiki_name(session, wanted, deleted=True)
    if note is not None:
        binned = {"kind": "note", "id": note.id, "title": plain_label(note.content, 60)}
    elif wanted:
        for doc in documents_repo.titled(session, wanted, deleted=True):
            binned = {"kind": "document", "id": doc.id, "title": doc.title}
            break
    unchecked = vault.key() is None and (references_repo.has_private(session) or documents_repo.has_private(session))
    return {"binned": binned, "unchecked": unchecked}
