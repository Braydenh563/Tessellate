"""Importing a folder of notes: which folders may be read, the background run, and what an imported file becomes.

The upload route (`api/routes_settings_transfer.import_markdown`) makes its notes the same way, so the frontmatter
reader, the note from a file and the link pass are here for both. Here rather than with the routes because the
job store names the run (`core/jobstore.HANDLERS["import"]`), and `core` reaches no route.
"""

from __future__ import annotations

import hashlib
import logging
import os
import posixpath
from pathlib import Path

from sqlalchemy.orm import Session

from tessellate.core import clock, config, deps, jobruns, jobs
from tessellate.core.database import utcnow
from tessellate.entry import app_import, frontmatter_keys, import_bin, manager, manager_wiki, people, properties, provenance, task_dates
from tessellate.entry.cleantext import import_path
from tessellate.entry.export_folder import BIN_FOLDER
from tessellate.entry.import_folders import kept_folder
from tessellate.entry.tagnames import inline_tags, normalise_tags
from tessellate.repo import notes as notes_repo
from tessellate.repo import reminders as reminder_repo

MAX_IMPORT_BYTES = 1024 * 1024  # a single markdown note, not a novel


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


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def already_imported(session) -> dict:  # noqa: ANN001
    """Every live note that came from a vault file: its path in the vault ->
    the hashes of its text, or `_PRIVATE` when its text is encrypted."""
    known: dict = {}
    for stored, content, private in notes_repo.source_texts(session):
        path = provenance.path_key(stored)
        if private:
            known[path] = _PRIVATE
        elif known.get(path) is not _PRIVATE:
            known.setdefault(path, set()).add(text_hash((content or "").strip()))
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


def as_kept(body: str) -> str:
    """A file's text as its note keeps it: a `title:` in the block becomes its heading at save (`lift_title`), so a file
    compared word for word was new every time, and importing it again made a second note."""
    return properties.lift_title(body).strip()


def already_in(session, known: dict, meta: dict, body: str, relative: str) -> bool:  # noqa: ANN001
    """This file is a note already: by its path and text (`known`), by its path alone when that note is private, or
    as your own export come back (L-general-660)."""
    seen, text = known.get(relative) or known.get(provenance.hidden_path(relative)), as_kept(body)
    if seen is not None and (seen is _PRIVATE or text_hash(text) in seen):
        return True
    return frontmatter_keys.is_own_note(session, meta.get("created"), text, _was_binned(relative))


def by_markdown(session, source: str, notes: list) -> set[str]:  # noqa: ANN001
    """The vault pages Import files or a folder import already made notes of, by their path and words: those runs
    remember the bare path, not `obsidian:<path>`, so the same vault read as one would double every note."""
    if source != "obsidian":
        return set()
    known = already_imported(session)
    return {n.key for n in notes if n.as_file and already_in(session, known, *n.as_file, import_path(n.key, "imported.md"))}


def _bin_again(session, entry) -> None:  # noqa: ANN001
    """A note the export had in its bin folder goes back to the bin, not among the notes. Does not commit."""
    if not _was_binned(entry.source_path or ""):
        return
    entry.is_deleted, entry.deleted_at = True, utcnow()
    after = {"is_deleted": True, "deleted_at": entry.deleted_at.isoformat()}
    payload = {"before": {"is_deleted": False, "deleted_at": None}, "after": after}
    manager.log_action(session, "deleted", "entry", entry.id, payload=payload)


def _exported_created(values: list[str] | None):
    """The `created:` the export wrote, as the naive UTC the database holds,
    or None when it is absent, unreadable, or in the future (a vault from
    elsewhere may use any date format; only a clean past ISO stamp is trusted)."""
    from datetime import datetime

    if not values:
        return None
    try:
        parsed = datetime.fromisoformat(values[0].strip())
    except ValueError:
        return None
    parsed = clock.naive_utc(parsed)
    return parsed if parsed <= clock.utc().replace(tzinfo=None) else None


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """(metadata, content). `category` and `tags` become the note's own
    fields; `created` and `updated` are the export's and are dropped; every
    other key stays at the top of the note as its properties (KG4), lines
    as written, so an imported vault keeps them. Imports must never eat
    someone's text."""
    end = properties.block_end(text)
    if not end:
        return {}, text
    found, body = properties.split(text)
    meta: dict = {}
    if found.get("category"):
        meta["category"] = found["category"][0]
    if "tags" in found:
        meta["tags"] = [t for t in found["tags"] if t]
    # What this app's own export wrote (audit 2026-10-10, item 1): a note
    # exported and imported again kept its words and lost its date and pin,
    # so the timeline reshuffled to "everything today".
    stamp = _exported_created(found.get("created"))
    if stamp is not None:
        meta["created"] = stamp
    for flag in ("pinned", "private"):
        if (found.get(flag) or [""])[0].lower() == "true":
            meta[flag] = True
    meta.update(frontmatter_keys.exported_memberships(found))
    kept = frontmatter_keys.unexported_lines(text[:end])
    body = body.lstrip("\n")
    if any(line.strip() for line in kept):
        return meta, "---\n" + "\n".join(kept) + "\n---\n" + body
    return meta, body


