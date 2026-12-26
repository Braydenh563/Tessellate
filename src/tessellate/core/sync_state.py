"""What this data folder knows about sync (WORLD_CLASS_PLAN B6, decisions 2 and 8).

One small file, `sync-state.json` (0600, beside `lan-trust.json`): this
folder's random device id, and per peer the cursor into that peer's event
log, when the last pull ran and how it ended. Kept out of preferences for
the reason `lantrust` gives: `PUT /preferences` must not reach it, and a
file that cannot be read gives safe defaults (a new device id would only
mean the other computer sees a new peer, and a lost cursor only means the
next pull starts over, which the idempotent apply makes harmless).
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import json
import os
import secrets
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tessellate.core.atomic_io import atomic_write_text

FILE_NAME = "sync-state.json"

#: Held around every read-then-write below: the pair route, a pass being issued and the first
#: device id all run outside `sync_pull.RUNNING`, so without it two threads lose each other's update.
_LOCK = threading.RLock()


def _locked(fn: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(fn)
    def run(*args: Any, **kwargs: Any) -> Any:
        with _LOCK:
            return fn(*args, **kwargs)

    return run


def _path(data_dir: Path) -> Path:
    return Path(data_dir) / FILE_NAME


def _read(data_dir: Path) -> dict:
    try:
        raw = json.loads(_path(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _write(data_dir: Path, state: dict) -> None:
    path = _path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    # A unique temp file (mkstemp is 0600) so no two writers ever share one.
    atomic_write_text(path, json.dumps(state, indent=1))
    with contextlib.suppress(OSError):
        os.chmod(path, 0o600)


@_locked
def device_id(data_dir: Path) -> str:
    """This folder's sync name, made once: 12 hex characters, never shown as a secret."""
    state = _read(data_dir)
    found = state.get("device")
    if isinstance(found, str) and len(found) == 12 and found.isalnum():
        return found
    state["device"] = secrets.token_hex(6)
    _write(data_dir, state)
    return state["device"]


@_locked
def reset_device(data_dir: Path) -> str:
    """A new sync id for this folder, for a notebook folder that was copied to a second computer (INBOX 1783).

    What was tied to the old id goes: every peer's cursor and agreed hashes (so the next pull starts clean), the
    paired computer and the passes issued to others (both pair again). `arrived` stays: it says where each item
    from another computer landed here, and without it every document and file would be fetched a second time."""
    state = _read(data_dir)
    state = {"device": secrets.token_hex(6), **({"arrived": state["arrived"]} if "arrived" in state else {})}
    _write(data_dir, state)
    return state["device"]


def peer(data_dir: Path, name: str) -> dict:
    """What is known about one peer; `cursor` 0 when it was never pulled."""
    found = _read(data_dir).get("peers", {}).get(name)
    found = found if isinstance(found, dict) else {}
    cursor = found.get("cursor")
    return {**found, "cursor": cursor if isinstance(cursor, int) and cursor > 0 else 0}


@_locked
def save_peer(data_dir: Path, name: str, **fields: object) -> dict:
    """Merge `fields` into the peer's record and stamp the time of the try."""
    state = _read(data_dir)
    peers = state.get("peers") if isinstance(state.get("peers"), dict) else {}
    record = {**peer(data_dir, name), **fields, "tried_at": time.time()}
    state["peers"] = {**peers, name: record}
    _write(data_dir, state)
    return record


def _peers(data_dir: Path) -> list[dict]:
    peers = _read(data_dir).get("peers")
    return [row for row in peers.values() if isinstance(row, dict)] if isinstance(peers, dict) else []


def agreed(data_dir: Path, name: str) -> dict[str, dict]:
    """{"kind|sid": the peer's document, board or file when last read}: its `hash`, its time `at`, what it `had`, whether
    it was `taken` here, and this computer's own time then (`mine`). An older version kept the hash alone."""
    found = peer(data_dir, name).get("synced")
    rows = found.items() if isinstance(found, dict) else ()
    return {key: was if isinstance(was, dict) else {"hash": was} for key, was in rows}


