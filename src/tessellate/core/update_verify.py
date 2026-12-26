"""Checks a downloaded installer before it is run (audit 1031 BK6; 1028 K5).

The in-app update downloads an executable and starts it. Until now the only
checks were the host it came from and that it was not cut short. Two more:

* **The digest.** GitHub lists a `sha256:` digest for every release asset in
  the same API answer that names the asset. The download must match it, so a
  file swapped in transit, or by a CDN, is refused.
* **A detached signature, once a key is pinned.** `PUBLIC_KEYS` holds Ed25519
  public keys (64 hex characters each). While it is empty the digest alone is
  the check. Once the owner pins a key, a release without a `<installer>.sig`
  asset that verifies under one of the keys is refused: the signature is
  Ed25519 over the raw 32-byte SHA-256 of the installer, which is what lets a
  release step sign a hash instead of a 150 MB file. Several keys are allowed
  so one can be rotated without stranding the installs that carry the old one.
* **A second signature, over the version and the hash** (`<installer>.vsig`,
  L-general-3820). The first says the owner built this file, not which version
  it is, so someone who could edit the release listing could offer a genuine
  0.3 installer as 9.9. This one is checked against the version the listing
  names. When it is listed it decides alone: the first never rescues it.

**The first form is on its way out.** Installs of 0.7.0 and 0.8.0 read only
`.sig`, and those two releases carry only that, so it is still written, and
accepted here for a version no newer than `HASH_ONLY_UP_TO`. Until that is
None, one thing stays possible for someone who can edit the listing: an older
installer offered under a version no newer than that one, with the `.vsig`
taken away. An app already on that version is never offered it as an update.
The steps for the trial and for ending it are in docs/RELEASING.md.

Every refusal is a sentence for the person; the reason never carries a path.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

#: Pinned release-signing keys (hex Ed25519 public keys). The owner's key,
#: 2026-11-01 (INBOX 1500); the release workflow signs with its private half,
#: the `UPDATE_SIGNING_KEY` secret (packaging/sign_release.py).
PUBLIC_KEYS: tuple[str, ...] = ("d8ba6aafbb33b6bda0303c7f626d47a89473b8709911738f1f16ca08e9b4d668",)

#: The newest version whose installer may be taken on the hash signature alone:
#: the first release that carries both forms. None once the old form is refused
#: (docs/RELEASING.md, "Ending the old signature").
HASH_ONLY_UP_TO: str | None = "0.9.0"

#: What a version looks like, and nothing looser: this is the text that is signed.
_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.]+)?")

CHUNK = 1 << 20
UNCHECKABLE = "The update could not be checked, so it was not installed. Download it from the releases page instead."
MISMATCH = "The downloaded installer does not match the one that was published, so it was not installed."
UNSIGNED = "The update's signature could not be verified, so it was not installed."
WRONG_VERSION = (
    "This installer is not signed as the version it was offered as, so it may be an older one. It was not installed."
)


def _version_tuple(text: str) -> tuple[int, ...]:
    parts = []
    for piece in text.split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def release_key(text: str) -> tuple:
    """A sortable key for a release tag: the numbers, then final above any
    pre-release of the same numbers, then the pre-release's own parts
    (`beta.2` below `rc.1`, `beta.10` above `beta.9`)."""
    base, _, pre = str(text).strip().lstrip("vV").partition("-")
    parts = tuple((0, int(p)) if p.isdigit() else (1, p) for p in pre.split(".") if p)
    return (_version_tuple(base), 0 if pre else 1, parts)


def versioned_message(version: str, digest: bytes) -> bytes:
    """What the version signature covers. The first line keeps it from ever being
    mistaken for the 32 raw bytes of the first form, or for anything else signed."""
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise ValueError("not a version")
    return b"tessellate-update-v2\n" + version.encode("ascii") + b"\n" + digest


def _sha256(path: Path) -> bytes:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.digest()


def _listed(digest: object) -> bytes | None:
    """The 32 bytes of a `sha256:<hex>` digest, or None when it is anything else."""
    if not isinstance(digest, str) or not digest.startswith("sha256:"):
        return None
    try:
        raw = bytes.fromhex(digest[7:])
    except ValueError:
        return None
    return raw if len(raw) == 32 else None


def _accepts(key: Ed25519PublicKey, signature: bytes, message: bytes) -> bool:
    try:
        key.verify(signature, message)
        return True
    except InvalidSignature:
        return False


def _signed_by_any(keys: tuple[str, ...], signature: bytes, message: bytes) -> bool:
    for hex_key in keys:
        try:
            key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(hex_key))
        except ValueError:
            continue
        #: A small-order key (the all-zero one is the plain case) accepts an
        #: all-zero "signature" for any message, so anyone could forge one. A
        #: real key never accepts it: probe, and ignore a key that does.
        if _accepts(key, bytes(64), message) or _accepts(key, bytes(64), b"probe"):
            continue
        if _accepts(key, signature, message):
            return True
    return False


def _unproven_version(
    pinned: tuple[str, ...], actual: bytes, version: object, signature: bytes | None, version_signature: bytes | None
) -> str | None:
    """Why the signatures do not show that this file is `version`, or None when they do."""
    try:
        message = versioned_message(version, actual)
    except ValueError:
        return WRONG_VERSION
    if version_signature is not None:
        return None if _signed_by_any(pinned, version_signature, message) else WRONG_VERSION
    if signature is None or not _signed_by_any(pinned, signature, actual):
        return UNSIGNED
    if HASH_ONLY_UP_TO is None or release_key(version) > release_key(HASH_ONLY_UP_TO):
        return WRONG_VERSION
    return None


def refusal(
    path: Path,
    *,
    digest: object,
    signature: bytes | None,
    version: object,
    version_signature: bytes | None = None,
    keys: tuple[str, ...] | None = None,
) -> str | None:
    """Why this installer must not run, or None when it may. `version` is the one the
    release listing offers it as; `version_signature` is None only when none is listed."""
    pinned = PUBLIC_KEYS if keys is None else keys
    actual = _sha256(path)
    listed = _listed(digest)
    if listed is not None and not hmac.compare_digest(listed, actual):
        return MISMATCH
    if pinned:
        return _unproven_version(pinned, actual, version, signature, version_signature)
    return None if listed is not None else UNCHECKABLE