def validated_import_directory(path_value: str) -> Path:
    """The one place `import_directory`'s request path is turned into a
    real, checked filesystem path, both the route and the background job
    it schedules use this, and both pass its *return value* on, never the
    original string.

    CodeQL flags the raw `req.path` reaching file I/O as "uncontrolled
    data used in a path expression", correct about the data flow, but
    this route's whole job is letting the already-authenticated owner of
    this single-user, local-only notebook pick any folder on their own
    machine to import from (the Obsidian-vault-import feature). There is
    no narrower base directory to confine it to without breaking that.
    What this *can* do, and didn't before: reject a null byte outright
    (the one thing no legitimate path contains), confirm the path
    genuinely resolves to an existing directory before anything reads
    from it, and, the part a first pass at this missed, make sure the
    resolved, checked `Path` is what actually gets used downstream rather
    than the original unchecked string living on past this function.
    """
    if not path_value or "\x00" in path_value:
        raise ValueError("That folder path is not valid.")
    # Normalised with `realpath` and confined by a prefix test before the
    # disk is touched at all: the form CodeQL's path-injection query knows
    # as a guard (a `Path.resolve(strict=True)` first is itself a read of
    # an unchecked path, and `is_relative_to` is not recognised).
    # The guard is spelled out here rather than behind a helper: CodeQL only
    # counts a `startswith` that sits in the same function as the read.
    real = os.path.normpath(os.path.realpath(path_value))
    root = _import_root_for(real)
    if not root or not real.startswith(root):
        raise ValueError("Outside the folders an import may read")
    p = Path(real)
    if not p.is_dir():
        raise ValueError("That folder path is not valid.")
    # **Inside home or the data folder, judged after `resolve`** (WORLD_CLASS
    # _PLAN §12, S3). "There is no narrower base directory" above was written
    # for the owner at their own keyboard; for anyone holding a token over a
    # network, this route was a read of any folder the server can see. Home
    # is where a vault lives; the data folder is where the app itself puts
    # things. Checked on the resolved path, so a symlink in home that points
    # at `/etc` is judged by where it lands, not by where it sits.
    return p


def link_imported(session: Session, entries: list, source: str = "") -> None:
    """Join up the `[[wiki links]]` an import brought in, both ways.

    After every file is a note, so a link to a file later in the same batch
    resolves (`sync_wiki_links` only links names that exist), and
    `resolve_links_to` links notes already here that named one of the new
    ones. Before this, an imported vault had no links at all until each note
    was saved again (tests/test_import_markdown_links.py)."""
    if source == "memorymap":  # a notebook folder brings its own links; a vault's are its [[names]]
        return
    for entry in entries:
        manager_wiki.sync_wiki_links(session, entry)
        manager_wiki.resolve_links_to(session, entry)
        people.sync(session, entry)
    session.commit()


def run_directory_import(directory_path: str):
    """The background task (`core/jobstore.HANDLERS["import"]`): the import, recorded as the last "import" run
    (INBOX 438), because a 202 Accepted answers nobody about how it went."""
    with jobruns.job_run("import", origin="you") as run:
        _import_directory_files(directory_path, run)
    jobs.check_stop()  # the row ends cancelled when Stop cut the walk short


def _vault_file(p: Path, f: Path):
    """(meta, body, relative path) of one vault file, or "oversize" or "empty" when it is skipped."""
    #: `import_markdown` (the upload path just below) has always capped a file at `MAX_IMPORT_BYTES` before
    #: reading it; this path read whole files with no ceiling, so a multi-gigabyte `.md` dropped into the vault
    #: by mistake was read into memory in full. `stat()` first and reuse the same constant, so a directory
    #: import can't be a bigger attack surface than the upload form next to it.
    if f.stat().st_size > MAX_IMPORT_BYTES:
        return "oversize"
    meta, body = parse_frontmatter(f.read_text(encoding="utf-8"))
    if not body.strip():
        return "empty"
    try:
        relative = f.relative_to(p).as_posix()[:500]
    except ValueError:
        relative = f.name[:500]
    return meta, body, relative


def note_from_bin(session: Session, waiting: import_bin.Waiting, meta: dict, body: str, relative: str):
    """The note this file made before, out of the Bin again; None when there is none that says the same."""
    entry = None if _was_binned(relative) else waiting.note(relative, body, private=bool(meta.get("private")))
    if entry is None:
        return None
    manager.restore_entry(session, entry)
    import_bin.reminders(session, entry, task_dates.reminders(body, config.user_now(deps.get_config()))[0])
    session.commit()
    deps.store_quietly(session, entry)
    return entry