def taken_from_peers(data_dir: Path) -> dict[str, list[str]]:
    """{"kind|sid": each version of it this computer took from a peer}, for the peer to know its own by."""
    out: dict[str, list[str]] = {}
    for row in _peers(data_dir):
        synced = row.get("synced")
        for key, was in synced.items() if isinstance(synced, dict) else ():
            if isinstance(was, dict) and was.get("taken"):
                out.setdefault(key, []).append(f"{was['hash']}@{was.get('at')}")
    return out


#: What a peer's record says of a notebook that a backup has just replaced.
_FROM_BEFORE = ("synced", "rows", "spaces", "attached", "attached_contact", "held")


def behind(data_dir: Path, name: str = "") -> bool:
    """Whether this notebook is still an older one than the peer (or any peer) may have the later rows of."""
    done = _read(data_dir).get("caught_up")
    return isinstance(done, list) and (name not in done if name else not done)


@_locked
def caught_up(data_dir: Path, name: str) -> None:
    """Everything a backup put back here lost has come from this peer, if it had it."""
    if behind(data_dir, name):
        state = _read(data_dir)
        state["caught_up"] = [*state["caught_up"], name]
        _write(data_dir, state)


@_locked
def restored(data_dir: Path) -> None:
    """A backup was put back: what is missing from it was not deleted here, so it may come from the peers again, each
    read from the start, this computer's own notes included, till a pull from it ends well (`caught_up`)."""
    state = _read(data_dir)
    peers = state.get("peers") if isinstance(state.get("peers"), dict) else {}
    state["peers"] = {name: {k: v for k, v in row.items() if k not in _FROM_BEFORE} | {"cursor": 0} for name, row in peers.items()}
    state["restored"] = True
    state.pop("pictures_checked", None)  # an older version may have made it
    state["caught_up"] = []  # a peer never read from has no record to say it in
    _write(data_dir, state)


@_locked
def take_restored(data_dir: Path) -> bool:
    """Whether a backup was put back since the last pull; asked once."""
    state = _read(data_dir)
    if not state.pop("restored", False):
        return False
    _write(data_dir, state)
    return True


def held_with_peers(data_dir: Path, kind: str) -> dict[str, list[tuple[str, str]]]:
    """{sid: (what each paired computer's copy of the row was when it was last taken from there, what it became here)}
    (`entry/sync_rows.py`).
    One that was read and not taken, ours being later, has a third part and is left out."""
    out: dict[str, list[tuple[str, str]]] = {}
    for row in _peers(data_dir):
        rows = row.get("rows")
        for sid, was in ((rows if isinstance(rows, dict) else {}).get(kind) or {}).items():
            if len(was) == 2:
                out.setdefault(sid, []).append((was[0], was[1]))
    return out


def spaces_with_peers(data_dir: Path) -> dict[str, list[str]]:
    """{"kind|sid": where each paired computer had the item when it was last taken from there} (`entry/sync_spaces.py`)."""
    out: dict[str, list[str]] = {}
    for row in _peers(data_dir):
        base = row.get("spaces")
        for name, was in (base if isinstance(base, dict) else {}).items():
            if len(was) == 2:
                out.setdefault(name, []).append(was[0])
    return out


@_locked
def pictures_checked(data_dir: Path, done: bool | None = None) -> bool:
    """Whether every picture a private note shows was marked as private once with the notebook open; `done` says so."""
    state = _read(data_dir)
    if done is not None and bool(state.get("pictures_checked")) != done:
        state["pictures_checked"] = done
        _write(data_dir, state)
    return bool(state.get("pictures_checked"))


def files_coming(data_dir: Path, name: str | None = None) -> int:
    """How many files a sync has told of and not brought yet, from one computer or all of them."""
    rows = [peer(data_dir, name)] if name else _peers(data_dir)
    return len({(kind, i) for row in rows for kind, ids in (row.get("coming") or {}).items() for i in ids})


def coming(data_dir: Path, kind: str) -> set[int]:
    """The rows of `kind` whose file a sync has not brought yet (`entry/sync_bytes.py`)."""
    return {i for row in _peers(data_dir) for i in (row.get("coming") or {}).get(kind, [])}


