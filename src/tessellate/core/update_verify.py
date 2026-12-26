"""Checks a downloaded installer before it is run (audit 1031 BK6; 1028 K5).

The in-app update downloads an executable and starts it. Beyond the host it
came from and its length, three checks:

* **The digest.** GitHub lists a `sha256:` digest for every release asset in
  the same API answer that names the asset. The download must match it, so a
  file swapped in transit, or by a CDN, is refused.
* **A signed manifest** (`<installer>.manifest`, L-general-3820). It names the
  version, the installer's file name (which says the platform) and its SHA-256,
  signed with Ed25519 by a key in `PUBLIC_KEYS`. The digest and the listing come
  from the same place, so someone who can edit the listing controls both; the
  manifest is what they cannot write. The signed version must be the one
  offered, so an older genuine installer cannot be passed off as a new one.
  Several keys are allowed so one can be rotated without stranding the installs
  that carry the old one.
* **Newer than this one**, unless the person picked an older release by its own
  number (`allow_older`, the list in Settings, About). That is no opening for the
  attack: the signed version must be the number picked, there too.

**The old form.** 0.7.0 and 0.8.0 were released with only `<installer>.sig`,
Ed25519 over the bare SHA-256, which says nothing about the version. It is
still accepted for a version offered below `OLD_FORM_ENDS`, only when the
release lists no manifest (one that is listed and fails is a refusal, never a
fall back), and only when the version stated inside the installer itself is the
one offered. That version is among the signed bytes (`stated_version`), so
stripping the manifest from the listing does not make an old installer pass.

Every refusal is a sentence for the person; the reason never carries a path.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from tessellate import __version__

#: Pinned release-signing keys (hex Ed25519 public keys). The owner's key,
#: 2026-11-01 (INBOX 1500); the release workflow signs with its private half,
#: the `UPDATE_SIGNING_KEY` secret (packaging/sign_release.py).
PUBLIC_KEYS: tuple[str, ...] = ("d8ba6aafbb33b6bda0303c7f626d47a89473b8709911738f1f16ca08e9b4d668",)

#: The first version that must be offered with a manifest. Everything released
#: after 0.8.0 carries one, so the old form is only for the change over. When
#: `__version__` reaches this, delete the old form's branch in `refusal`,
#: `stated_version`'s use there and this constant (a test fails until then).
#: `packaging/sign_release.py` goes on writing `.sig`, which 0.7.0 and 0.8.0 ask for.
OLD_FORM_ENDS = "0.10.0"

#: The last release that cannot open a notebook this version has opened. Run on
#: one, 2026-12-26: 0.7.0 and 0.8.0 both stop at the start on the search index's
#: new storage ("no such column: ref_id"), and the notebook is left as it was.
#: `docs/RELEASING.md` says when to raise it.
LAST_THAT_CANNOT_OPEN = "0.8.0"

CHUNK = 1 << 20
#: The signed message starts with this, so no signature made for one purpose is
#: ever valid for the other: the old form's message is 32 bytes, shorter than it.
MANIFEST_CONTEXT = b"tessellate update manifest, format 2\n"
SIGNATURE_HEX = 128  # an Ed25519 signature is 64 bytes
#: Where the version resource is looked for: 880 KB into the 0.7.0 and 0.8.0 installers.
RESOURCE_BYTES = 8 << 20
#: ASCII digits, and few of them: `str.isdigit` also takes a superscript two, which `int`
#: refuses, as it does thousands of digits. `release.yml` holds a tag to this same pattern.
VERSION_RE = re.compile(r"[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}(-[0-9A-Za-z]{1,20}(\.[0-9A-Za-z]{1,20})*)?")
UNCHECKABLE = "The update could not be checked, so it was not installed. Download it from the releases page instead."
MISMATCH = "The downloaded installer does not match the one that was published, so it was not installed."
UNSIGNED = "The update's signature could not be verified, so it was not installed."
UNNAMED = "The update's signature does not say which version it is, so it was not installed."
WRONG_VERSION = "The installer is signed as version {signed}, not {offered}, so it was not installed."
WRONG_FILE = "The update's signature is for a different file, so it was not installed."
NOT_NEWER = "Version {offered} is not newer than the {installed} you have, so it was not installed."
CANNOT_OPEN = (
    "Version {offered} cannot open the notebook as this version keeps it, so it was not installed. Your notes are unchanged."
)


def _version_tuple(text: str) -> tuple[int, ...]:
    parts = []
    for piece in text.split("."):
        digits = "".join(re.findall("[0-9]", piece))
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def release_key(text: str) -> tuple:
    """A sortable key for a release tag: the numbers, then final above any
    pre-release of the same numbers, then the pre-release's own parts
    (`beta.2` below `rc.1`, `beta.10` above `beta.9`)."""
    base, _, pre = str(text).strip().lstrip("vV").partition("-")
    parts = tuple((0, int(p)) if re.fullmatch("[0-9]+", p) else (1, p) for p in pre.split(".") if p)
    return (_version_tuple(base), 0 if pre else 1, parts)


def installer_name(version: str) -> str:
    """The one file name a release's Windows installer has (`installer.iss`, `OutputBaseFilename`)."""
    return f"Tessellate-Setup-{version}-windows-x86_64.exe"


