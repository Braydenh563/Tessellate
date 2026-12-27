"""The tools that rename or remove a tag everywhere it is used."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError
from tessellate.entry import saved_words
from tessellate.entry.tagnames import normalise_tags
from tessellate.repo import library_meta
from tessellate.repo import tags as tags_repo


def _rows_named(args: dict, key: str) -> dict[str, list[int]] | None:
    """An undo's own argument: row ids by kind ("note", "document", "media", "bookmark"), or None when not given."""
    given = args.get(key)
    if not isinstance(given, dict):
        return None
    kinds = ("note", *library_meta.MODELS, "bookmark")
    return {kind: [int(i) for i in ids] for kind, ids in given.items() if kind in kinds and isinstance(ids, list)}


def _left(session: Session) -> str:
    """What the label adds when private notes are locked and some were not looked at."""
    skipped = tags_repo.skipped(session)
    return f", {skipped} private skipped while locked" if skipped else ""


def _put_on(session: Session, name: str, rows: dict[str, list[int]]) -> None:
    rows = dict(rows)
    tags_repo.bulk_edit(session, rows.pop("note", []), [name], [])
    library_meta.add_tag(session, name, rows)


def _undo_rename(old: str, new: str, held: dict[str, dict[int, list[str]]], beside: dict[str, list[int]], queries: dict) -> dict:  # noqa: PLR0913
    """The way back, by row: the ones renamed get their name again, the ones that already had `new` keep it
    beside `old`, and whatever else has `new` is left alone. Ids only, so a private note's tags are not kept here."""
    only, both = {}, {}
    for kind, rows in held.items():
        for row_id, tags in rows.items():
            (both if new in tags else only).setdefault(kind, []).append(row_id)
    for kind, ids in beside.items():
        only.setdefault(kind, []).extend(i for i in ids if i not in only[kind])
    back: dict = {"old": new, "new": old, "only": only, **({"queries": queries} if queries else {})}
    return {"tool": "rename_tag", "arguments": {**back, "beside": both} if both else back}


def _rename_tag(session: Session, args: dict) -> dict:
    old, wanted = str(args["old"]), str(args["new"])
    only, beside = _rows_named(args, "only"), _rows_named(args, "beside") or {}
    try:
        notes = tags_repo.rename(session, [old], wanted, None if only is None else only.get("note", []))
        new = normalise_tags([wanted])[0]
        held = library_meta.retag_everywhere(session, [old], new, only)
        _put_on(session, new, beside)
        library_meta.reorder(session, args.get("order") or {})
        session.commit()
        #: An Undo puts back the searches that followed; one that always said `old` stays (L-general-5407).
        queries = saved_words.follow(session, "tag", [old], new) if only is None else saved_words.put_back(session, args.get("queries"))
    except ValueError as exc:
        # A blank new name: told to the model as a tool error it can fix,
        # not raised as a crash of the whole turn.
        raise ToolError(str(exc)) from exc
    return {
        "entries_changed": len(notes),
        "label": f"ph:tag Renamed tag “{old}” → “{wanted}” ({len(notes)} notes){_left(session)}",
        "undo": _undo_rename(old, new, {"note": notes, **held} if notes else held, beside, queries),
    }


def _delete_tag(session: Session, args: dict) -> dict:
    name = str(args["name"])
    held = tags_repo.remove(session, [name], open_only=True)
    had = library_meta.retag_everywhere(session, [name], only=library_meta.open_holders(session, name))
    library = {kind: list(rows) for kind, rows in had.items()}
    session.commit()
    answer = tags_repo.put_back(held, name)
    if library:
        steps = answer["undo"]["steps"] if answer else []
        #: The name onto itself changes nothing but the rows it is put on.
        again = {"tool": "rename_tag", "arguments": {"old": name, "new": name, "only": {}, "beside": library, "order": had}}
        answer = {"undo": {"tool": "batch", "steps": [*steps, again]}}
    return {"entries_changed": len(held), "label": f"ph:tag Removed the tag “{name}” from {len(held)} notes{_left(session)}", **answer}
