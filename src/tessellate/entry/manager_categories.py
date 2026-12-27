"""Category management: the list with counts, rename, delete and the reassign pass.

Moved whole out of `entry/manager.py` (audit K24, BK11), unchanged. It sits above `entry/manager.py`, which never imports it back. Callers import these names from here.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from tessellate.core.database import Category, EmbeddingRecord, Entry, EntryCategory
from tessellate.core.filed import Filed
from tessellate.entry import category_icons, saved_words
from tessellate.entry.cleantext import is_blank, name_key
from tessellate.entry.manager import BROKEN_BAR, UNCATEGORISED, category_label, category_space, get_or_create_category, log_action, note_filter
from tessellate.repo import memberships


# --- category management (rename / delete) -----------------------------------


def all_categories(session: Session, *, settle_icons: bool = False) -> list[dict]:
    """Every category with how many live entries sit in it, biggest first.

    The number is the Notes list's own under that category, so it counts
    exactly what the list shows (a note also put in a category counts there too): not binned, not archived, not a draft (the
    list keeps drafts in their own view), not a board. It used to exclude
    only the bin, and two numbers for one category disagreed on screen:
    Health 4 in the sidebar and 5 in Manage categories with one archived
    note, Work 5 and 6 with one draft (measured 2026-10-03). The where-clause
    is `_list_entries_filter`'s, the same one `GET /entries` uses, so the two
    cannot drift apart again by one of them gaining a filter.

    `settle_icons` is the app's own listing: a category nobody gave an icon
    gets its automatic one first. Never a tool's reading, since it writes.
    """
    by_name = select(Category).order_by(Category.name)
    rows = list(session.scalars(by_name))
    if settle_icons:
        iconed = category_icons.settle(session, rows)
        if _settle_places(session, rows) or iconed:
            rows = list(session.scalars(by_name))
    query = note_filter(select(Entry.category_id, func.count(Entry.id)), include_archived=False)
    counts = {
        category_id: total
        for category_id, total in session.execute(query.group_by(Entry.category_id))
    }
    #: A note also put in a category counts there too (L-world-class-694), as the list filtered by it shows it.
    also = note_filter(
        select(EntryCategory.category_id, func.count(Entry.id)).join(Entry, Entry.id == EntryCategory.entry_id),
        include_archived=False,
    ).where(EntryCategory.category_id != Entry.category_id)
    for category_id, total in session.execute(also.group_by(EntryCategory.category_id)):
        counts[category_id] = counts.get(category_id, 0) + total
    automatic = category_icons.automatic_on()
    out = [
        {"id": c.id, "name": c.name, "count": counts.get(c.id, 0), "colour": c.colour, "place": c.colour_place, **category_icons.worn(c, automatic)}
        for c in rows
    ]
    out.sort(key=lambda c: (-c["count"], c["name"].lower()))
    return out


def _settle_places(session: Session, rows: list[Category]) -> bool:
    """Give each category without one the lowest place no other in its space holds, oldest first."""
    taken: dict = {}
    for row in rows:
        if row.colour_place is not None:
            taken.setdefault(row.workspace_id, set()).add(row.colour_place)
    waiting = sorted((r for r in rows if r.colour_place is None and r.name != UNCATEGORISED), key=lambda r: r.id)
    for row in waiting:
        used = taken.setdefault(row.workspace_id, set())
        row.colour_place = next(n for n in range(len(used) + 1) if n not in used)
        used.add(row.colour_place)
    if waiting:
        session.commit()
    return bool(waiting)


# **A category's name is part of what its notes embed, so renaming one makes
# every vector under it stale.**
#
# `ai/embeddings.embedding_text` folds the category name and the note's tags
# into the embedded text, that change is itself the fix for a reported
# problem ("I have a whole category called hobbies but basically none came up
# in the semantic search"). The consequence nobody wired up: rename "Games"
# to "Hobbies", or merge it into an existing "Hobbies", and every note that
# moved still has a vector built from the *old* name. Semantic search then
# keeps missing exactly the notes the user just tidied, which is the same
# symptom again, produced by the fix for it.
#
# The vectors are dropped rather than recomputed here. Re-embedding is a model
# call per note and this runs inside a rename the user is waiting on; dropping
# is instant, and the search path already treats a missing vector as "fall
# back to keywords for this note" rather than as an error. They are rebuilt by
# the next re-index (`POST /models/reindex`, or the periodic backfill), so the
# worst case is keyword-quality results for those notes until then, instead of
# semantic results that are quietly wrong.
def _restale_category_vectors(session: Session, category_id: int) -> int:
    """Drop the embeddings of every note in a category whose name just
    changed. Returns how many were dropped."""
    entry_ids = [
        row[0]
        for row in session.execute(
            select(Entry.id).where(Entry.category_id == category_id)
        ).all()
    ]
    if not entry_ids:
        return 0
    dropped = (
        session.query(EmbeddingRecord)
        .filter(EmbeddingRecord.entry_id.in_(entry_ids))
        .delete(synchronize_session=False)
    )
    session.commit()
    return int(dropped or 0)


def rename_category(session: Session, category_id: int, new_name: str) -> dict:
    """Rename a category; renaming onto an existing name merges the two.

    Merging is the useful behaviour rather than an error, "Work" and "work"
    turning up as separate categories is exactly the mess this is here to fix.
    """
    category = session.get(Category, category_id)
    if category is None:
        raise ValueError("That category no longer exists.")
    if is_blank(new_name):
        raise ValueError("A category needs a name.")
    if category.name == UNCATEGORISED:
        raise ValueError("Uncategorised is where notes go, so it can't be renamed.")
    new_name = category_label(new_name)
    if new_name == category.name:
        return {"renamed": False, "merged": False, "moved": 0}

    # Only a same-named category in *this one's own space* is a merge. By
    # name alone, renaming uni's "Lectures" to "Garden" from the "All spaces"
    # view merged it into the default space's "Garden" and both uni notes
    # then read as Uncategorised in uni (measured 2026-10-03). In another
    # space the name is simply free, so this is a plain rename.
    wanted = name_key(new_name)
    existing = next(
        (
            other
            for other in session.scalars(
                select(Category)
                .where(
                    Category.workspace_id == category_space(session, category.workspace_id),
                    Category.id != category.id,
                )
                .order_by(Category.id)
            )
            if name_key(other.name) == wanted
        ),
        None,
    )
    if existing is not None:
        # Merge: move the entries across, then drop the now-empty category.
        old = category.name
        moved = _reassign(session, category.id, existing.id)
        memberships.move_also_in(session, category.id, existing.id)  # L-world-class-173
        log_action(session, "edited", "category", existing.id, f"merged {category.name} → {new_name}")
        session.delete(category)
        session.commit()
        _restale_category_vectors(session, existing.id)
        return {"renamed": True, "merged": True, "moved": moved, **_queries_follow(session, old, new_name)}

    old = category.name
    category.name = new_name
    #: The words the app's icon came from are gone, so it chooses again.
    category.auto_icon = None
    log_action(session, "edited", "category", category.id, f"{old} → {new_name}")
    session.commit()
    _restale_category_vectors(session, category.id)
    return {"renamed": True, "merged": False, "moved": 0, **_queries_follow(session, old, new_name)}


def _queries_follow(session: Session, old: str, new: str) -> dict:
    """`queries`: the saved searches and query blocks that named it, unless another space still has one of that name."""
    if any(name_key(name) == name_key(old) for name in session.scalars(select(Category.name))):
        return {}
    held = saved_words.follow(session, "category", [old], new)
    return {"queries": held} if held else {}


def delete_category(session: Session, category_id: int, remember_binned: bool = False) -> dict:
    """Remove a category. Its notes are kept and become Uncategorised. `remember_binned`: a binned note keeps the
    name, so restoring it brings the category back (an import's Undo, not a deletion the person asked for).

    Deleting a category must never delete notes, that would make an organising
    action destructive, which is never what anyone means by "delete category".
    """
    category = session.get(Category, category_id)
    if category is None:
        raise ValueError("That category no longer exists.")
    if category.name == UNCATEGORISED:
        raise ValueError("Uncategorised is where notes go, so it can't be removed.")

    # The deleted category's own Uncategorised, not the view's: a note must
    # stay filed in a category its own space can list.
    fallback = get_or_create_category(
        session, UNCATEGORISED, workspace_id=category_space(session, category.workspace_id)
    )
    if remember_binned:
        for entry in session.scalars(select(Entry).where(Entry.category_id == category.id, Entry.is_deleted.is_(True))):
            entry.binned_category, entry.binned_place = category.name, category.colour_place
    moved = _reassign(session, category.id, fallback.id, filed=False)
    log_action(session, "deleted", "category", category.id, category.name)
    session.delete(category)
    session.commit()
    return {"deleted": True, "moved": moved}


def _reassign(session: Session, from_id: int, to_id: int, filed: bool = True) -> int:
    """Point every entry in one category at another. Returns how many moved.

    Its documents and files go too, or with `filed` False (the category is deleted) are in none, which is
    what an unfiled one is: left naming the row, they refused the whole delete or merge (a foreign key)."""
    for model in Filed.__subclasses__():
        for row in session.scalars(select(model).where(model.category_id == from_id)):
            row.category_id = to_id if filed else None
    entries = list(session.scalars(select(Entry).where(Entry.category_id == from_id)))
    for entry in entries:
        entry.category_id = to_id
    return len(entries)


def mend_broken_bar_names(session) -> int:
    """A category saved with a broken bar for "&" before `category_label`
    mended it (LEDGER L803) is renamed once; a clash merges, as a rename
    does. A clean notebook matches nothing. Returns how many were mended."""
    hit = session.query(Category.id, Category.name).filter(Category.name.contains(BROKEN_BAR)).all()
    for category_id, name in hit:
        rename_category(session, category_id, name)
    if hit:
        session.commit()
    return len(hit)
