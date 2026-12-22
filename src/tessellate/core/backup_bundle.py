"""The whole notebook as one file, optionally sealed with one password.

`GET /export/backup` has long written a zip (the database snapshot plus
`media/` and `uploads/`); nothing could read it back, so the "full backup"
was a file the app could not use (BACKLOG 115 row 10). This module is both
halves: `build_zip` makes it, `restore_zip` takes one in, and
`encrypt_file`/`decrypt_file` wrap the same zip in a `.mmenc` container.

The container reuses `core/crypto.py`'s scrypt key derivation and AES-GCM,
in chunks, because a notebook with attachments can be gigabytes and the
single-shot form would hold all of it, twice, in memory:

  MAGIC | salt (16) | nonce prefix (8) | chunk 0 | chunk 1 | ...

Each chunk is AES-GCM of up to `CHUNK_BYTES` of the zip under a nonce of the
prefix and the chunk's counter, with one byte of associated data saying
whether it is the last. That byte is what makes a file cut at a chunk
boundary fail instead of reading as a shorter valid one; every other kind
of damage fails the chunk's own tag. A wrong password fails the first chunk
the same way, and the message says "password", which is the likelier cause.
"""

from __future__ import annotations

import errno
import json
import logging
import os
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from tessellate.core import backup, crypto, diskspace, zipread

logger = logging.getLogger(__name__)

MAGIC = b"MMBK1\n"
CHUNK_BYTES = 1024 * 1024
_TAG_BYTES = 16
_PREFIX_BYTES = 8
#: The folders of the data directory a bundle carries besides the database:
#: every folder of the person's own content. `recordings` (a meeting's audio,
#: `core/recordings.py`) and `skills` (skill files, `ai/skill_folder.py`) were
#: missing, so a restore onto a new machine lost both (L-general-447).
#: `backups` stays out: a backup of the backups doubles every zip.
_FOLDERS = ("media", "uploads", "recordings", "skills")
#: A zip that claims more than this once unpacked is refused before anything
#: is written (a zip bomb, or a notebook this app was never going to hold).
MAX_UNPACKED_BYTES = 64 * 1024**3
#: Bytes are bounded by the sum above (zipfile stops a member at its declared
#: size), but not the number of files: a zip of a million empty entries fills
#: the folder's inodes (audit 1028 K14). A real notebook has thousands.
MAX_ENTRIES = 200_000
#: A settings file is a few KB; anything larger is not one.
MAX_PREFERENCES_BYTES = 4 * 1024 * 1024
#: Where a restore unpacks the zip's files before the notebook is swapped.
STAGING_PREFIX = ".restoring-"


#: The settings file inside the zip. Audit 2026-10-10 (item 1): the bundle
#: carried the database and the files but not `preferences.json`, so a restore
#: onto a new machine came back with every note and none of the settings (model,
#: timezone, dashboard layout, templates, skills).
DB_MEMBER = "tessellate.db"
#: A zip made before the rename holds the old name; both restore.
DB_MEMBERS = (DB_MEMBER, "memorymap.db")  # brand: keep


def _db_member(names: list[str]) -> str | None:
    return next((name for name in DB_MEMBERS if name in names), None)


