"""Fetch the models the installers carry, at build time (LEDGER 2900).

    python packaging/fetch_bundled.py [--out bundled-models] [--all]

Reads `src/tessellate/data/bundled_pins.json`, downloads each file from the pinned
commit, and keeps it only when its size and sha256 are the pinned ones. The folder
is git-ignored and both PyInstaller specs and the Dockerfile copy it. A file that
already matches is not fetched again.

A model whose pin says `"only": "windows"` (the two that read text in pictures) is
fetched for that build alone. `TESSELLATE_BUNDLE_FOR=windows` makes any computer's
build carry what the Windows one does, which is how it is measured and tried here.

Standard library only, and no import of the app: the release workflow and the
Docker build run it before anything is installed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / "src" / "tessellate" / "data" / "bundled_pins.json"
LICENCES = Path(__file__).resolve().parent / "licences"
#: `core/bundled._HOSTS`, held equal by the test that serves files by its addresses.
HOSTS = {
    "huggingface": "https://huggingface.co/{source}/resolve/{revision}/{path}",
    "github": "https://raw.githubusercontent.com/{source}/{revision}/{path}",
}
_CHUNK = 256 * 1024
#: Waits before another try: a release build must not fail on one dropped connection.
_WAITS = (3, 10, 30)


def carried(model: dict, system: str) -> bool:
    """Whether the build for `system` ("windows", "linux") carries this pinned model."""
    return model.get("only") in (None, system)


def system() -> str:
    """What this build is for: this computer, unless `TESSELLATE_BUNDLE_FOR` names another."""
    return os.environ.get("TESSELLATE_BUNDLE_FOR") or ("windows" if sys.platform == "win32" else "linux")


def _open(url: str):  # noqa: ANN202
    request = urllib.request.Request(url, headers={"User-Agent": "Tessellate-build"})
    for wait in (*_WAITS, None):
        try:
            return urllib.request.urlopen(request, timeout=60)  # noqa: S310  # https, from HOSTS
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            code = getattr(exc, "code", 0)
            if wait is None or (code and code != 429 and code < 500):
                raise
            print(f"  {exc}; trying again in {wait} s", flush=True)
            time.sleep(wait)
    raise AssertionError("unreachable")


def _matches(path: Path, item: dict) -> bool:
    if not path.is_file() or path.stat().st_size != item["size"]:
        return False
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest() == item["sha256"]


def _fetch(url: str, target: Path, item: dict, open_url) -> None:  # noqa: ANN001
    part = target.with_name(target.name + ".part")
    digest, received = hashlib.sha256(), 0
    try:
        with open_url(url) as response, part.open("wb") as out:
            while chunk := response.read(_CHUNK):
                received += len(chunk)
                if received > item["size"]:
                    raise SystemExit(f"{item['name']} is bigger than its pin: {url}")
                digest.update(chunk)
                out.write(chunk)
        if received != item["size"] or digest.hexdigest() != item["sha256"]:
            raise SystemExit(f"{item['name']} is not the pinned file (sha256 {digest.hexdigest()}): {url}")
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)


def fetch_setup_extras(out: Path, *, open_url=_open) -> None:  # noqa: ANN001
    """The downloads Setup carries for a PC with no network (L-general-740): the Tools
    package's, pinned where the app pins them, each saved under its sha256, which is
    how the app finds it (`core/extra_downloads._carried`)."""
    from tessellate.core.extras import EXTRAS_BY_ID

    out.mkdir(parents=True, exist_ok=True)
    for download in EXTRAS_BY_ID["needle"].downloads:
        if download.platform not in ("", "windows-x86_64"):
            continue
        target = out / download.sha256
        item = {"name": download.url.rsplit("/", 1)[-1], "sha256": download.sha256, "size": download.size}
        if _matches(target, item):
            continue
        target.unlink(missing_ok=True)
        _fetch(download.url, target, item, open_url)
        print(f"carried by Setup: {item['name']}, {item['size']:,} bytes, sha256 ok", flush=True)


def fetch_all(out: Path, *, pins_path: Path = PINS, open_url=_open, build_for: str | None = None) -> None:  # noqa: ANN001
    """Every pinned file (`build_for`: only that build's) into `out/<folder>/`, and the licence texts beside them."""
    pins = json.loads(pins_path.read_text(encoding="utf-8"))
    for model in pins["models"]:
        if build_for and not carried(model, build_for):
            continue
        folder = out / model["folder"]
        folder.mkdir(parents=True, exist_ok=True)
        for item in model["files"]:
            target = folder / item["name"]
            if _matches(target, item):
                continue
            target.unlink(missing_ok=True)
            url = HOSTS[model["host"]].format(source=model["source"], revision=model["revision"], path=item["path"])
            _fetch(url, target, item, open_url)
            print(f"{model['label']}: {item['name']}, {item['size']:,} bytes, sha256 ok", flush=True)
    shutil.copytree(LICENCES, out / "licences", dirs_exist_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "bundled-models")
    parser.add_argument("--all", action="store_true", help="every pinned model, whichever build carries it")
    args = parser.parse_args()
    fetch_all(args.out, build_for=None if args.all else system())
    if system() == "windows":
        fetch_setup_extras(ROOT / "setup-extras")
    return 0


if __name__ == "__main__":
    sys.exit(main())
