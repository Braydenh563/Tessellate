"""The pictures, files and recordings a backup holds (L-general-4645).

A backup was the database alone, so a restore brought back a note and not its picture. Now each
backup has a list beside it (`<backup>.files.json`: the path in the data folder, the file's SHA-256,
size and time), and the bytes are in one store the backups share, `backups/backup-files/`, named by
that hash. The same picture is there once, however many backups name it, and it goes when the last
backup that names it does (`sweep`).

**A hard link, not a copy, where the disk allows it.** The store then takes no room while the file is
still in the notebook, and keeps the bytes when the file is deleted. That is only safe because every
writer here replaces a file (`sealed_files._rewrite`, `atomic_io`) rather than writing into it; the
two that add to one in place are an upload and a recording still arriving, so a file touched in the
last hour is copied, and linked by a later backup. Skill files are always copied: a person edits
those by hand, in place.
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

from tessellate.core import clock, paths
from tessellate.core.backup_read import open_file, readable
from tessellate.core.backup_records import make_private

logger = logging.getLogger(__name__)

STORE = "backup-files"
SUFFIX = ".files.json"
#: The bin of deleted pictures and files goes too, as a deleted note does with the database.
FOLDERS = ("media", "uploads", "recordings", "skills", "undo-bin")
#: Edited by hand, in place, so never linked.
_COPIED = ("skills",)
#: A file younger than this may still be arriving.
SETTLED_SECONDS = 3600
#: Where a restore puts files before the notebook is swapped, and the list of what it has left to do.
STAGING_PREFIX = ".restoring-"
PENDING = "todo.json"
#: The notebook copies a restore works on, beside the live one (`backup.restore_file`, `backup_bundle`).
_HALF_COPIES = (".restore-tmp", ".import-tmp")
_CHUNK = 1024 * 1024
_HASH = re.compile(r"^[0-9a-f]{64}$")

#: `{path in the data folder: [hash, size, mtime_ns]}`
Files = dict[str, list]


def list_path(backup: Path) -> Path:
    return backup.with_name(f"{backup.name}{SUFFIX}")


def store_of(backups: Path) -> Path:
    return backups / STORE


def _object(backups: Path, digest: str) -> Path:
    return store_of(backups) / digest[:2] / digest


def _holds(backups: Path, digest: str, size: int) -> bool:
    try:
        return _object(backups, digest).stat().st_size == size
    except OSError:
        return False


def digest_of(path: Path) -> str:
    found = hashlib.sha256()
    with open(path, "rb") as source:
        while chunk := source.read(_CHUNK):
            found.update(chunk)
    return found.hexdigest()


def read_list(backup: Path) -> Files | None:
    """What a backup's list names, or None for a backup made before there were lists."""
    try:
        data = json.loads(list_path(backup).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict):
        raise ValueError("not a list of files")
    return {rel: row for rel, row in files.items() if _is_row(row)}


def _is_row(row: object) -> bool:
    return isinstance(row, list) and len(row) == 3 and isinstance(row[0], str) and bool(_HASH.match(row[0]))


def _list_or_none(backup: Path) -> Files | None:
    try:
        return read_list(backup)
    except (OSError, ValueError):
        logger.warning("the list of files beside %s could not be read", backup.name.replace("\r", " ").replace("\n", " "))
        return None


def write_list(backup: Path, files: Files) -> None:
    target = list_path(backup)
    partial = target.with_name(f"{target.name}.partial")
    try:
        partial.write_text(json.dumps({"v": 1, "files": files}, separators=(",", ":")), encoding="utf-8")
        make_private(partial)
        os.replace(partial, target)
    except OSError:
        partial.unlink(missing_ok=True)
        raise


def _walk(data_dir: Path) -> Iterator[tuple[str, Path, os.stat_result]]:
    for name in FOLDERS:
        for root, _dirs, names in os.walk(data_dir / name):
            for file_name in names:
                if file_name.startswith(".") or file_name.endswith((".tmp", ".partial", ".part")):
                    continue  # a write that is not finished
                path = Path(root) / file_name
                try:
                    stat = path.stat()
                except OSError:
                    continue  # deleted since the folder was read
                yield path.relative_to(data_dir).as_posix(), path, stat


