"""A vault key rotation carries every sealed file onto the new key (L-general-850).

`/auth/rotate-vault-key` re-keys the sealed database columns in one commit;
the sealed files on disk (`sealed_files.ROOTS`: a private note's or board's
pictures and files, a private space's uploads and recordings) cannot join
that commit, so they move after it, and the move is made safe to cut off:

- Before the commit, `begin` writes a marker holding the OLD key sealed under
  the NEW one (fsynced, replaced atomically). Only the new key opens it, so
  it says nothing to anyone the rotation is meant to shut out, and a marker
  whose rotation never committed opens under no kept key and is dropped.
- After the commit, `carry` takes every sealed file's lock (so a reader or an
  append waits instead of meeting the wrong key), swaps the key in memory,
  then rewrites each file still under the old key: new frames in a temp file
  beside it (`.seal-*.tmp`, which the boot sweep removes), fsynced, read back
  under the new key and compared by digest with what the old file held, and
  only then `os.replace`d over it. A file is whole under one key or the other
  at every moment; which one is found by trying the new key first.
- The marker is removed only when no file is left to move. An interrupted
  rotation (a crash, a full disk) leaves it, and the next grant of the key
  (`after_grant`) finishes the move; a second rotation finishes it first.
A file that opens under neither key was sealed under a vault a reset removed
(INBOX 663): unreadable before and after, so it is left as it is.
"""

from __future__ import annotations

import fnmatch
import hashlib
import logging
import os
import tempfile
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from tessellate.core import browser_keys, crypto, sealed_files, vault
from tessellate.core.sealed_files import _LEN, _NONCE, MAGIC

_log = logging.getLogger(__name__)

MARKER = "sealed-rekey.json"


def _marker(data_dir: Path) -> Path:
    return Path(data_dir) / MARKER


def _write_marker(data_dir: Path, old: bytes, new: bytes) -> None:
    target = _marker(data_dir)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".rekey-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(crypto.encrypt(new, old.hex()))
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, target)
    sealed_files._fsync_folder(target.parent)


def _old_key(data_dir: Path, key: bytes) -> bytes | None:
    """The key a pending move started from, or None when `key` cannot open
    the marker (its rotation never committed)."""
    try:
        return bytes.fromhex(crypto.decrypt(key, _marker(data_dir).read_text(encoding="utf-8")))
    except (crypto.DecryptionError, ValueError):
        return None


def _drop_marker(data_dir: Path) -> None:
    _marker(data_dir).unlink(missing_ok=True)
    sealed_files._fsync_folder(Path(data_dir))


def _sealed_paths(data_dir: Path) -> list[Path]:
    roots = [Path(data_dir) / name for name in sealed_files.ROOTS]
    return [
        path
        for root in roots
        if root.is_dir()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not fnmatch.fnmatch(path.name, sealed_files.TMP_GLOB) and sealed_files.is_sealed(path)
    ]


class CopyMismatch(OSError):
    """The rewritten copy did not read back as the file it replaces."""


def _opens(path: Path, key: bytes) -> bool:
    """Whether `key` opens the last frame: which key a whole file is under,
    without decrypting all of it (a long recording)."""
    try:
        with open(path, "rb") as fh:
            frames = sealed_files._whole(fh)
            sealed_files._open_frame(AESGCM(key), fh, *frames[-1], last=True)
    except sealed_files.SealedDamaged:
        return False
    return True


def _digest_of(path: Path, key: bytes) -> bytes:
    """A digest of the plain bytes, every frame opened under `key`."""
    aead, digest = AESGCM(key), hashlib.sha256()
    with open(path, "rb") as fh:
        frames = sealed_files._whole(fh)
        for index, offset, length in frames:
            digest.update(sealed_files._open_frame(aead, fh, index, offset, length, index == len(frames) - 1))
    return digest.digest()


