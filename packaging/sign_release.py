"""Signs a release installer for the in-app updater (INBOX 1500, L-general-3820).

Writes two files beside it, each a raw 64-byte Ed25519 signature:

* `<installer>.vsig`, over the version and the SHA-256 together: this file is
  this version. What it covers is `versioned_message` in `core/update_verify.py`,
  read from there so the signer and the app cannot drift apart.
* `<installer>.sig`, over the raw SHA-256 alone. Installs of 0.7.0 and 0.8.0
  know only this one, so it is written for as long as they are to be updated.

The private key is the hex seed in the `UPDATE_SIGNING_KEY` environment variable
(a repository secret in the release workflow); it is never an argument, so it
never reaches a process list or a log.

    python packaging/sign_release.py --version 1.2.3 dist/installer/Tessellate-Setup-1.2.3.exe
    python packaging/sign_release.py --check --version 1.2.3 <a downloaded installer, its two files beside it>

After signing, both files are read back through the app's own check with its own
pinned key. A missing or malformed key, or a signature the app would refuse,
stops the release: shipping one would strand every install.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

_CHECKER = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "core" / "update_verify.py"


def _checker():
    """The app's own check, by path: no app import, so it runs in a bare Python with `cryptography`."""
    spec = importlib.util.spec_from_file_location("update_verify_for_release", _CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pinned_keys() -> tuple[str, ...]:
    """The keys the installed app trusts."""
    return _checker().PUBLIC_KEYS


def _beside(path: Path, suffix: str) -> Path:
    return path.with_name(path.name + suffix)


def sign(path: Path, seed_hex: str, version: str) -> None:
    """Writes `<path>.sig` and `<path>.vsig`."""
    key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(seed_hex.strip()))
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    message = _checker().versioned_message(version, digest.digest())
    _beside(path, ".sig").write_bytes(key.sign(digest.digest()))
    _beside(path, ".vsig").write_bytes(key.sign(message))


def problem(path: Path, version: str) -> str | None:
    """Why the app would refuse this installer as `version`, or None. Each form is
    asked about by itself: one passing must not hide the other."""
    checker, keys = _checker(), pinned_keys()
    files = {suffix: _beside(path, suffix) for suffix in (".sig", ".vsig")}
    for suffix, file in files.items():
        if not file.is_file():
            return f"{file.name} is missing"
    #: The app's own old-form rule stops at one version; 0.7.0 and 0.8.0 have no such rule.
    checker.HASH_ONLY_UP_TO = version
    ask = {"digest": None, "keys": keys, "version": version}
    if checker.refusal(path, signature=files[".sig"].read_bytes(), **ask):
        return f"the app would refuse {files['.sig'].name}"
    if checker.refusal(path, signature=None, version_signature=files[".vsig"].read_bytes(), **ask):
        return f"the app would refuse {files['.vsig'].name} for version {version}"
    return None


def _fail(text: str) -> int:
    print(f"::error::{text}", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Sign an installer for the in-app updater, or check one.")
    parser.add_argument("--version", default="", help="the version this installer is, such as 1.2.3")
    parser.add_argument("--check", action="store_true", help="check the two files beside it; no key needed")
    parser.add_argument("installers", nargs="*", type=Path)
    args = parser.parse_args(argv)
    seed = os.environ.get("UPDATE_SIGNING_KEY", "")
    if not args.check and not seed.strip():
        return _fail("UPDATE_SIGNING_KEY is not set, so the installer cannot be signed")
    if not args.installers:
        return _fail("no installer to sign")
    try:
        _checker().versioned_message(args.version, b"")
    except ValueError:
        return _fail("--version must be the installer's own version, such as 1.2.3")
    for path in args.installers:
        if not args.check:
            try:
                sign(path, seed, args.version)
            except ValueError:
                return _fail("UPDATE_SIGNING_KEY is not a 64-character hex Ed25519 seed")
        reason = problem(path, args.version)
        if reason:
            return _fail(reason)
        print(f"{'checked' if args.check else 'signed'} {path.name} as {args.version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