def _copy_in(source: Path, target: Path) -> str:
    """A checked copy of `source` under its hash's name in `target`'s store; the hash."""
    #: Its owner's alone: a second folder may be one every account of the computer can open.
    store_of(target).mkdir(mode=0o700, parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=store_of(target), prefix=".", suffix=".partial")
    found = hashlib.sha256()
    try:
        with os.fdopen(handle, "wb") as out, open(source, "rb") as plain:
            while chunk := plain.read(_CHUNK):
                found.update(chunk)
                out.write(chunk)
        shutil.copystat(source, name)
        kept = _object(target, found.hexdigest())
        kept.parent.mkdir(exist_ok=True)
        os.replace(name, kept)
    finally:
        Path(name).unlink(missing_ok=True)
    return found.hexdigest()


def _link_in(source: Path, backups: Path, digest: str) -> bool:
    """The store's file as a second name of `source`; False on a disk that has no links."""
    kept = _object(backups, digest)
    kept.parent.mkdir(parents=True, exist_ok=True)
    beside = kept.with_name(f".{digest}.partial")
    try:
        beside.unlink(missing_ok=True)
        os.link(source, beside)
        os.replace(beside, kept)
    except OSError:
        beside.unlink(missing_ok=True)
        return False
    return True


def _same_file(one: Path, stat: os.stat_result) -> bool:
    try:
        other = one.stat()
    except OSError:
        return False
    return (other.st_dev, other.st_ino) == (stat.st_dev, stat.st_ino)


def _may_link(rel: str, stat: os.stat_result) -> bool:
    return not rel.startswith(_COPIED) and clock.utc().timestamp() - stat.st_mtime > SETTLED_SECONDS


def _keep_one(rel: str, path: Path, stat: os.stat_result, backups: Path, was: list | None) -> list:
    """One file in the store, and its row. `was` is its row in the backup before, so a file that
    has not changed is not read again."""
    seen = [stat.st_size, stat.st_mtime_ns]
    linkable = _may_link(rel, stat)
    if was is not None:
        kept = _object(backups, was[0])
        if was[1:] == seen and _holds(backups, was[0], stat.st_size):
            if linkable and not _same_file(kept, stat):
                _link_in(path, backups, was[0])  # copied while it was new: one set of bytes from now on
            return was
        if was[1:] != seen and _same_file(kept, stat):
            #: Something outside the app wrote into the file, and into the older backup's copy with it:
            #: those are not the bytes that backup names.
            kept.unlink(missing_ok=True)
    if linkable:
        digest = digest_of(path)
        if _holds(backups, digest, stat.st_size) or _link_in(path, backups, digest):
            return [digest, *seen]
    return [_copy_in(path, backups), *seen]


def collect(data_dir: Path, backups: Path, known: Files) -> tuple[Files, int]:
    """Every file of the notebook in the store: the list, and how many could not be kept."""
    files: Files = {}
    missing = 0
    full = False
    for rel, path, stat in _walk(data_dir):
        if full and not _may_link(rel, stat) and rel not in known:
            missing += 1  # no room for a copy: said once, not tried for each
            continue
        try:
            files[rel] = _keep_one(rel, path, stat, backups, known.get(rel))
        except FileNotFoundError:
            continue  # deleted while the backup ran
        except OSError as exc:
            missing += 1
            full = full or exc.errno == errno.ENOSPC
            logger.warning("a file could not be kept with the backup: %s", exc.strerror or type(exc).__name__)
    return files, missing


def total_bytes(files: Files) -> int:
    """What a list's files weigh, each one once."""
    return sum({row[0]: int(row[1]) for row in files.values()}.values())


def copy_to(backup: Path, target: Path) -> None:
    """The files of `backup` in another folder's store too, only those it lacks. Raises OSError."""
    files = _list_or_none(backup)
    if files is None:
        return
    write_list(target / backup.name, files)
    for digest, size, _at in files.values():
        source = _object(backup.parent, digest)
        if not _holds(target, digest, size) and source.is_file():
            _copy_in(source, target)


def forget(backup: Path) -> None:
    list_path(backup).unlink(missing_ok=True)


def lists_in(backups: Path) -> list[Path]:
    """The backups in a folder that have a list."""
    return [p.with_name(p.name.removesuffix(SUFFIX)) for p in sorted(backups.glob(f"*{SUFFIX}"), reverse=True)]


