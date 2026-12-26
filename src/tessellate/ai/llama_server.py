"""llama.cpp's `llama-server` as a managed local engine (L-chat-873), like the captions helper.

Nothing here connects out by itself: the download is one click on Settings' sheet, refused under the Offline lock,
and it only fetches what the release file names. That file (`<data>/llama-server/release.json`, written by the sheet) is the pin:
per platform a https url and the file's sha256. A download is kept only if the bytes hash to the pin.
The program then runs as a child of the app on 127.0.0.1 and stops when asked or when the app exits.
"""

from __future__ import annotations

import atexit
import hashlib
import http.client
import json
import re
import shutil
import socket
import subprocess
import tarfile
import threading
import time
import urllib.error
import zipfile
from contextlib import closing
from pathlib import Path

from tessellate.core import egress
from tessellate.core.subproc import NO_WINDOW
from tessellate.core.extra_downloads import _open_url, platform_key, url_allowed

#: Where the person finds a release: a link they open in their browser, never fetched here.
RELEASES = "https://github.com/ggml-org/llama.cpp/releases"
MAX_BYTES = 800 * 1024 * 1024
_SHA = re.compile(r"^[0-9a-f]{64}$")
_NAME = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_lock = threading.Lock()
_state: dict = {"proc": None, "port": None, "model": "", "downloading": False, "note": ""}


class EngineError(Exception):
    """A refusal or failure whose message is fit to show."""


def folder() -> Path:
    from tessellate.core.config import ConfigManager

    return ConfigManager().data_dir / "llama-server"


def manifest_path() -> Path:
    return folder() / "release.json"


def set_release(url: str, sha256: str) -> dict:
    """Name this computer's download from the sheet: the address and SHA-256 a llama.cpp release page shows. The
    other platforms in the file are kept, and nothing is written unless the pin reads back as safe."""
    url, sha = url.strip(), sha256.strip().lower().removeprefix("sha256:")
    if not url_allowed(url):
        raise EngineError("Give the release's https address.")
    if not _SHA.match(sha):
        raise EngineError("The SHA-256 is 64 characters, 0 to 9 and a to f. The release page shows it beside the file.")
    try:
        data = json.loads(manifest_path().read_text(encoding="utf-8"))
        assets = dict(data["assets"])
    except (OSError, ValueError, KeyError, TypeError):
        data, assets = {}, {}
    name = url.split("?")[0].lower()
    assets[platform_key()] = {
        "url": url,
        "sha256": sha,
        "unpack": "zip" if name.endswith(".zip") else "tar" if name.endswith((".tar.gz", ".tgz")) else "file",
        "binary": "llama-server.exe" if platform_key().startswith("windows") else "llama-server",
    }
    manifest_path().parent.mkdir(parents=True, exist_ok=True)
    manifest_path().write_text(json.dumps({"version": str(data.get("version", "")), "assets": assets}, indent=2), encoding="utf-8")
    return status()


def pin() -> dict | None:
    """This platform's checked entry from the release file, or None."""
    try:
        data = json.loads(manifest_path().read_text(encoding="utf-8"))
        entry = data["assets"][platform_key()]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(entry, dict):
        return None
    url, sha, size = str(entry.get("url", "")), str(entry.get("sha256", "")).lower(), entry.get("size")
    #: A release file written by hand may state the size; the sheet cannot (a release page shows it rounded).
    unpack, binary = entry.get("unpack", "file"), str(entry.get("binary", ""))
    sized = size is None or (isinstance(size, int) and 0 < size <= MAX_BYTES)
    if not (url_allowed(url) and _SHA.match(sha) and sized):
        return None
    if unpack not in {"file", "tar", "zip"} or not _NAME.match(binary):
        return None
    return {"url": url, "sha256": sha, "size": size, "unpack": unpack, "binary": binary, "version": str(data.get("version", ""))[:40]}


def binary_path() -> Path | None:
    entry = pin()
    found = folder() / "bin" / entry["binary"] if entry else None
    if found is None:
        found = next(iter((folder() / "bin").glob("*")), None) if (folder() / "bin").is_dir() else None
    return found if found and found.is_file() else None


