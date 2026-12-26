"""The `![[name]]` that shows a picture, a file or a recording, when that thing is renamed (L-general-3329).

The browser finds these by name (documents-embeds.js `docEmbedTarget`): the whole name or the name without its ending, a
file before a recording, and only when no note, board or document answers to it. So a rename broke every one of them. The
offer, the rewrite and its Undo are a renamed note's own (`wiki_names`)."""

from __future__ import annotations

import re
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Attachment, Entry, MediaUpload, Recording
from tessellate.entry import private_space, wiki_names
from tessellate.repo import documents as documents_repo
from tessellate.repo import references as references_repo

KINDS = {"file": Attachment, "media": MediaUpload, "recording": Recording}


def name_of(item: Attachment | MediaUpload | Recording) -> str:
    if isinstance(item, Recording):
        return (item.title or "").strip()
    return ((item.filename if isinstance(item, Attachment) else item.original_name) or "").strip()


def _stem(name: str) -> str:
    return re.sub(r"\.[^.]+$", "", name)


def _spellings(item, name: str) -> list[str]:  # noqa: ANN001
    """What `![[ ]]` may say for a thing of this name, the whole of it first."""
    return [name] if isinstance(item, Recording) or _stem(name) in ("", name) else [name, _stem(name)]


def _claimed(session: Session, item, spelling: str) -> bool:  # noqa: ANN001
    """Whether something else answers to this spelling, so that it does not (or not only) mean `item`."""
    if wiki_names._answering(session, spelling):
        return True
    wanted = spelling.lower()
    #: A recording is asked last, so one of the same name takes nothing from a file.
    models = KINDS.values() if isinstance(item, Recording) else (Attachment, MediaUpload)
    return any(
        wanted in {said.lower() for said in _spellings(row, name_of(row))}
        for model in models
        for row in session.scalars(select(model))
        if not (row.id == item.id and isinstance(row, type(item)))
    )


def _private(session: Session, item) -> bool:  # noqa: ANN001
    if private_space.is_private_space(session, item.workspace_id):
        return True
    note = session.get(Entry, item.entry_id) if getattr(item, "entry_id", None) else None
    return bool(note is not None and note.is_private) or bool(getattr(item, "is_private", False))


def _meant(session: Session, old: str, item) -> tuple[list[str], dict[str, str]]:  # noqa: ANN001
    """The ways to write its name now, and for each old way that meant it, the new one."""
    fresh = _spellings(item, name_of(item))
    if len(fresh) > 1 and _claimed(session, item, fresh[1]):
        fresh = fresh[:1]  # the short form is another thing's name: the whole name is written for both
    return fresh, {said.lower(): fresh[min(at, len(fresh) - 1)] for at, said in enumerate(_spellings(item, old)) if not _claimed(session, item, said)}


def _blocked(session: Session, item, fresh: list[str]) -> str | None:  # noqa: ANN001
    """Why the embeds may not be written as the name now, or None."""
    if _private(session, item) and not wiki_names.inside(session, item):
        return "private"
    if not all(map(wiki_names.writable_name, fresh)):
        return "unwritable"
    return "taken" if _claimed(session, item, name_of(item)) else None


def _plan(session: Session, old: str, item) -> dict:  # noqa: ANN001
    fresh, meant = _meant(session, old, item)
    words = "|".join(re.escape(said) for said in sorted(meant, key=len, reverse=True)) or r"(?!)"
    #: `[[Take]]` opens a recording too; a file is only shown (`![[ ]]`).
    mark = "" if isinstance(item, Recording) else "(?<=!)"
    pattern = re.compile(wiki_names._CODE + rf"|{mark}\[\[\s*(?P<name>{words})\s*(?=\||\]\])", re.IGNORECASE | re.MULTILINE)

    def swap(text: str) -> str:
        return pattern.sub(lambda m: f"[[{meant[m['name'].lower()]}" if m["name"] else m.group(0), text or "")

    def shows(text: str) -> bool:
        return swap(text) != (text or "")

    like = f"%[[%{references_repo.like_part(_spellings(item, old)[-1])}%"
    private = wiki_names._private_holders(session, shows, SimpleNamespace(id=None)) if meant else 0
    return {
        "swap": swap,
        "notes": [row for row in wiki_names._notes(session, like) if shows(wiki_names._text(row))],
        "documents": [row for row in wiki_names._documents(session, like) if shows(row.content)],
        "boxes": 0,  # a board draws its own pictures; a text box shows the words
        "private": private,
        "locked": False,
        "blocked": _blocked(session, item, fresh),
    }


def showing(session: Session, item) -> tuple[list, list]:  # noqa: ANN001
    """The notes and documents whose `![[name]]` (`[[title]]` too, for a recording) is this thing."""
    name = name_of(item)
    if not name:
        return [], []
    said = [spelling.lower() for spelling in _spellings(item, name) if not _claimed(session, item, spelling)]
    names = re.compile(wiki_names._CODE + rf"|{'' if isinstance(item, Recording) else '(?<=!)'}\[\[\s*(?P<name>[^\[\]|\n]+?)\s*(?=\||\]\])", re.MULTILINE)

    def shows(row) -> bool:  # noqa: ANN001
        return any((match["name"] or "").lower() in said for match in names.finditer(row.content or "") if match["name"])

    like = f"%[[%{references_repo.like_part(_spellings(item, name)[-1])}%"
    return [row for row in references_repo.entries_holding(session, like) if shows(row)], [row for row in documents_repo.writing(session, like) if shows(row)]


def offer(session: Session, old: str, item) -> dict:  # noqa: ANN001
    """What a rename leaves behind, in the shape a renamed note's offer has."""
    old, new = old.strip(), name_of(item)
    found = {"old": old, "new": new, "notes": 0, "documents": 0}
    if not old or len(old) > 300 or old.lower() == new.lower():
        return found
    with wiki_names._in_its_space(session, item):
        plan = _plan(session, old, item)
    found |= {"notes": len(plan["notes"]), "documents": len(plan["documents"]), **wiki_names._left(plan)}
    if plan["blocked"] and (found["notes"] or found["documents"]):
        found["blocked"] = plan["blocked"]
    return found


def rewrite(session: Session, kind: str, old: str, item) -> dict | None:  # noqa: ANN001
    """Those embeds written as the name now, one commit and one Undo for all of them; None when they may not be."""
    with wiki_names._in_its_space(session, item):
        plan = _plan(session, old.strip(), item)
        if plan["blocked"]:
            return None
        return wiki_names.apply(session, plan, kind, item.id, f"renamed ![[{old.strip()}]]")