def note_from_vault_file(session: Session, meta: dict, body: str, relative: str, folder: str = ""):
    #: **The file's own text, unchanged.** An earlier attempt at this prepended `# <filename>` so the note
    #: would carry its vault name: and three existing tests caught it, rightly: an importer that edits what it
    #: imports is a data-loss bug waiting to be reported, and a note has no separate title, its opening words
    #: *are* its name. The filename is preserved on `source_path` instead, where `find_by_wiki_name` reads it,
    #: so `[[wiki links]]` resolve without a single character of the note changing.
    kept = kept_folder(folder)  # where the vault kept it, when the note does not say (L-general-4632)
    entry = manager.create_entry(
        session,
        body.strip(),
        category_name=meta.get("category") or kept or manager.UNCATEGORISED,
        tags=normalise_tags([*(meta.get("tags") or []), *inline_tags(body)]),
        ai_confidence=100 if meta.get("category") else app_import.SOURCE_CONFIDENCE if kept else 0,
        commit=False,
    )
    #: Relative to the vault root, never absolute, see `Entry.source_path`. `as_posix` so a vault imported on
    #: Windows and one imported on Linux group identically.
    entry.source_path = relative
    if meta.get("category"):
        entry.user_filed = True  # the file said where it belongs
    frontmatter_keys.keep_exported_state(session, entry, meta)
    #: One commit for the note and what it is known by: a note saved without its path came in twice when the run was
    #: cut off there and done again (L-world-class-922 closed most of that gap, audit 1222 the rest).
    _bin_again(session, entry)
    if not (entry.is_deleted or entry.is_private):
        for due in task_dates.reminders(body, config.user_now(deps.get_config()))[0]:
            reminder_repo.create(session, entry_id=entry.id, **due)
    frontmatter_keys.commit_sealed(session, meta, entry)
    deps.store_quietly(session, entry)
    return entry


def _finish_directory_import(session: Session, run: "jobruns.Run", made: list, n: dict) -> None:
    #: The importer runs as a background task (202 Accepted, no synchronous response), so a skipped file has
    #: nowhere to be reported except this activity-log line: unlike `import_markdown`, which hands its skip
    #: list back in the response body, this is the only place the count and the reason reach anyone. Firing on
    #: `skipped` too, not just `imported`, matters: a directory whose files were all oversize used to leave no
    #: trace at all, imported stayed 0 and the whole run vanished silently.
    link_imported(session, made)
    if not (n["imported"] or n["skipped"] or n["already"]):
        run.result = "no markdown files found in that folder"
        return
    manager.log_action(session, "imported", "data", detail=_directory_import_detail(n["imported"], n["already"], n["skipped"], n["oversize"], MAX_IMPORT_BYTES))
    session.commit()
    run.result = (
        f"imported {n['imported']} note{'' if n['imported'] == 1 else 's'} from a folder"
        + (f", {n['already']} already in" if n["already"] else "")
        + (f", skipped {n['skipped']}" if n["skipped"] else "")
    )
    #: A whole vault arriving at once is exactly the "large change"
    #: the rebuild suggestion exists for, see `mark_index_stale`.
    if n["imported"] > 0:
        deps.mark_index_stale(n["imported"])


def _import_directory_files(directory_path: str, run: "jobruns.Run"):
    try:
        p = validated_import_directory(directory_path)
    except ValueError:
        run.fail("That folder is not inside your home folder or the data folder.")
        return
    with deps.get_db().session() as session:
        n = dict.fromkeys(("imported", "skipped", "oversize", "already"), 0)
        made = []
        known, waiting = already_imported(session), import_bin.Waiting(session)
        for f in _until_stopped(p.rglob("*.md")):
            named = f.name
            if not _inside(p, f):
                n["skipped"] += 1
                continue
            try:
                got = _vault_file(p, f)
                if isinstance(got, str):
                    n["skipped"] += 1
                    n["oversize"] += got == "oversize"
                    continue
                meta, body, relative = got
                named = "a private note" if meta.get("private") else f.name  # its name is its words
                #: **Running it again is safe** (SEC-10, audit 2026-10-05): a file whose path in the vault and
                #: whose text are already a note is passed over, so "import again" finishes an import that was
                #: cut off instead of doubling what got in. A note made private since is matched on its path
                #: alone: its text is encrypted, and a second, readable copy is the one thing an import must
                #: never make of it.
                if already_in(session, known, meta, body, relative):
                    n["already"] += 1
                    continue
                if frontmatter_keys.locked_out(meta):
                    logging.getLogger("tessellate.import").warning("skipped %s", frontmatter_keys.LOCKED_PRIVATE)
                    n["skipped"] += 1
                    continue
                made.append(note_from_bin(session, waiting, meta, body, relative)
                            or note_from_vault_file(session, meta, body, relative, posixpath.dirname(relative)))
                n["imported"] += 1
                known.setdefault(relative, set()).add(text_hash(as_kept(body)))
                if n["imported"] % 50 == 0:
                    session.commit()
            except Exception:
                # Counted on the activity line below, and now said: which
                # file, and why. A skip used to be a number with no reason.
                logging.getLogger("tessellate.import").warning(
                    "skipped %s while importing a folder", named, exc_info=True
                )
                n["skipped"] += 1
                #: A failed flush leaves the session refusing every later
                #: statement until it is rolled back, so one bad file used to
                #: end the import for every file after it (SEC-10). Each note
                #: before it is already committed by `create_entry`.
                session.rollback()
        _finish_directory_import(session, run, made, n)
