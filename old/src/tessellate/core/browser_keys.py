"""The keys a page seals its waiting words and files with, and the ones before them (L-general-3722).

A draft, an unsent note or a staged file rests in a browser sealed with a key made from the vault's
(`/kept-words/file-key`), never the vault's own. `rotate-vault-key` replaces the vault's key, so
without the old ones nothing already waiting, in this browser or a phone's, could ever be opened
again. They are kept here under the new key, which says nothing to anyone the rotation shuts out:
an old backup's key opens neither this file nor any note sealed since.

`carry` is a step of `sealed_rekey.carry`, so one cut off by a kill is finished by its marker. It
also moves what the server itself holds for a page (`kept-words.enc`, the drafts of private notes).
"""

from __future__ import annotations

import base64
import json
import logging
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from tessellate.core import atomic_io, crypto

FILE = "browser-keys.enc"
KEPT_WORDS = "kept-words.enc"
SCOPES = ("vault", "space")
#: Rotations remembered. What waits in a browser is days old, not twenty rotations.
KEEP = 20

_log = logging.getLogger(__name__)


def made_from(dek: bytes, scope: str) -> str:
    info = f"tessellate held files: {scope}".encode()
    made = HKDF(algorithm=hashes.SHA256(), length=crypto.KEY_BYTES, salt=None, info=info).derive(dek)
    return base64.b64encode(made).decode("ascii")


def _read(path: Path, key: bytes) -> str | None:
    """What `path` says under `key`; None when it is not there or is under another."""
    try:
        return crypto.decrypt(key, path.read_text(encoding="utf-8"))
    except (crypto.DecryptionError, ValueError, FileNotFoundError):
        return None


def older(data_dir: Path, dek: bytes) -> list[dict[str, str]]:
    """The keys before this one, the newest first."""
    try:
        return json.loads(_read(Path(data_dir) / FILE, dek) or "[]")
    except OSError:
        return []


def carry(data_dir: Path, old: bytes, new: bytes) -> bool:
    """Both files onto `new`, the keys made from `old` remembered. Safe to do again; False when a file could not be written."""
    keys, words = Path(data_dir) / FILE, Path(data_dir) / KEPT_WORDS
    try:
        if _read(keys, new) is None:
            before = [{scope: made_from(old, scope) for scope in SCOPES}, *json.loads(_read(keys, old) or "[]")]
            atomic_io.atomic_write_text(keys, crypto.encrypt(new, json.dumps(before[:KEEP])))
        said = _read(words, old)
        if said is not None:
            atomic_io.atomic_write_text(words, crypto.encrypt(new, said))
    except OSError as exc:
        _log.warning("what waits in a browser stays under the old key for now: %s", type(exc).__name__)
        return False
    return True
