"""What a `[[name]]` means when the thing changes or is not there: a rename's
rewrite (notes, boards, maps, documents), its Undo, and a missing target's explanation.

A rewrite edits people's own words, so it is narrow: a link changes only where the
screen read it as the renamed item, never inside code, never to carry a private name
out of its private place, never to a name a link cannot mean; and all of it or none."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from tessellate.core import crypto, events, vault
from tessellate.core.database import Document, Entry, impersonate_workspace, utcnow
from tessellate.entry import manager, manager_wiki, private_space
from tessellate.entry.manager_text import plain_label, readable_content
from tessellate.repo import documents as documents_repo
from tessellate.repo import notes as notes_repo
from tessellate.repo import references as references_repo
from tessellate.repo.references import like_part

#: The order a name is read in, by where it is written: documents-embeds.js
#: `docResolveWikiTarget` in a document, notes-list.js `resolveWikiTarget` in a note.
#: "vault" is an imported file's name; "prefix", a note that only starts with the words.
_ORDER = {
    "note": ("vault", "board", "note", "prefix", "document"),
    "document": ("document", "vault", "board", "note", "prefix"),
}

#: Code, comments, addresses and `\\[[` are not links, so they stay as typed.
_CODE = (
    r"^[ \t]{0,3}(?P<fence>`{3,}|~{3,})[\s\S]*?(?:^[ \t]{0,3}(?P=fence)[`~]*[ \t]*$|\Z)"
    r"|(?<!`)(?P<tick>`+)(?!`)(?:(?!\n[ \t]*\n)[\s\S])+?(?<!`)(?P=tick)(?!`)"
    #: Both bounded, so a long run is read once: a comment stops at the next opener, and
    #: a scheme starts only where one can and is short.
    r"|\\\[\[|<!--(?:(?!<!--)[\s\S])*?-->|(?<![a-z0-9+.-])[a-z][a-z0-9+.-]{0,30}://[^\s<>()]*"
)


def writable_name(name: str) -> bool:
    """Whether `[[name]]` can mean exactly this name."""
    return 0 < len(name) <= 120 and not any(mark in name for mark in "[]|#\n")


def _kind(item) -> str:  # noqa: ANN001  # an Entry or a Document
    if isinstance(item, Document):
        return "document"
    return "board" if item.is_board else "note"


def _sealed(session: Session, item) -> bool:  # noqa: ANN001
    return bool(getattr(item, "is_private", False)) or private_space.is_private_space(session, item.workspace_id)


#: `session.info` key: the rename being worked is inside an open private space (`_in_its_space`).
_INSIDE = "wiki_rename_inside_private"


def inside(session: Session, item) -> bool:  # noqa: ANN001
    """Whether `item` is in a private space this request has open: that space's pages are rewritten, sealed as they were,
    and nothing outside it is read or written (roam 1226)."""
    space = item.workspace_id
    return private_space.is_private_space(session, space) and vault.key() is not None and space not in session.info.get("sealed_workspaces", ())


def _notes(session: Session, like: str) -> list:
    """The live notes and boards a rename reads: the public ones matching `like`, or inside a private space its sealed
    ones (all of them: `like` cannot see into ciphertext, so the caller's own test decides)."""
    return references_repo.sealed_entries(session) if session.info.get(_INSIDE) else references_repo.entries_holding(session, like)


def _documents(session: Session, like: str) -> list[Document]:
    return documents_repo.sealed(session) if session.info.get(_INSIDE) else documents_repo.writing(session, like)


def _text(holder) -> str:  # noqa: ANN001  # an Entry or a Document
    return (holder.content if isinstance(holder, Document) else readable_content(holder)) or ""


def _answering(session: Session, name: str) -> set[tuple[str, int]]:
    """(kind, id) of every readable item a `[[name]]` can be read as."""
    wanted = name.strip().lower()
    sealed = session.info.get(_INSIDE)
    rows = _notes(session, f"%{like_part(wanted)}%")
    if sealed:
        imported = [row for row in rows if re.sub(r"\.(md|markdown)$", "", (row.source_path or "").lower()).rsplit("/", 1)[-1] == wanted]
        titled = [row for row in documents_repo.sealed(session) if (row.title or "").strip().lower() == wanted]
    else:
        imported, titled = manager_wiki.vault_matches(session, wanted), documents_repo.titled(session, wanted)
    found = {("vault", row.id) for row in imported}
    for row in rows:
        opening = manager_wiki.wiki_opening(_text(row))
        if opening == wanted:
            found.add((_kind(row), row.id))
        elif opening.startswith(wanted) and not row.is_board:
            found.add(("prefix", row.id))
    return found | {("document", row.id) for row in titled}


def _others(found: set[tuple[str, int]], item) -> list[str]:  # noqa: ANN001
    """The kinds of `found` that are not `item` (notes and documents number apart)."""
    mine = isinstance(item, Document)
    return [kind for kind, item_id in found if not (item_id == item.id and (kind == "document") == mine)]


def _swapper(session: Session, old: str, new: str) -> Callable[[str], str]:
    """A text with its `[[old]]` links renamed: alias and `#part` kept, code and
    a longer name that only starts the same (`[[C# tips]]`) left alone."""
    pattern = re.compile(
        _CODE + r"|\[\[\s*" + re.escape(old) + r"\s*(?=(?P<part>(?:#[^|\[\]\n]*)?)(?:\||\]\]))",
        re.IGNORECASE | re.MULTILINE,
    )

    def swap(match: re.Match) -> str:
        part = match.group("part")
        if part is None:  # code
            return match.group(0)
        if part and not part.startswith("#^") and (not part[1:2].strip() or _answering(session, old + part)):
            return match.group(0)
        return f"[[{new}"

    return lambda text: pattern.sub(swap, text or "")


#: One `[[link]]`'s target as written: before any `|alias` or `#part`.
_LINK_TARGET = re.compile(r"\[\[\s*([^\[\]|#\n]+?)\s*(?=[#|\]])")


def _writing(session: Session, like: str) -> list[str]:
    """The text of everything that could hold a link: notes, documents, board text boxes, and private ones once unlocked."""
    holders = [*_notes(session, like), *_documents(session, like)]
    if vault.key() is not None and not session.info.get(_INSIDE):
        holders += [*references_repo.sealed_entries(session), *documents_repo.sealed(session)]
    return [_text(row) for row in holders] + [text for box in _board_texts(session) for text in box]


def _short_links(session: Session, old: str, new: str, item) -> dict[str, str]:  # noqa: ANN001
    """{short link as written: what to write instead}, for a note whose opening line `old` became `new`.

    A note's link may be its first few words (`find_by_wiki_name`), so a rename breaks those
    as well. Only where the words no longer start the new name and no other note answered them
    first. Private pages (unlocked) and board text boxes are read too: they are counted."""
    words = old.split()
    if not words or not _by_prefix(session, item):
        return {}
    texts = _writing(session, f"%[[%{like_part(words[0])}%")
    broken = {name for text in texts for name in _LINK_TARGET.findall(text or "") if _broken(old, new, name)}
    #: Only those a click opened this note for.
    ours = [name for name in broken if _opens(session, name, item)]
    now = _stand_in(session, new, item) if ours else None
    return dict.fromkeys(ours, now) if now else {}


def _broken(old: str, new: str, written: str) -> bool:
    """Whether `[[written]]` began the old opening line and does not begin the new one. Never part of an
    "@" name: that is a person."""
    low = written.lower()
    return not low.startswith("@") and low != old.lower() and old.lower().startswith(low) and not new.lower().startswith(low)


def _by_prefix(session: Session, item) -> bool:  # noqa: ANN001
    """Whether a link can reach `item` by its first few words: a note, readable here."""
    return not (isinstance(item, Document) or item.is_board or (item.is_private and not session.info.get(_INSIDE)))


#: The #tags a first line closes with: what a link can leave off and still carry the whole name.
_CLOSING_TAGS = re.compile(r"(?<!\s)(?:\s+#[^\s#\[\]|]+)+\s*$")


def _linkable(new: str) -> list[str]:
    """The names a link may carry for `new`, best first: the whole name, never a stub of it. Without its
    closing #tags; one over 120 characters, its first sentence (two words or more), else the words that fit
    (a sentence is not tried below that length, "Call Dr. Singh" would become [[Call Dr]])."""
    name = new if writable_name(new) else _CLOSING_TAGS.sub("", new).strip().rstrip(".,:;!?")
    if len(name) <= 120:
        return [name] if writable_name(name) else []
    sentence = re.split(r"[.!?](?=\s|$)", name, maxsplit=1)[0].strip()
    fits = name[:121].rsplit(" ", 1)[0].rstrip(".,:;!?")
    return [one for one in [sentence] * (len(sentence.split()) > 1) + [fits] if writable_name(one)]


def _full_link(session: Session, new: str, item) -> str | None:  # noqa: ANN001
    """What `[[the old name]]` becomes: the new one, or for a first line closing with #tags what its short links take."""
    if writable_name(new):
        return new
    return _stand_in(session, new, item) if _by_prefix(session, item) else None


def _stand_in(session: Session, new: str, item) -> str | None:  # noqa: ANN001
    """What a link becomes where it cannot, or need not, hold `new` as it is. None if nothing safe would open `item`."""
    return next((name for name in _linkable(new) if _opens(session, name, item)), None)


def _opens(session: Session, name: str, item) -> bool:  # noqa: ANN001
    """Whether a click on `[[name]]` opens the note `item`, `name` being the start of its opening line. Anything
    called exactly that says no; a note that only starts with it, only when the screen reads it first."""
    others = [other for other in _answering(session, name) if other[0] == "document" or other[1] != item.id]
    if any(kind != "prefix" for kind, _ in others):
        return False
    text = _text(item)
    if manager_wiki.wiki_opening(text) == name.lower():
        return True
    mine = manager_wiki.screen_rank(item, text)
    rows = [session.get(Entry, other_id) for _, other_id in others]
    return all(manager_wiki.screen_rank(row, _text(row)) < mine for row in rows)


def _private_holders(session: Session, links: Callable[[str], bool], item) -> int | None:  # noqa: ANN001
    """How many private notes and documents write the name, or None while they are locked."""
    if session.info.get(_INSIDE):
        return 0  # they are the holders themselves
    if vault.key() is None:
        return None if references_repo.has_private(session) or documents_repo.has_private(session) else 0
    mine = isinstance(item, Document)
    notes = [row for row in references_repo.sealed_entries(session) if mine or row.id != item.id]
    documents = [row for row in documents_repo.sealed(session) if not mine or row.id != item.id]
    return sum(links(readable_content(row)) for row in notes) + sum(links(row.content) for row in documents)


def _strings(value):  # noqa: ANN001, ANN202
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for part in value.values() if isinstance(value, dict) else value:
            yield from _strings(part)


def _holding(session: Session, links: Callable[[str], bool], old: str, item, short: str = "") -> tuple[list, list, bool]:  # noqa: ANN001
    """The notes and documents whose `[[old]]` (or `[[short]]`, the shortest of the short forms)
    was read as `item`, and whether any note's could be."""
    like, others, mine = f"%[[%{like_part(short or old)}%", _others(_answering(session, old), item), isinstance(item, Document)
    #: Only where the name was this item's to begin with.
    ours = {
        where: all(order.index(other) > order.index(_kind(item)) for other in others)
        for where, order in _ORDER.items()
    }
    rows = _notes(session, like) if ours["note"] else []
    notes = [row for row in rows if (mine or row.id != item.id) and links(_text(row))]
    rows = _documents(session, like) if ours["document"] else []
    documents = [row for row in rows if (not mine or row.id != item.id) and links(row.content)]
    return notes, documents, ours["note"]


def _board_texts(session: Session) -> Iterator[list[str]]:
    """The words of each board text box that could hold a link."""
    for data in references_repo.board_objects(session, private=bool(session.info.get(_INSIDE))):
        if "[[" in (data or ""):
            yield list(_strings(json.loads(data)))


def _boxes(session: Session, links: Callable[[str], bool]) -> int:
    """How many board text boxes write the name."""
    return sum(any(links(text) for text in box) for box in _board_texts(session))


def _blocked(session: Session, new: str, item) -> str | None:  # noqa: ANN001
    """Why nothing may be rewritten to `new`, or None."""
    if _sealed(session, item) and not session.info.get(_INSIDE):
        return "private"
    if not writable_name(new):
        return "unwritable"
    others = _others(_answering(session, new), item)
    #: A note that only starts with the name is read before a document, never before a note or board.
    if not isinstance(item, Document):
        others = [kind for kind in others if kind != "prefix"]
    return "taken" if others else None


def _swaps(session: Session, old: str, new: str, item) -> tuple[Callable[[str], str], dict[str, str], str | None]:  # noqa: ANN001
    """(a text with its links renamed, the ones written otherwise than `new`, what the full link becomes)."""
    short = _short_links(session, old, new, item)
    to = _full_link(session, new, item)
    swaps = [_swapper(session, old, to or new)] if to or not short else []
    swaps += [_swapper(session, was, now) for was, now in short.items()]

    def swap(text: str) -> str:
        for one in swaps:
            text = one(text)
        return text or ""

    return swap, ({**short, old: to} if to and to != new else short), to


def _plan(session: Session, old: str, new: str, item) -> dict:  # noqa: ANN001
    """What renaming `item` from `old` to `new` would touch, and what it would not."""
    swap, short, to = _swaps(session, old, new, item)

    #: An imported note keeps its file's name, so links by it still reach it.
    stays = not isinstance(item, Document) and ("vault", item.id) in _answering(session, old)

    def links(text: str) -> bool:
        return not stays and swap(text) != (text or "")

    notes, documents, in_notes = _holding(session, links, old, item, min(short, key=len, default=""))
    private = _private_holders(session, links, item)
    #: Locked, the holders cannot be read: said when a link could be there (a note's
    #: is known by the connection it made; documents and boards make none).
    locked = private is None and not stays and bool(
        notes or documents or isinstance(item, Document) or item.is_board
        or references_repo.privately_linked(session, item.id)
    )
    why = _blocked(session, new, item)
    return {
        "swap": swap,
        "notes": notes,
        "documents": documents,
        "boxes": _boxes(session, links) if in_notes else 0,
        "private": private,
        "locked": locked,
        "short": short,
        #: A link can carry a name no link holds whole (a #tag in the first line).
        "blocked": None if to and why == "unwritable" else why,
    }


def _left(plan: dict) -> dict:
    """The holders a rewrite leaves as they are, said only when there are some."""
    left = {key: plan[key] for key in ("boxes", "private") if plan[key]}
    if plan["locked"]:
        left["locked"] = True
    return left


@contextmanager
def _in_its_space(session: Session, item) -> Iterator[None]:  # noqa: ANN001
    """A link belongs to the space its page is in, so a rename reads and writes the renamed item's space only, from
    whichever view it is asked. A sealed item outside an open private space is refused anyway, and keeps the asking view's
    counts."""
    opened = inside(session, item)
    if _sealed(session, item) and not opened:
        yield
        return
    with impersonate_workspace(session, item.workspace_id):
        session.info[_INSIDE] = opened
        try:
            yield
        finally:
            session.info.pop(_INSIDE, None)


def offer(session: Session, old: str, new: str, item) -> dict | None:  # noqa: ANN001
    """What a rename leaves behind: {old, new, notes} plus, when there are any,
    documents, private, boxes, locked and blocked (why nothing may be rewritten)."""
    old, new = old.strip(), new.strip()
    #: 300 is what `WikiRenameIn` takes back; a name over 120 is only ever linked by its first words.
    if not old or len(old) > 300 or not new or old.lower() == new.lower():
        return None
    with _in_its_space(session, item):
        plan = _plan(session, old, new, item)
        if not (plan["notes"] or plan["documents"] or plan["private"] or plan["boxes"] or plan["locked"]):
            return None
        #: Spelt as a holder wrote it (a note save knows the old name only in lower case).
        for holder in [*plan["notes"], *plan["documents"]][:1]:
            spelt = re.search(r"\[\[\s*(" + re.escape(old) + r")", _text(holder), re.IGNORECASE)
            old = spelt.group(1) if spelt else old
        return _offered(session, old, new, item, plan)


def _offered(session: Session, old: str, new: str, item, plan: dict) -> dict:  # noqa: ANN001
    """The offer's facts, from a plan with something to say."""
    found = {"old": old, "new": new, "notes": len(plan["notes"]), **_left(plan)}
    if plan["short"]:
        #: What the offer says: the longest way it was written, not the whole line; a public page's way
        #: before one only a private note uses.
        said = [*map(_text, [*plan["notes"], *plan["documents"]]), *(text for box in _board_texts(session) for text in box)]
        public = {name for text in said for name in _LINK_TARGET.findall(text or "")} & set(plan["short"])
        found["old_link"] = max(public or plan["short"], key=len)
        found["new_link"] = plan["short"][found["old_link"]]
    if plan["documents"]:
        found["documents"] = len(plan["documents"])
    if plan["blocked"]:
        found["blocked"] = plan["blocked"]
    elif already := _already(session, new, item):
        found["already"] = already
    return found


def _already(session: Session, new: str, item) -> int:  # noqa: ANN001
    """How many other places write `[[new]]` before anything was called that."""
    swap, like = _swapper(session, new, ""), f"%[[%{like_part(new)}%"
    mine = isinstance(item, Document)
    rows = [row for row in _notes(session, like) if mine or row.id != item.id]
    rows += [row for row in _documents(session, like) if not mine or row.id != item.id]
    return sum(swap(_text(row)) != _text(row) for row in rows)


def _fingerprint(text: str | None) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


@events.writes("entry", "edited")
def _write_note(session: Session, entry, content: str, tags: str) -> None:  # noqa: ANN001
    """One note's new text, in the caller's transaction (`update_entry` commits)."""
    was = events.entry_state(entry)
    entry.content, entry.tags = content, tags
    manager.mark_edited(entry)
    manager.record_dates(session, entry)
    manager.reindex_properties(session, entry)
    manager.log_action(
        session, "edited", "entry", entry.id, "content", payload=events.changed(was, events.entry_state(entry))
    )


def _write_document(session: Session, document: Document, content: str) -> None:
    document.content = content
    document.updated_at = utcnow()


def rewrite(session: Session, old: str, new: str, item) -> dict | None:  # noqa: ANN001
    """Rewrite `[[old]]` as `[[new]]` everywhere it may be (GRAPH_PLAN 518), in one
    commit; None when it may not be at all (`offer` says why).

    Each holder gets a revision first; the answer names each with it, which is how
    one Undo puts every one of them back (INBOX 898)."""
    old, new = old.strip(), new.strip()
    with _in_its_space(session, item):
        plan = _plan(session, old, new, item)
        if plan["blocked"]:
            return None
        entity = "document" if isinstance(item, Document) else "entry"
        return apply(session, plan, entity, item.id, f"renamed [[{old}]]")


def apply(session: Session, plan: dict, entity: str, item_id: int, said: str) -> dict:
    """Write a plan's `swap` over its notes and documents, in one commit."""
    notes, documents = [], []
    for holder in plan["notes"]:
        text, kept = plan["swap"](_text(holder)), manager.record_revision(session, holder).id
        if holder.is_private:
            text = crypto.encrypt(vault.key(), text)  # sealed as it was; the fingerprint is of what is stored
        notes.append({"id": holder.id, "revision_id": kept, "wrote": _fingerprint(text)})
        _write_note(session, holder, text, holder.tags)
    for holder in plan["documents"]:
        #: A named version: no autosave folds into it, so Undo and History keep the old text.
        text, kept = plan["swap"](holder.content), documents_repo.name_version(session, holder, "Before a link rename").id
        documents.append({"id": holder.id, "revision_id": kept, "wrote": _fingerprint(text)})
        _write_document(session, holder, text)
    total = len(notes) + len(documents)
    if total:
        #: The log is read with the space locked, so a private one's line holds no name.
        said = "renamed a link" if session.info.get(_INSIDE) else said
        manager.log_action(session, "edited", entity, item_id, f"{said} in {total} places")
    session.commit()
    return {"rewritten": total, "notes": notes, "documents": documents, **_left(plan)}


def _undo_notes(session: Session, rows: list[tuple[int, int, str]]) -> int:
    live = {row.id: row for row in notes_repo.live_by_ids(session, [item_id for item_id, _, _ in rows])}
    restored = 0
    for item_id, revision_id, wrote in rows:
        entry, version = live.get(item_id), notes_repo.revision(session, revision_id)
        if entry is None or version is None or version.entry_id != item_id:
            continue
        #: A private note only in an open private space, and only back to words that were sealed too.
        if entry.is_private and not (inside(session, entry) and crypto.is_encrypted(version.content)):
            continue
        if _fingerprint(entry.content) != wrote:
            continue
        content = version.content
        manager.record_revision(session, entry)
        _write_note(session, entry, content, entry.tags)
        restored += 1
    return restored


def _undo_documents(session: Session, rows: list[tuple[int, int, str]]) -> int:
    editable = {row.id: row for row in documents_repo.writing(session, "%")}
    editable |= {row.id: row for row in documents_repo.sealed(session) if inside(session, row)}
    restored = 0
    for item_id, revision_id, wrote in rows:
        document = editable.get(item_id)
        version = next((row for row in documents_repo.revisions(session, item_id) if row.id == revision_id), None)
        if document is None or version is None or _fingerprint(document.content) != wrote:
            continue
        content = version.content or ""
        documents_repo.name_version(session, document, "Before undoing a link rename")
        _write_document(session, document, content)
        restored += 1
    return restored


def undo(session: Session, notes: list[tuple[int, int, str]], documents: list[tuple[int, int, str]]) -> dict:
    """Put a rewrite's holders back, (id, revision id, what it wrote) each, in one
    commit. One changed, binned or made private since is left, as is one whose
    version has gone."""
    restored = _undo_notes(session, notes) + _undo_documents(session, documents)
    session.commit()
    return {"restored": restored}


def missing(session: Session, name: str) -> dict:
    """Why `[[name]]` found nothing: {binned, unchecked}.

    `binned` names a note or document in the bin that answers to it, never a
    private one. `unchecked` says locked private items were not looked
    through: it depends only on there being some, never on their names."""
    wanted = manager_wiki.wiki_target(name).lower()
    binned = None
    note = manager_wiki.find_by_wiki_name(session, wanted, deleted=True)
    if note is not None:
        binned = {"kind": _kind(note), "id": note.id, "title": plain_label(note.content, 60)}
    elif wanted:
        for doc in documents_repo.titled(session, wanted, deleted=True):
            binned = {"kind": "document", "id": doc.id, "title": doc.title}
            break
    unchecked = vault.key() is None and (references_repo.has_private(session) or documents_repo.has_private(session))
    return {"binned": binned, "unchecked": unchecked}