def sweep(backups: Path) -> int:
    """Delete what no backup in the folder names any more. One list that cannot be read stops it:
    a file kept too long is a smaller loss than one deleted that a backup still needs."""
    store = store_of(backups)
    named: set[str] = set()
    for backup in lists_in(backups):
        if not backup.is_file():
            if clock.utc().timestamp() - list_path(backup).stat().st_mtime > SETTLED_SECONDS:
                forget(backup)  # its backup was deleted by hand, or never finished
                continue
        try:
            named.update(row[0] for row in (read_list(backup) or {}).values())
        except (OSError, ValueError):
            logger.warning("no stored files were cleared: the list beside %s could not be read", backup.name)
            return 0
    gone = 0
    for path in store.glob("*/*"):
        if path.name in named or not (_HASH.match(path.name) or path.name.endswith(".partial")):
            continue
        try:
            path.unlink()
            gone += 1
        except OSError:
            continue  # in use (a scanner): the next sweep takes it
    for stray in store.glob(".*.partial"):
        try:
            if clock.utc().timestamp() - stray.stat().st_ctime > SETTLED_SECONDS:
                stray.unlink()
        except OSError:
            continue
    return gone


def space(backups: Path) -> dict[str, int]:
    """What the store weighs, and how much of that is only there (the rest is the notebook's own files)."""
    kept = alone = 0
    for path in store_of(backups).glob("*/*"):
        try:
            stat = path.stat()
        except OSError:
            continue
        kept += stat.st_size
        alone += stat.st_size if stat.st_nlink < 2 else 0
    return {"files_bytes": kept, "only_in_backups_bytes": alone}


#: Where each kind of file is kept, and the column that names it.
_NAMED = (("media", "media_uploads", "filename"), ("uploads", "attachments", "stored_name"), ("recordings", "recordings", "filename"))


def named_by(plain_db: Path, whole: bool = False) -> set[str]:
    """The files a notebook's rows name, as paths in the data folder. A table an older notebook lacks names none.
    `whole`: raises for a table that is there and cannot be read, instead of naming fewer."""
    found: set[str] = set()
    with closing(open_file(plain_db)) as connection:
        for folder, table, column in _NAMED:
            try:
                rows = connection.execute(f"SELECT {column} FROM {table}").fetchall()  # noqa: S608  # fixed names
            except sqlite3.Error as exc:
                if whole and "no such" not in str(exc):
                    raise
                continue
            found.update(f"{folder}/{name}" for (name,) in rows if isinstance(name, str) and name)
    return found