PREFERENCES_MEMBER = "preferences.json"
#: Settings a backup never carries. `llm_api_key` would sit in plain text in an
#: unsealed zip; the other two describe the machine or the sign-in, and a
#: restore must not be the thing that turns sign-in off or points the export
#: folder at a path that exists only on the old computer.
#: The tool keys and tool servers are this computer's doors: a zip that carried
#: them let a tool taken back in again (w-security-1222).
_NOT_BACKED_UP = frozenset(
    {
        "llm_api_key",
        "hf_token",
        "ask_password_on_open",
        "export_save_dir",
        "mcp_token",
        "mcp_clients",
        "mcp_oauth_clients",
        "mcp_servers",
    }
)
#: Settings a restore leaves as they are on this computer (audit 1028 K9):
#: each one decides where notes may be sent or what code may run, and a zip
#: from someone else must not point the model at their server, turn off
#: "keep the AI on this machine", or switch on updates and web search. They
#: are written in the backup (so an older app still reads it) but not applied.
KEPT_ON_RESTORE = frozenset(
    {
        "llm_base_url",
        "local_only_ai",
        "offline_lock",
        "searxng_url",
        "web_search_enabled",
        "update_check_enabled",
        "auto_update_enabled",
        "autonomous_tasks_enabled",
        # SEC-A1: this computer's own folder, model download, update and window settings.
        "backup_copy_dir",
        "voice_model",
        "tools_enabled",
        "mcp_writes_enabled",
        "update_channel",
        "update_beta",
        "semantic_auto_install",
        "bundled_off",
        "desktop_companion",
        "show_console_on_startup",
        "close_to_tray",
        "new_window_on_launch",
        "searxng_autostart",
        "session_idle_ttl_minutes",
        "private_space_idle_minutes",
        # w-security-1222: sharing on the network, where else notes may be sent, and this computer's own answers.
        "allow_lan",
        "allowed_hosts",
        "local_name",
        "fallback_endpoints",
        "llm_provider",
        "web_browser_reads",
        "embedding_st_model",
        "hardware_override",
        "backup_retention_count",
        "event_log_days",
        "index_stale_notes",
        "power_last_on_battery",
        "semantic_choice_made",
        "update_choice_made",
    }
)
#: Settings outside the Settings form that a restore does bring back. The list
#: above is what a zip may not set; anything on neither list is left out, so a
#: setting added later cannot arrive unasked (`tests/test_restore_settings_1222.py`).
_RESTORED = frozenset(
    {
        "adapt_to_me",
        "auto_capture_fingerprints",
        "auto_entities_enabled",
        "auto_link_reason_audit",
        "blind_votes",
        "briefing_last_slot",
        "category_tidy_dismissed",
        "chat_folders",
        "chat_folders_private",
        "chat_list_view",
        "chat_model",
        "chat_model_chosen_why",
        "dates_read_cursor",
        "dates_read_version",
        "embedding_backend",
        "embedding_model",
        "graph_topic_edits",
        "graph_topic_names",
        "kept_numbers_hidden",
        "max_context_tokens",
        "night_shift_budget_tokens",
        "note_types_high_id",
        "note_types_seeded",
        "ocr_language",
        "ocr_model",
        "sample_notebook_added",
        "sample_notebook_categories",
        "sampling_overrides",
        "tags_offered_again",
        "tensions_dismissed",
        "theme",
        "tidy_auto",
        "tidy_dismissed",
        "utility_model",
        "vision_model",
        "word_said",
    }
)
_RESTORED_PREFIXES = ("learn.", "feature_model_")


def may_restore(key: str) -> bool:
    """Whether a setting that is not in the Settings form may come back from a zip."""
    return key in _RESTORED or key.startswith(_RESTORED_PREFIXES)


class BundleError(ValueError):
    """The file is not one this app can read; the message is for the person."""


def _nonce(prefix: bytes, counter: int) -> bytes:
    return prefix + counter.to_bytes(4, "big")


def encrypt_file(source: Path, destination: Path, password: str) -> None:
    salt = crypto.new_salt()
    prefix = os.urandom(_PREFIX_BYTES)
    aead = AESGCM(crypto.derive_kek(password, salt))
    with open(source, "rb") as reader, open(destination, "wb") as writer:
        writer.write(MAGIC + salt + prefix)
        counter = 0
        block = reader.read(CHUNK_BYTES)
        while True:
            upcoming = reader.read(CHUNK_BYTES)
            last = not upcoming
            writer.write(aead.encrypt(_nonce(prefix, counter), block, b"\x01" if last else b"\x00"))
            if last:
                break
            block, counter = upcoming, counter + 1


def is_sealed(path: Path) -> bool:
    with open(path, "rb") as handle:
        return handle.read(len(MAGIC)) == MAGIC


def decrypt_file(source: Path, destination: Path, password: str) -> None:
    wrong = BundleError("That password does not open this file, or the file is damaged.")
    with open(source, "rb") as reader:
        header = reader.read(len(MAGIC) + crypto.SALT_BYTES + _PREFIX_BYTES)
        if len(header) < len(MAGIC) + crypto.SALT_BYTES + _PREFIX_BYTES or not header.startswith(MAGIC):
            raise BundleError("That is not an encrypted notebook file.")
        salt = header[len(MAGIC) : len(MAGIC) + crypto.SALT_BYTES]
        prefix = header[-_PREFIX_BYTES:]
        aead = AESGCM(crypto.derive_kek(password, salt))
        size = CHUNK_BYTES + _TAG_BYTES
        counter = 0
        block = reader.read(size)
        try:
            with open(destination, "wb") as writer:
                while True:
                    if len(block) < _TAG_BYTES:
                        raise wrong  # cut inside a tag, or an empty body
                    upcoming = reader.read(size)
                    last = not upcoming
                    writer.write(aead.decrypt(_nonce(prefix, counter), block, b"\x01" if last else b"\x00"))
                    if last:
                        break
                    block, counter = upcoming, counter + 1
        except InvalidTag as exc:
            raise wrong from exc


