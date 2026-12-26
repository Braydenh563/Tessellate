"""Sync now: pull the other computer's segments until its log is drained (WORLD_CLASS_PLAN B6).

Decision 9: the transport is one object, `name` (the other computer's device
id, learned at pairing) and `fetch(since, me)` returning a segment (with
`manifest`, `items` and `file` for documents, boards and files, decision
13), so the LAN fetch, the tests' fake and the shared-folder transport
(`entry/folder_sync.py`, decision 14) share this loop and `sync_segments.apply_segment`. A transport raises `OSError` when
the other computer does not answer.

The cursor moves only after a whole segment has been applied, and an apply
cut off part way is applied again from the same cursor: each note's apply is
a no-op the second time (decision 8).

The LAN fetch is `entry/sync_link.py` (decisions 10 and 11): once pairing
has stored a pass, `transport` reads it from disk. Until then Sync now
answers `NOT_PAIRED`.
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Callable, Protocol

from sqlalchemy.orm import Session

from tessellate.core import sync_state, vault
from tessellate.entry import sync_keys, sync_link
from tessellate.entry.sync_extras_apply import pull_extras
from tessellate.entry.sync_segments import (
    DAMAGED,
    SAME_ID,
    SegmentError,
    apply_segment,
    last_problem,
)

logger = logging.getLogger("tessellate.sync")

NOT_PAIRED = "No other computer is paired for sync yet; this one is unchanged."
OFFLINE = "The other computer did not answer; nothing changed here."
CUT_OFF = "The other computer stopped answering; what had come is kept, and Sync now brings the rest."
STOPPED = "Sync stopped part way; Sync now picks up where it stopped."
LEFT_OUT = "Something from the other computer arrived damaged and was left out; the rest was synced."
WRONG_PEER = "The answer came from a different computer than the paired one; nothing was applied."
BUSY = "A sync is already running; this one waits for it."
#: One sync at a time, over the home network or through a folder: both write `sync-state.json` (decision 14).
RUNNING = threading.Lock()
#: A log longer than this many segments is pulled over more than one press.
MAX_ROUNDS = 500


class Transport(Protocol):
    name: str
    #: Set by the pull: this computer's own notes are asked for too (`sync_state.restored`).
    whole: bool

    def fetch(self, since: int, me: str) -> dict:
        """The segment after `since`, for the computer `me`; raises OSError when unanswered."""

    def manifest(self, me: str) -> dict:
        """The documents, boards and files manifest, as `sync_extras.manifest` builds it."""

    def items(self, kind: str, sids: list[str], me: str) -> list:
        """The state of each named item of one kind."""

    def file(self, sid: str, me: str) -> bytes | None:
        """An attached file's bytes, or None when it is not there yet."""


#: Another way to reach the paired computer, tried before the stored LAN link (the tests' fake).
_transport: Callable[[], Transport | None] = lambda: None  # noqa: E731  # only the LAN link so far


def transport(data_dir: Path) -> Transport | None:
    registered = _transport()
    return registered if registered is not None else sync_link.load(data_dir)


def _back_to_what_waited(data_dir: Path, name: str) -> None:
    """Private notes that came while this notebook was locked are read again now it is not: the cursor goes back
    to the segment that brought the first of them (reading one twice changes nothing)."""
    held = sync_state.peer(data_dir, name).get("held")
    if isinstance(held, dict) and isinstance(held.get("since"), int) and vault.key() is not None:
        cursor = min(held["since"], sync_state.peer(data_dir, name)["cursor"])
        sync_state.save_peer(data_dir, name, cursor=cursor, held=None)


def _again_from_the_start(row: dict, segment: dict) -> bool:
    """The other computer now sends more about each note than it did when this one read them (`sync_facts.CARRIES`)."""
    carries = segment.get("carries")
    return isinstance(carries, int) and row["cursor"] > 0 and carries > (row.get("carries") or 1)


def _fetch(link: Transport, since: int, me: str) -> dict:
    segment = link.fetch(since, me)
    if not isinstance(segment, dict) or segment.get("device") != link.name:
        raise SegmentError(WRONG_PEER if isinstance(segment, dict) else DAMAGED)
    return segment