def _unpack(kind: str, fetched: Path, binary: str, bin_dir: Path) -> None:
    """Keep only the one program (by base name), never a path from inside the archive."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    whole = bin_dir / binary
    #: Under another name until it is all there: half a program with the right name read as downloaded.
    target = bin_dir.parent / "unpacked.part"
    if kind == "file":
        shutil.copyfile(fetched, target)
    elif kind == "tar":
        with tarfile.open(fetched) as tar:
            member = next((m for m in tar.getmembers() if m.isfile() and Path(m.name).name == binary), None)
            if member is None:
                raise EngineError(f"{binary} is not in the download.")
            target.write_bytes(tar.extractfile(member).read())  # type: ignore[union-attr]
    else:
        with zipfile.ZipFile(fetched) as archive:
            name = next((n for n in archive.namelist() if not n.endswith("/") and Path(n).name == binary), None)
            if name is None:
                raise EngineError(f"{binary} is not in the download.")
            target.write_bytes(archive.read(name))
    target.chmod(0o755)
    target.replace(whole)


@egress.labelled("Downloading the model engine (llama-server) from its pinned release")
def download() -> dict:
    """Fetch, check the hash, keep the program. Raises `EngineError` with a plain reason; keeps nothing on a miss."""
    if egress.offline_lock():
        raise EngineError("The Offline lock is on. Turn it off in Settings, Privacy, then download.")
    entry = pin()
    if entry is None:
        raise EngineError(f"No download is named for this computer ({platform_key()}). Give its address and SHA-256 first.")
    with _lock:
        if _state["downloading"]:
            raise EngineError("A download is already running.")
        _state["downloading"] = True
    part = folder() / "download.part"
    try:
        part.parent.mkdir(parents=True, exist_ok=True)
        digest, total = hashlib.sha256(), 0
        with _open_url(entry["url"]) as response, part.open("wb") as out:
            while chunk := response.read(1024 * 256):
                total += len(chunk)
                if total > (entry["size"] or MAX_BYTES):
                    raise EngineError("The download is larger than it should be. Nothing was kept.")
                digest.update(chunk)
                out.write(chunk)
        if (entry["size"] and total != entry["size"]) or digest.hexdigest() != entry["sha256"]:
            raise EngineError("The download does not match its SHA-256 (or stated size). Nothing was kept.")
        _unpack(entry["unpack"], part, entry["binary"], folder() / "bin")
    except EngineError:
        raise
    except (OSError, urllib.error.URLError, tarfile.TarError, zipfile.BadZipFile) as exc:
        raise EngineError(f"The download failed: {exc}") from exc
    finally:
        part.unlink(missing_ok=True)
        (folder() / "unpacked.part").unlink(missing_ok=True)
        with _lock:
            _state["downloading"] = False
    return status()


def remove() -> dict:
    stop()
    shutil.rmtree(folder() / "bin", ignore_errors=True)
    return status()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _healthy(port: int) -> bool:
    #: `http.client`, not `urlopen`: that goes through a proxy set in the environment and follows a redirect, and
    #: this must never leave the computer. One connection, to this address, and whatever it answers is the answer.
    try:
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=2)) as conn:
            conn.request("GET", "/health")
            return conn.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False


def running() -> bool:
    proc = _state["proc"]
    return proc is not None and proc.poll() is None


def start(model_path: str, wait_seconds: float = 60.0) -> dict:
    """Start the engine on a free loopback port with one model file; returns once it answers `/health`."""
    binary = binary_path()
    if binary is None:
        raise EngineError("llama-server is not downloaded yet.")
    model = Path(model_path)
    if not model.is_absolute() or not model.is_file() or model.suffix.lower() != ".gguf":
        raise EngineError("Choose a .gguf model file, as a full path.")
    with _lock:
        if running():
            raise EngineError("llama-server is already running. Stop it first.")
        port = _free_port()
        proc = subprocess.Popen(  # noqa: S603  # our own downloaded program, no shell, fixed flags
            [str(binary), "--host", "127.0.0.1", "--port", str(port), "-m", str(model)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
        )
        _state.update(proc=proc, port=port, model=str(model))
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        if not running():
            break
        if _healthy(port):
            return status()
        time.sleep(0.2)
    stop()
    raise EngineError("llama-server did not start (the model may not fit in memory or is not a supported file).")


def _end() -> None:
    """Stop the program and read nothing: also what runs at exit, where asking for the
    status built a config and left a `data/` folder behind (L-general-2902)."""
    with _lock:
        proc = _state["proc"]
        _state.update(proc=None, port=None, model="")
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()


def stop() -> dict:
    _end()
    return status()


def status() -> dict:
    entry = pin()
    return {
        "downloaded": binary_path() is not None,
        "running": running(),
        "port": _state["port"] if running() else None,
        "model": _state["model"] if running() else "",
        "downloading": _state["downloading"],
        "platform": platform_key(),
        "pinned": entry is not None,
        "version": entry["version"] if entry else "",
        "releases": RELEASES,
        "url": entry["url"] if entry else "",
        "sha256": entry["sha256"] if entry else "",
        "offline_lock": egress.offline_lock(),
    }


atexit.register(_end)