def _reseal_into(src: Path, out, old: bytes, new: bytes) -> bytes:  # noqa: ANN001
    """`src`'s frames, opened under `old`, written to `out` under `new` with
    the same indexes; returns the digest of the plain bytes."""
    was, now, digest = AESGCM(old), AESGCM(new), hashlib.sha256()
    out.write(MAGIC)
    with open(src, "rb") as fh:
        frames = sealed_files._whole(fh)
        for index, offset, length in frames:
            last = index == len(frames) - 1
            plain = sealed_files._open_frame(was, fh, index, offset, length, last)
            digest.update(plain)
            nonce = os.urandom(_NONCE)
            body = now.encrypt(nonce, plain, sealed_files._aad(index, last))
            out.write(_LEN.pack(len(body)) + nonce + body)
    return digest.digest()


def _swap(tmp: str, path: Path) -> None:
    sealed_files._replace(tmp, path)
    sealed_files._fsync_folder(path.parent)


def _move(path: Path, old: bytes, new: bytes) -> None:
    """Rewrite one file under `new`: beside it, checked, then swapped in."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".seal-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as out:
            digest = _reseal_into(path, out, old, new)
            out.flush()
            os.fsync(out.fileno())
        if _digest_of(Path(tmp), new) != digest:
            raise CopyMismatch(path.name)
        _swap(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)
        sealed_files._layouts.pop(os.path.abspath(path), None)


def _carry_one(path: Path, old: bytes, new: bytes) -> bool:
    """True when the file is under `new` (or no key of ours) afterwards."""
    with sealed_files._lock_for(path):
        if not sealed_files.is_sealed(path) or _opens(path, new) or not _opens(path, old):
            return True
        try:
            _move(path, old, new)
        except sealed_files.SealedDamaged:
            # A frame inside was already cut or changed: unreadable before as after.
            _log.warning("a damaged sealed file was left as it was")
        except (OSError, sealed_files.SealedError) as exc:
            _log.warning("a sealed file stays under the old key for now: %s", type(exc).__name__)
            return False
        return True


def carry(data_dir: Path, old: bytes, new: bytes, swap: Callable[[], None] | None = None) -> int:
    """Move every sealed file from `old` to `new`; the number left to move.
    `swap` (the rotation's `vault.set_key`) runs with every file's lock held.
    Files made while the locks were being taken are looked at once more."""
    paths: list[Path] = []
    with ExitStack() as held:
        try:
            paths = _sealed_paths(data_dir)
            for path in paths:
                held.enter_context(sealed_files._lock_for(path))
        finally:
            if swap is not None:  # the commit has landed: memory follows whatever the walk met
                swap()
        left = sum(not _carry_one(path, old, new) for path in paths)
    seen = set(paths)
    left += sum(not _carry_one(p, old, new) for p in _sealed_paths(data_dir) if p not in seen)
    left += not browser_keys.carry(data_dir, old, new)
    if not left:
        _drop_marker(data_dir)
    return left


def resume(data_dir: Path, key: bytes) -> bool:
    """Finish a move a rotation left; True when none is pending afterwards."""
    if not _marker(data_dir).exists():
        return True
    old = _old_key(data_dir, key)
    if old is None:
        _drop_marker(data_dir)
        return True
    return carry(data_dir, old, key) == 0


def begin(data_dir: Path, old: bytes, new: bytes) -> bool:
    """Before a rotation's commit: finish any earlier move, then leave the
    marker this one resumes from. False (nothing written) when an earlier
    move could not be finished, so files never span three keys."""
    if not resume(data_dir, old):
        return False
    _write_marker(data_dir, old, new)
    return True


def after_grant(token: str) -> None:
    """A session was granted the key: finish a move an interrupted rotation left."""
    try:
        data_dir = sealed_files.data_dir_source()
    except RuntimeError:  # a key granted with no notebook open (a script)
        return
    if not _marker(data_dir).exists():
        return
    with vault.acting_for(token):
        key = vault.key()
    if key is not None:
        resume(data_dir, key)


vault.granted_hooks.append(after_grant)
