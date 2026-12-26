"""The page this launch opened proves it is on this computer, whatever a filter adds to its requests.

The owner, 2026-12-26: an ad blocker added `X-Forwarded-For` with a made-up public address to every request, the app's
own window included, and the app then took its own window for another device. Those headers still mean "somebody else"
(a tunnel sends them too), so the rule for them is not loosened: a page that carries this proof is the one exception.

- **A ticket** is minted by the running copy, for the page it opens itself or for a second launch that can read
  `instance.lock`. It rides in the page address's fragment, which no server, log or Referer sees, works once and for
  `TICKET_SECONDS`.
- **A proof** is what the ticket buys (`POST /auth/here`): a cookie no script can read. Only its hash is kept, in this
  process's memory, so it ends with the launch.
- **A restart asked for by a proven page** gives that page a new proof for the next copy, which is handed the hash
  alone (`CARRY_ENV`); this copy never takes it.

Neither signs anyone in: they say where the page is, and the password or PIN is asked for as always.
`tests/test_launch_proof.py`; the threat note is in docs/ARCHITECTURE.md.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from collections.abc import Callable
from urllib.parse import urlsplit

TICKET_SECONDS = 120.0
#: Tickets waiting and proofs alive at once; the oldest goes first (each open of the app makes one or two).
MAX_TICKETS = 16
MAX_PROOFS = 64
CARRY_ENV = "TESSELLATE_HERE_NEXT"
#: The page that trades the ticket for the cookie and goes on to the app.
DOOR = "/origin-bridge.html"

_lock = threading.Lock()
_tickets: dict[str, float] = {}
_proofs: dict[str, None] = {}


def _now() -> float:  # a seam: tests give it a fixed clock
    return time.monotonic()


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _known(secret: str, held: dict) -> str | None:
    """The key in `held` for `secret`, every one compared in constant time."""
    asked, found = _hash(secret), None
    for one in held:
        if hmac.compare_digest(one, asked):
            found = one
    return found


def _keep(held: dict, key: str, value: float | None, most: int) -> None:
    held[key] = value
    while len(held) > most:
        held.pop(next(iter(held)))


def ticket() -> str:
    """A new one-time ticket."""
    made = secrets.token_urlsafe(32)
    with _lock:
        for old in [one for one, until in _tickets.items() if until < _now()]:
            del _tickets[old]
        _keep(_tickets, _hash(made), _now() + TICKET_SECONDS, MAX_TICKETS)
    return made


def redeem(given: str) -> str | None:
    """The proof `given` buys, once; None for a ticket spent, too old or never made."""
    with _lock:
        key = _known(given, _tickets)
        if key is None or _tickets.pop(key) < _now():
            return None
        proof = secrets.token_urlsafe(32)
        _keep(_proofs, _hash(proof), None, MAX_PROOFS)
    return proof


def proves(given: str) -> bool:
    with _lock:
        return _known(given, _proofs) is not None


def for_next_launch() -> str:
    """A proof the copy a restart starts will take, and this one does not."""
    proof = secrets.token_urlsafe(32)
    os.environ[CARRY_ENV] = _hash(proof)
    return proof


def take_carried() -> None:
    """At start: the proof the last copy handed on. Out of the environment at once, so no child inherits it."""
    carried = os.environ.pop(CARRY_ENV, "")
    if re.fullmatch(r"[0-9a-f]{64}", carried):
        with _lock:
            _keep(_proofs, carried, None, MAX_PROOFS)


def reset() -> None:
    with _lock:
        _tickets.clear()
        _proofs.clear()


def entry(url: str, mint: Callable[[], str], capture: bool = False) -> str:
    """`url`, an address of the app's own, opened through the door with a ticket. The carry-over page on 127.0.0.1 goes
    on to another host, where a cookie does not follow, so it is given a second one. `url` as it is with no ticket."""
    first = mint()
    if not first:
        return url
    parts = urlsplit(url)
    said = f"here={first}" + (f"&then={mint()}" if parts.path == DOOR else "") + ("&capture" if capture else "")
    return parts._replace(path=DOOR, fragment=said).geturl()