def cannot_open(offered: str) -> str | None:
    """Why `offered` would not start on this notebook, or None when it does."""
    if release_key(offered) > release_key(LAST_THAT_CANNOT_OPEN):
        return None
    return CANNOT_OPEN.format(offered=offered)


def not_newer(offered: str, installed: str = __version__) -> str | None:
    """Why `offered` is not an update for `installed`, or None when it is one."""
    if release_key(offered) > release_key(installed):
        return None
    return NOT_NEWER.format(offered=offered, installed=installed)


def file_digest(path: Path) -> bytes:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.digest()


def manifest_payload(version: str, name: str, digest: bytes) -> bytes:
    """What a release signs about one installer: JSON with its keys sorted, one
    spelling per meaning. `read_manifest` accepts no other bytes."""
    fields = {"file": name, "sha256": digest.hex(), "version": version}
    return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("ascii")


def read_manifest(raw: bytes, keys: tuple[str, ...]) -> dict[str, str] | None:
    """The fields of a manifest file (the signature in hex, a newline, the
    payload), or None unless a pinned key signed exactly these bytes. Nothing
    is parsed before the signature over it holds."""
    head, newline, payload = raw.partition(b"\n")
    if not newline or not re.fullmatch(rb"[0-9a-f]{%d}" % SIGNATURE_HEX, head):
        return None
    if not signed_by_any(keys, bytes.fromhex(head.decode("ascii")), MANIFEST_CONTEXT + payload):
        return None
    try:
        fields = json.loads(payload)
        version, name, digest = fields["version"], fields["file"], bytes.fromhex(fields["sha256"])
        if not VERSION_RE.fullmatch(version) or len(digest) != 32 or manifest_payload(version, name, digest) != payload:
            return None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return fields


def stated_version(path: Path) -> str | None:
    """The product version in a Windows installer's own version resource, which
    Inno Setup fills from `AppVersion`, or None unless there is exactly one."""
    with open(path, "rb") as handle:
        head = handle.read(RESOURCE_BYTES)
    marker = "ProductVersion".encode("utf-16-le")
    if head.count(marker) != 1:
        return None
    at = head.index(marker) + len(marker)
    value = head[at : at + 128].decode("utf-16-le", "replace").lstrip("\0").split("\0")[0].strip()
    return value if VERSION_RE.fullmatch(value) else None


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


def signed_by_any(keys: tuple[str, ...], signature: bytes, message: bytes) -> bool:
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


def _old_form_refusal(path: Path, actual: bytes, signature: bytes | None, offered: str, keys: tuple[str, ...]) -> str | None:
    """The change over's check of a release that lists no manifest (see the module docstring)."""
    if release_key(offered) >= release_key(OLD_FORM_ENDS):
        return UNNAMED
    if signature is None or not signed_by_any(keys, signature, actual):
        return UNSIGNED
    stated = stated_version(path)
    if stated is None:
        return UNNAMED
    return None if stated == offered else WRONG_VERSION.format(signed=stated, offered=offered)


def refusal(
    path: Path,
    *,
    offered: str,
    digest: object,
    signature: bytes | None,
    manifest: bytes | None = None,
    installed: str = __version__,
    allow_older: bool = False,
    keys: tuple[str, ...] | None = None,
) -> str | None:
    """Why this installer must not run, or None when it may. `offered` is the
    version the listing calls it. `manifest` is None only when the release lists
    none: one that could not be fetched is `b""`, which is refused. `allow_older`
    lifts only the newer-than-installed rule, never the match with `offered`."""
    pinned = PUBLIC_KEYS if keys is None else keys
    actual = file_digest(path)
    listed = _listed(digest)
    going_back = None if allow_older else not_newer(offered, installed)
    if listed is not None and not hmac.compare_digest(listed, actual):
        return MISMATCH
    if not pinned:
        return UNCHECKABLE if listed is None else going_back
    if manifest is None:
        reason = _old_form_refusal(path, actual, signature, offered, pinned)
        return reason or going_back
    signed = read_manifest(manifest, pinned)
    if signed is None:
        return UNSIGNED
    if signed["version"] != offered:
        return WRONG_VERSION.format(signed=signed["version"], offered=offered)
    if signed["file"] != path.name or not hmac.compare_digest(bytes.fromhex(signed["sha256"]), actual):
        return WRONG_FILE
    return going_back