def _binned(data_dir: Path) -> dict[str, Path]:
    """The bytes of deleted files, by the path they had: an old backup may name one."""
    found: dict[str, Path] = {}
    for record in (data_dir / "undo-bin").glob("*/stash.json"):
        try:
            data = json.loads(record.read_text(encoding="utf-8"))
            if data["kind"] == "stray":  # one no row named (`selfcheck.stray_files`)
                found[data["payload"]["path"]] = record.with_name("file-0")
                continue
            row = data["payload"]["row"]
            folder, name = ("media", row["filename"]) if data["kind"] == "media" else ("uploads", row["stored_name"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        found[f"{folder}/{name}"] = record.with_name("file-0")
    return found


def _elsewhere(needed: set[str], folder: Path, data_dir: Path) -> dict[str, tuple[Path, list | None]]:
    """The `needed` files the other backups hold, then the ones only the bin does."""
    found: dict[str, tuple[Path, list | None]] = {}
    for other in lists_in(folder):
        for rel, row in (_list_or_none(other) or {}).items():
            if rel in needed and rel not in found and _holds(folder, row[0], row[1]):
                found[rel] = (_object(folder, row[0]), row)
    for rel, held in _binned(data_dir).items():
        if rel in needed and rel not in found and held.is_file():
            found[rel] = (held, None)
    return found


def sources(backup: Path, plain_db: Path, data_dir: Path) -> tuple[dict[str, tuple[Path, list | None]], list[str]]:
    """Where each file a restore of `backup` needs is now: `{path: (its bytes, its row)}`, and the
    ones nobody has. A backup from before the lists has none of its own, so what its notebook names
    is looked for in the notebook now, in the other backups and in the bin."""
    folder = backup.parent
    own = _list_or_none(backup) or {}
    found: dict[str, tuple[Path, list | None]] = {}
    for rel, row in own.items():
        if _holds(folder, row[0], row[1]):
            found[rel] = (_object(folder, row[0]), row)
    needed = named_by(plain_db) - set(found)
    if needed:
        found.update(_elsewhere(needed, folder, data_dir))
    lost = [rel for rel in sorted((needed | set(own)) - set(found)) if not _is_here(data_dir, rel)]
    #: A file the notebook has now under that name, when the backup does not say which bytes it held.
    borrowed = [rel for rel in found if rel not in own and _is_here(data_dir, rel)]
    return {rel: at for rel, at in found.items() if rel not in borrowed}, lost


def brings(backup: Path, data_dir: Path) -> dict[str, int | None]:
    """What a restore of this backup does for files: `held` in its list (None for a backup from before
    there were lists), and how many it names that are nowhere any more (`lost`)."""
    own = _list_or_none(backup)
    try:
        with readable(backup) as plain:
            _found, lost = sources(backup, plain, data_dir)
    except (OSError, sqlite3.DatabaseError):
        return {"held": None, "lost": 0}  # the counts beside this say the file cannot be read
    return {"held": None if own is None else len(own), "lost": len(lost)}


def _inside(data_dir: Path, rel: str) -> Path | None:
    """Where `rel` is in the notebook's folders, or None for a path that is not in one."""
    parts = Path(rel.replace("\\", "/")).parts
    if len(parts) < 2 or parts[0] not in FOLDERS:
        return None
    try:
        return paths.contained(data_dir / parts[0], str(Path(*parts[1:])))
    except paths.OutsideFolder:
        return None


def _is_here(data_dir: Path, rel: str) -> bool:
    live = _inside(data_dir, rel)
    return live is not None and live.is_file()


def _already(live: Path, row: list | None) -> bool:
    if row is None:
        return False
    try:
        stat = live.stat()
        return stat.st_size == row[1] and (stat.st_mtime_ns == row[2] or digest_of(live) == row[0])
    except OSError:
        return False


@contextlib.contextmanager
def staging(data_dir: Path, db_path: Path) -> Iterator[Path]:
    """A folder on the notebook's own disk, so putting a file in its place is a rename. It stays when the
    notebook was swapped and a file still waits in it (`finish_interrupted` puts that back)."""
    data_dir.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX, dir=data_dir))
    try:
        yield folder
    finally:
        if not _waiting(folder, data_dir, db_path):
            _drop(folder)


def _drop(folder: Path) -> None:
    #: The list first: a folder half removed must never read as one to finish.
    with contextlib.suppress(OSError):
        (folder / PENDING).unlink(missing_ok=True)
    shutil.rmtree(folder, ignore_errors=True)


def _promised(folder: Path, db_path: Path) -> list | None:
    """The rows of the folder's list when the live notebook is the one it was written for, else None."""
    try:
        todo = json.loads((folder / PENDING).read_text(encoding="utf-8"))
        return list(todo["files"]) if todo["db"] == _identity(db_path) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None  # no list: it was killed while unpacking, with the notebook untouched


def _waiting(folder: Path, data_dir: Path, db_path: Path) -> list[tuple[Path, Path]]:
    rows = [(folder / Path(name).name, _inside(data_dir, rel)) for name, rel in _promised(folder, db_path) or []]
    return [(held, target) for held, target in rows if target and held.is_file()]


@contextlib.contextmanager
def past_the_swap(folder: Path, db_path: Path) -> Iterator[None]:
    """Round the step that swaps the notebook: once it is the restored one its files follow it, so a
    failure after that is logged and the restore goes on. Before it, the failure is raised."""
    try:
        yield
    except Exception:
        if _promised(folder, db_path) is None:
            raise
        logger.warning("the restore went on after its swap", exc_info=True)