def last_peer(data_dir: Path) -> tuple[str, dict] | None:
    """The peer pulled from most recently, for the Settings line."""
    peers = _read(data_dir).get("peers")
    if not isinstance(peers, dict) or not peers:
        return None
    rows = [(name, row) for name, row in peers.items() if isinstance(row, dict)]
    if not rows:
        return None
    return max(rows, key=lambda pair: pair[1].get("tried_at") or 0)



# --- the sync pass (decision 11): this computer's side ---------------------------


def _pass_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()


@_locked
def issue_pass(data_dir: Path, device: str) -> str:
    """A new pass for the allowed device `device` (its `lantrust` hash); only the hash is kept.

    One pass per device: pairing again replaces the old one."""
    raw = secrets.token_urlsafe(32)
    state = _read(data_dir)
    passes = state.get("passes") if isinstance(state.get("passes"), dict) else {}
    kept = {h: d for h, d in passes.items() if d != device}
    state["passes"] = {**kept, _pass_hash(raw): device}
    _write(data_dir, state)
    return raw


@_locked
def revoke_passes(data_dir: Path) -> None:
    """End every pass this computer issued (L-world-class-929): a password change, a re-key, a restore and
    Lock everywhere end every session, and a pass is a session that outlives restarts, so it ends with them."""
    state = _read(data_dir)
    if state.get("passes"):
        state["passes"] = {}
        _write(data_dir, state)


def pass_device(data_dir: Path, raw: str | None) -> str:
    """The device a pass was issued to, or '' for no such pass."""
    if not raw or len(raw) > 100:
        return ""
    passes = _read(data_dir).get("passes")
    found = passes.get(_pass_hash(raw)) if isinstance(passes, dict) else None
    return found if isinstance(found, str) else ""


# --- the paired computer (decision 10): the other side's address and pass -------


def link(data_dir: Path) -> dict:
    """The paired computer as stored, or {} when none is paired."""
    found = _read(data_dir).get("link")
    return found if isinstance(found, dict) else {}


@_locked
def save_link(data_dir: Path, **fields: object) -> dict:
    state = _read(data_dir)
    state["link"] = {**link(data_dir), **fields}
    _write(data_dir, state)
    return state["link"]


@_locked
def forget_link(data_dir: Path) -> None:
    state = _read(data_dir)
    state.pop("link", None)
    _write(data_dir, state)


# --- documents and files from another computer (decision 13) -----------------------


def _landed(value: object) -> list | None:
    if isinstance(value, int):
        return [value, ""]
    ok = isinstance(value, list) and len(value) == 2 and isinstance(value[0], int) and isinstance(value[1], str)
    return value if ok else None


def arrived(data_dir: Path) -> dict[str, dict[str, list]]:
    """{kind: {sid: [local id, mark]}} for each document and file that came from another computer.

    The mark (`sync_extras.mark`) tells the row that landed from a later one that took its freed id."""
    found = _read(data_dir).get("arrived")
    if not isinstance(found, dict):
        return {}
    return {kind: {s: _landed(i) for s, i in rows.items() if _landed(i)}
            for kind, rows in found.items() if isinstance(rows, dict)}


@_locked
def save_arrived(data_dir: Path, kind: str, sid: str, local_id: int | None, mark: str = "") -> None:
    """Remember (or, with None, forget) where an item from another computer landed here."""
    state = _read(data_dir)
    rows = arrived(data_dir)
    kept = {s: i for s, i in rows.get(kind, {}).items() if s != sid}
    if local_id is not None:
        kept[sid] = [local_id, mark]
    state["arrived"] = {**rows, kind: kept}
    _write(data_dir, state)


@_locked
def save_arrived_many(data_dir: Path, marks: list[tuple[str, str, int | None, str]]) -> None:
    """`save_arrived` for a batch of (kind, sid, local id or None, mark): one write, not one each."""
    if not marks:
        return
    state = _read(data_dir)
    rows = arrived(data_dir)
    for kind, sid, local_id, stamp in marks:
        kept = {s: i for s, i in rows.get(kind, {}).items() if s != sid}
        if local_id is not None:
            kept[sid] = [local_id, stamp]
        rows = {**rows, kind: kept}
    state["arrived"] = rows
    _write(data_dir, state)