def _round(session: Session, data_dir: Path, link: Transport, me: str, totals: dict) -> bool:
    """One segment pulled and applied; True while the other computer has more."""
    row = sync_state.peer(data_dir, link.name)
    link.whole = again = sync_state.behind(data_dir, link.name)
    segment = _fetch(link, row["cursor"], me)
    carries = segment.get("carries") if isinstance(segment.get("carries"), int) else 1
    if _again_from_the_start(row, segment):
        # Saved with the cursor in one write: cut off after this, the next pull goes on from where it got to.
        row = sync_state.save_peer(data_dir, link.name, cursor=0, carries=carries)
        segment = _fetch(link, 0, me)
    since = row["cursor"]
    counts = apply_segment(session, me, segment, sync_keys.keys(data_dir), data_dir / "uploads",
                           folder=bool(getattr(link, "withdraws", False)), again=again)
    for key, count in counts.items():
        totals[key] += count
    held = row.get("held") if isinstance(row.get("held"), dict) else None
    if counts["waiting"]:
        held = {"since": held["since"] if held else since, "notes": (held["notes"] if held else 0) + counts["waiting"]}
    sync_state.save_peer(data_dir, link.name, cursor=segment["upto"], held=held, carries=max(carries, row.get("carries") or 1))
    return bool(segment.get("more")) and segment["upto"] > since


def _drain(session: Session, data_dir: Path, link: Transport, totals: dict) -> str:
    """Pull until the other computer has nothing more; the failure sentence, or ''."""
    me = sync_state.device_id(data_dir)
    if link.name == me:  # a notebook folder copied to the other computer: its own notes are not the peer's
        return SAME_ID
    try:
        _back_to_what_waited(data_dir, link.name)
        for _ in range(MAX_ROUNDS):
            if not _round(session, data_dir, link, me, totals):
                break
        held = sync_state.peer(data_dir, link.name).get("held")
        totals["waiting"] = held["notes"] if held else 0  # from an earlier pull too: they still wait
        # Decision 13: documents, boards and files, by state, once the notes are in.
        pull_extras(session, data_dir, link, me, sync_keys.keys(data_dir), totals)
        return LEFT_OUT if totals["damaged"] else ""
    except SegmentError:
        return last_problem()
    except OSError:
        return CUT_OFF if totals["applied"] or totals["links"] else OFFLINE
    except Exception:  # noqa: BLE001  # logged; the sentence is the person's answer, the cursor stays
        logger.exception("sync: a pull stopped part way")
        session.rollback()
        return STOPPED


def pull(session: Session, data_dir: Path) -> dict:
    """Sync now: pull from the paired computer and record how it ended."""
    link = transport(data_dir)
    if link is None:
        return {**status(data_dir), "error": NOT_PAIRED}
    pull_from(session, data_dir, link, "network")
    return status(data_dir)


def pull_from(session: Session, data_dir: Path, link: Transport, via: str) -> dict:
    """Pull everything `link` holds and record how it ended under its name; the counts and the failure sentence.

    `via` ("network" or "folder") names the transport on the shared Settings line (decision 14)."""
    totals = {"applied": 0, "same": 0, "conflicts": 0, "waiting": 0, "links": 0, "damaged": 0}
    error = _drain(session, data_dir, link, totals)
    totals["coming"] = sync_state.files_coming(data_dir, link.name)
    del totals["damaged"]  # said by the sentence
    done = {"error": error, "last": totals, "via": via}
    if not error:
        done["synced_at"] = time.time()
    sync_state.save_peer(data_dir, link.name, **done)
    if not error and not totals["waiting"]:
        sync_state.caught_up(data_dir, link.name)
    return {**totals, "error": error}


def status(data_dir: Path) -> dict:
    """The Settings line: when the last pull ended well, its counts, and its failure sentence."""
    found = sync_state.last_peer(data_dir)
    row = found[1] if found else {}
    last = row.get("last") if isinstance(row.get("last"), dict) else {}
    stored = sync_state.link(data_dir) if transport(data_dir) is not None else {}
    return {
        "paired": bool(stored) or _transport() is not None,
        "address": f"{stored['host']}:{stored['port']}" if stored else "",
        "fingerprint": stored.get("fingerprint", ""),
        "private_readable": bool(stored.get("peer_key")),
        "synced_at": row.get("synced_at"),
        "via": row.get("via") or "network",
        "error": row.get("error") or "",
        "applied": int(last.get("applied") or 0),
        "conflicts": int(last.get("conflicts") or 0),
        "links": int(last.get("links") or 0),
        "waiting": int(last.get("waiting") or 0),
        "coming": int(last.get("coming") or 0),
    }