def stage(found: dict[str, tuple[Path, list | None]], data_dir: Path, into: Path) -> tuple[list[tuple[Path, Path]], list[str]]:
    """What a restore has to put back, ready beside the live folders: `([(held, where it goes)], damaged)`.
    Nothing live is touched, so a full disk here is a refusal."""
    staged: list[tuple[Path, Path]] = []
    damaged: list[str] = []
    for rel, (source, row) in found.items():
        target = _inside(data_dir, rel)
        if target is None or _already(target, row):
            continue
        if row is not None and digest_of(source) != row[0]:
            damaged.append(rel)
            continue
        held = into / str(len(staged))
        try:
            if rel.startswith(_COPIED):
                raise OSError(errno.EMLINK, "copied")
            os.link(source, held)
        except OSError:
            shutil.copy2(source, held)
        staged.append((held, target))
    return staged, damaged


def _identity(path: Path) -> list[int]:
    stat = path.stat()
    return [stat.st_ino] if stat.st_ino else [0, stat.st_size, stat.st_mtime_ns]


def _rel(target: Path, data_dir: Path) -> str:
    """The path in the data folder of a file under one of `FOLDERS` (one may be a link to another drive)."""
    for name in FOLDERS:
        root = (data_dir / name).resolve()
        if target.is_relative_to(root):
            return f"{name}/{target.relative_to(root).as_posix()}"
    return target.name


def refuse_unkept(staged: list[tuple[Path, Path]], safety: Path, data_dir: Path) -> None:
    """The safety copy taken before a restore must hold every live file the restore writes over, or
    there is no way back to it: an OSError, with nothing changed."""
    held = _list_or_none(safety) or {}
    for _held, target in staged:
        if target.is_file() and _rel(target, data_dir) not in held:
            raise OSError(errno.ENOSPC, "the files it would replace could not be kept first, so nothing was changed")


def promise(staged: list[tuple[Path, Path]], into: Path, data_dir: Path, new_db: Path) -> None:
    """Written just before the notebook is swapped: which file goes where, once `new_db` is the
    notebook. A process killed between the two is finished by `finish_interrupted`."""
    rows = [[held.name, _rel(target, data_dir)] for held, target in staged]
    (into / PENDING).write_text(json.dumps({"db": _identity(new_db), "files": rows}), encoding="utf-8")


def move_in(held: Path, target: Path) -> None:
    """Put one file in its place. A folder on another drive (a mounted `uploads/`) takes no rename from this
    one, so the file is copied beside its target first: the live one is whole until the last step."""
    try:
        os.replace(held, target)
        held.unlink(missing_ok=True)  # two names of one file: the rename does nothing
        return
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
    beside = target.with_name(f"{STAGING_PREFIX}{held.name}")
    try:
        shutil.copy2(held, beside)
        os.replace(beside, target)
    finally:
        beside.unlink(missing_ok=True)


def place(staged: list[tuple[Path, Path]]) -> tuple[int, int]:
    """Move the checked files over the live folders: (placed, not placed). The notebook is already
    the restored one here, so a file that will not go in is counted, stays where it is held, and the rest go on."""
    placed = 0
    for held, target in staged:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            move_in(held, target)
            placed += 1
        except OSError as exc:
            logger.warning("A restored file could not be put back: %s", type(exc).__name__)
    return placed, len(staged) - placed


def held_said(waiting: int) -> str:
    """What a restore's answer says of the files `place` could not put back, or "" with none."""
    if not waiting:
        return ""
    some = "1 file is" if waiting == 1 else f"{waiting} files are"
    return f"{some} in use by another program and will be put back the next time Tessellate starts."


def finish_interrupted(data_dir: Path, db_path: Path) -> int | None:
    """At start: a restore killed after the notebook was swapped still has files to put back, and one
    killed before it has none. Its folder goes, unless another program still holds a file open: the next
    start tries that one again. How many files were put back, or None when there was nothing to do."""
    db_path = Path(db_path)
    for name in _HALF_COPIES:
        for side in ("", "-wal", "-shm", "-journal"):
            with contextlib.suppress(OSError):
                db_path.with_name(f"{db_path.name}{name}{side}").unlink(missing_ok=True)
    done = None
    for folder in sorted(Path(data_dir).glob(f"{STAGING_PREFIX}*")):
        if _promised(folder, db_path) is not None:
            placed, left = place(_waiting(folder, data_dir, db_path))
            if placed or not left:
                done = (done or 0) + placed
            if left:
                continue
        _drop(folder)
    if done is not None:
        logger.info("a restore that was cut short is finished: %s files put back", done)
    return done
