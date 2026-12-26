"""A folder import's parts: which folders it may read, what is already in, the walk's Stop and its activity line.

Moved out of api/routes_settings_transfer.py (the 800-line bar, L624), which imports them under the same names.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from tessellate.entry import provenance
from tessellate.core import deps, jobs
from tessellate.core.database import utcnow
from tessellate.entry import frontmatter_keys, manager, properties
from tessellate.entry.export_folder import BIN_FOLDER
from tessellate.repo import notes as notes_repo


def _import_roots() -> list[str]:
    """The folders a directory import may read from, as real paths."""
    roots = []
    for candidate in (Path.home(), deps.get_config().data_dir):
        try:
            roots.append(os.path.realpath(candidate))
        except OSError:
            continue
    return roots


def _under_root(real: str, root: str) -> bool:
    """Is the real path `real` the folder `root` or somewhere inside it?"""
    return real == root or real.startswith(root.rstrip(os.sep) + os.sep)


def _import_root_for(real: str) -> str:
    """The import root `real` lies in (separator-aware), or "" for none."""
    for root in _import_roots():
        if _under_root(real, root):
            return root
    return ""


def _inside(root: Path, f: Path) -> bool:
    """Does `f`, symlinks followed, still lie inside `root`?

    The walk below reads every `.md` under the chosen folder, and a symlink
    inside it can point anywhere: `innocent.md -> ~/.ssh/config.md`, or a
    linked folder. The folder was checked; what it links to was not, so
    each file is checked by where it resolves.
    """
    real = os.path.realpath(f)
    return _under_root(real, os.path.realpath(root)) and os.path.isfile(real)


#: Stands for "this path is a private note": matched without its text.
_PRIVATE = object()


def as_kept(body: str) -> str:
    """A file's text as its note keeps it: a `title:` in the block becomes its heading at save (`lift_title`), so a file
    compared word for word was new every time, and importing it again made a second note."""
    return properties.lift_title(body).strip()


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _already_imported(session) -> dict:  # noqa: ANN001
    """Every live note that came from a vault file: its path in the vault ->
    the hashes of its text, or `_PRIVATE` when its text is encrypted."""
    known: dict = {}
    for stored, content, private in notes_repo.source_texts(session):
        path = provenance.path_key(stored)
        if private:
            known[path] = _PRIVATE
        elif known.get(path) is not _PRIVATE:
            known.setdefault(path, set()).add(_text_hash((content or "").strip()))
    return known


def _directory_import_detail(imported: int, already: int, skipped: int, skipped_oversize: int, limit: int) -> str:
    """The activity line a folder import leaves: what came in, what was
    already in, and what was skipped and why."""
    detail = f"markdown dir x{imported}"
    if already:
        detail += f", {already} already in"
    if skipped:
        detail += f", skipped {skipped}"
        if skipped_oversize:
            detail += f" ({skipped_oversize} over {limit // (1024 * 1024)} MB)"
    return detail


def _until_stopped(files):  # noqa: ANN001, ANN202
    """The walk, ended between files once Stop is pressed (L-world-class-66):
    what came in stays, and running the import again finishes the rest."""
    for f in files:
        if jobs.stop_requested():
            return
        yield f


def _was_binned(relative: str) -> bool:
    """The export puts what was in the bin in a folder of its own."""
    return BIN_FOLDER in relative.split("/")[:-1]


def _already_in(session, known: dict, meta: dict, body: str, relative: str) -> bool:  # noqa: ANN001
    """This file is a note already: by its path and text (`known`), by its path alone when that note is private, or
    as your own export come back (L-general-660)."""
    seen, text = known.get(relative) or known.get(provenance.hidden_path(relative)), as_kept(body)
    if seen is not None and (seen is _PRIVATE or _text_hash(text) in seen):
        return True
    return frontmatter_keys.is_own_note(session, meta.get("created"), text, _was_binned(relative))


def _bin_again(session, entry) -> None:  # noqa: ANN001
    """A note the export had in its bin folder goes back to the bin, not among the notes. Does not commit."""
    if not _was_binned(entry.source_path or ""):
        return
    entry.is_deleted, entry.deleted_at = True, utcnow()
    after = {"is_deleted": True, "deleted_at": entry.deleted_at.isoformat()}
    payload = {"before": {"is_deleted": False, "deleted_at": None}, "after": after}
    manager.log_action(session, "deleted", "entry", entry.id, payload=payload)