def build_zip(data_dir: Path, db_path: Path, destination: Path) -> None:
    """The portable zip: a cleaned snapshot of the database (never the live
    WAL-mode file, which misses what the log still holds, ARCH-18), every
    file under the `_FOLDERS`, and the settings file minus the keys
    in `_NOT_BACKED_UP`."""
    snapshot_fd, snapshot_name = tempfile.mkstemp(suffix=".db", prefix="tessellate_snapshot_")
    os.close(snapshot_fd)
    snapshot_path = Path(snapshot_name)
    try:
        if db_path.exists():
            backup.snapshot(db_path, snapshot_path)
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            if db_path.exists():
                archive.write(snapshot_path, DB_MEMBER)
            settings = _readable_preferences(data_dir / "preferences.json")
            if settings:
                archive.writestr(PREFERENCES_MEMBER, json.dumps(settings, indent=2))
            for name in _FOLDERS:
                folder = data_dir / name
                if not folder.is_dir():
                    continue
                for root, _, files in os.walk(folder):
                    for file_name in files:
                        file_path = Path(root) / file_name
                        archive.write(file_path, str(file_path.relative_to(data_dir)))
    finally:
        for stray in (snapshot_path, Path(f"{snapshot_path}-wal"), Path(f"{snapshot_path}-shm")):
            try:
                stray.unlink()
            except OSError:
                pass  # never written, or already gone


def _readable_preferences(path: Path) -> dict:
    """The settings worth carrying, or {} when the file is missing or damaged
    (a backup must not fail because settings were unreadable)."""
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(loaded, dict):
        return {}
    return {k: v for k, v in loaded.items() if k not in _NOT_BACKED_UP}


def _safe_target(data_dir: Path, member: str) -> Path | None:
    """Where a member lands, or None when it is not ours to write: not under
    one of the `_FOLDERS`, or a path that climbs out of it."""
    parts = Path(member.replace("\\", "/")).parts
    if len(parts) < 2 or parts[0] not in _FOLDERS:
        return None
    root = (data_dir / parts[0]).resolve()
    target = (data_dir / Path(*parts)).resolve()
    return target if target.is_relative_to(root) and target != root else None


def _check_unpackable(infos: list[zipfile.ZipInfo], data_dir: Path) -> None:
    """Refused before anything is written: too many files, too many bytes, or
    more than the disk holding the notebook has free."""
    total = sum(info.file_size for info in infos)
    if len(infos) > MAX_ENTRIES or total > MAX_UNPACKED_BYTES:
        raise BundleError("That backup is larger than this app will unpack.")
    short = diskspace.shortfall(data_dir, total)
    if short:
        raise BundleError(f"Not enough free space to restore that backup: free up {diskspace.human_bytes(short)} and try again.")


def _restore_db_member(archive: zipfile.ZipFile, member: str, db_path: Path, data_dir: Path, keep: int) -> None:
    """Stage the zip's notebook beside the live one and hand it to `restore_file`."""
    staged = db_path.with_name(f"{db_path.name}.import-tmp")
    try:
        with archive.open(member) as source, open(staged, "wb") as sink:
            while chunk := source.read(CHUNK_BYTES):
                sink.write(chunk)
    except zipread.UNREADABLE as exc:
        staged.unlink(missing_ok=True)
        raise BundleError(backup.DAMAGED_BACKUP) from exc
    try:
        try:
            backup.restore_file(staged, db_path, data_dir, keep)
        except sqlite3.DatabaseError as exc:
            raise BundleError(backup.DAMAGED_BACKUP) from exc
    finally:
        staged.unlink(missing_ok=True)


