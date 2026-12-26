"""Signs a release installer for the in-app updater (INBOX 1500, L-general-3820).

Writes two files beside it:

* `<installer>.manifest`: the version, the file name (which says the platform)
  and the SHA-256, signed together. This is what `core/update_verify.py` asks
  for, and it owns the format: both sides use the same functions.
* `<installer>.sig`: Ed25519 over the raw SHA-256 alone, the only form 0.7.0 and
  0.8.0 know. Without it those installs could not update from inside the app.

The private key is the hex seed in the `UPDATE_SIGNING_KEY` environment variable
(a repository secret in the release workflow); it is never an argument, so it
never reaches a process list or a log.

    python packaging/sign_release.py --version 1.2.3 dist/installer/Tessellate-Setup-1.2.3-windows-x86_64.exe
    python packaging/sign_release.py --check --version 1.2.3 <the same file>

`--check` needs no secret: it verifies both files as the app would, against the
public keys the app pins, and exits 1 when either would be refused.

A missing or malformed key stops the release: installs that pin the key
refuse an unsigned update, so shipping one would strand them. So does an
installer whose name or own version resource is not `--version`.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tessellate.core import update_verify  # noqa: E402  # the path above comes first

BEFORE_ANY_RELEASE = "0.0.0"


def misnamed(path: Path, version: str) -> str | None:
    """Why this file is not the installer of `version`, or None when it is."""
    if path.name != f"Tessellate-Setup-{version}-windows-x86_64.exe":
        return f"{path.name} is not named as the installer of {version}"
    stated = update_verify.stated_version(path)
    if stated != version:
        return f"{path.name} says inside that it is version {stated}, not {version}"
    return None


def sign(path: Path, version: str, seed_hex: str) -> list[Path]:
    """Writes `<path>.manifest` and `<path>.sig` and returns their paths."""
    key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(seed_hex.strip()))
    digest = update_verify.file_digest(path)
    payload = update_verify.manifest_payload(version, path.name, digest)
    manifest = path.with_name(path.name + ".manifest")
    manifest.write_bytes(key.sign(update_verify.MANIFEST_CONTEXT + payload).hex().encode("ascii") + b"\n" + payload)
    old = path.with_name(path.name + ".sig")
    old.write_bytes(key.sign(digest))
    return [manifest, old]


def check(path: Path, version: str) -> str | None:
    """Why the app would refuse this installer with the files beside it, or None."""
    try:
        manifest = path.with_name(path.name + ".manifest").read_bytes()
        old = path.with_name(path.name + ".sig").read_bytes()
    except FileNotFoundError as missing:
        return f"{Path(missing.filename).name} is missing"
    if not update_verify.signed_by_any(update_verify.PUBLIC_KEYS, old, update_verify.file_digest(path)):
        return f"{path.name}.sig does not verify under the key the app pins"
    return update_verify.refusal(
        path, offered=version, digest=None, signature=None, manifest=manifest, installed=BEFORE_ANY_RELEASE
    )


def _fail(reason: str) -> int:
    print(f"::error::{reason}", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Sign or check a release installer.")
    parser.add_argument("--version", required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("installers", nargs="+", type=Path)
    asked = parser.parse_args(argv)
    seed = os.environ.get("UPDATE_SIGNING_KEY", "")
    if not asked.check and not seed.strip():
        return _fail("UPDATE_SIGNING_KEY is not set, so the installer cannot be signed")
    for path in asked.installers:
        if not path.is_file():
            return _fail(f"no installer at {path}")
        reason = misnamed(path, asked.version) or (check(path, asked.version) if asked.check else None)
        if reason:
            return _fail(reason)
        if asked.check:
            print(f"checked {path.name}")
            continue
        try:
            print("signed " + ", ".join(made.name for made in sign(path, asked.version, seed)))
        except ValueError:
            return _fail("UPDATE_SIGNING_KEY is not a 64-character hex Ed25519 seed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