def _read_preferences(archive: zipfile.ZipFile, names: list[str]) -> dict:
    """The zip's settings, minus the ones a restore never brings back."""
    if PREFERENCES_MEMBER not in names:
        return {}
    try:
        raw = zipread.member_bytes(archive, archive.getinfo(PREFERENCES_MEMBER), MAX_PREFERENCES_BYTES)
        loaded = json.loads(raw.decode("utf-8"))
    except ValueError:  # too large, damaged, or not settings
        return {}
    if not isinstance(loaded, dict):
        return {}
    return {k: v for k, v in loaded.items() if k not in _NOT_BACKED_UP | KEPT_ON_RESTORE}


def _stage_files(archive: zipfile.ZipFile, data_dir: Path, staging: Path) -> tuple[list[tuple[Path, Path]], int]:
    """Every file of the zip unpacked beside the live folders, each one checked as it is read:
    `([(staged, where it goes)], skipped)`. Nothing live is touched."""
    staged: list[tuple[Path, Path]] = []
    skipped = 0
    for info in archive.infolist():
        if info.is_dir() or info.filename in (*DB_MEMBERS, PREFERENCES_MEMBER):
            continue
        target = _safe_target(data_dir, info.filename)
        if target is None:
            skipped += 1
            continue
        held = staging / str(len(staged))
        try:
            with archive.open(info) as source, open(held, "wb") as sink:
                while chunk := source.read(CHUNK_BYTES):
                    sink.write(chunk)
        except zipread.UNREADABLE as exc:
            raise BundleError(backup.DAMAGED_BACKUP) from exc
        staged.append((held, target))
    return staged, skipped


def _move_in(held: Path, target: Path) -> None:
    """Put one file in its place. A folder on another drive (a mounted `uploads/`) takes no rename from this
    one, so the file is copied beside its target first: the live one is whole until the last step."""
    try:
        os.replace(held, target)
        return
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
    beside = target.with_name(f"{STAGING_PREFIX}{held.name}")
    try:
        shutil.copyfile(held, beside)
        os.replace(beside, target)
    finally:
        beside.unlink(missing_ok=True)


def _place_files(staged: list[tuple[Path, Path]]) -> tuple[int, int]:
    """Move the checked files over the live folders: (placed, not placed). The notebook is already
    the restored one here, so a file that will not go in is counted and the rest go on."""
    placed = 0
    for held, target in staged:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            _move_in(held, target)
            placed += 1
        except OSError as exc:
            logger.warning("A restored file could not be put back: %s", type(exc).__name__)
    return placed, len(staged) - placed


def _staging(data_dir: Path) -> tempfile.TemporaryDirectory:
    """A folder on the notebook's own disk, so putting a file in place is a rename. One left by
    a restore that was killed goes first."""
    data_dir.mkdir(parents=True, exist_ok=True)
    for old in data_dir.glob(f"{STAGING_PREFIX}*"):
        shutil.rmtree(old, ignore_errors=True)
    return tempfile.TemporaryDirectory(prefix=STAGING_PREFIX, dir=data_dir, ignore_cleanup_errors=True)


def restore_zip(archive_path: Path, db_path: Path, data_dir: Path, keep: int) -> dict:
    """Replace the notebook with the one in the zip.

    The database goes through `backup.restore_file`, which takes the safety
    snapshot and checks the copy before swapping it in, so a refusal leaves
    the live notebook untouched; the zip's files are all unpacked and checked
    before that, so a damaged one is a refusal too. Files are merged over the folders (a file
    the zip lacks is kept, not deleted: a restore must never be the thing
    that removes an attachment). The caller disposes the engine first and
    reloads after, as for `restore_backup`. The settings in the zip come back
    in the result under "preferences" for the caller to merge over the live
    ones (this module has no config object)."""
    try:
        archive = zipfile.ZipFile(archive_path)
    except zipfile.BadZipFile as exc:
        raise BundleError("That file is not a Tessellate backup.") from exc
    with archive:
        names = archive.namelist()
        member = _db_member(names)
        if member is None:
            raise BundleError("That zip has no notebook in it, so nothing was changed.")
        _check_unpackable(archive.infolist(), data_dir)
        preferences = _read_preferences(archive, names)
        with _staging(data_dir) as staging:
            staged, skipped = _stage_files(archive, data_dir, Path(staging))
            _restore_db_member(archive, member, db_path, data_dir, keep)
            restored, failed = _place_files(staged)
    return {"files": restored, "skipped": skipped + failed, "preferences": preferences}
