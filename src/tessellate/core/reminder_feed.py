"""The link a calendar app follows: one per space, read-only and revocable.

A calendar app cannot sign in, so the address itself is the permission
(L-general-7806). The token is an HMAC of the space and a serial under a key
kept in the data folder, owner-only, the way a notification's token is
(`core/reminder_token.py`): the database and a backup hold the serial, which
is not enough to make the address, and Settings can show the address again.
A new serial, or none, stops the old address on the next request.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from pathlib import Path

from tessellate.core import reminder_token

_KEY_FILE = "reminder_feed.key"
#: The preference: {space id: serial}. Empty, and so off, until a link is made.
PREF = "reminder_feeds"


def _serials(config) -> dict[str, str]:  # noqa: ANN001
    saved = config.get_preference(PREF, {})
    return dict(saved) if isinstance(saved, dict) else {}


def token_for(config, space: str) -> str:  # noqa: ANN001
    """The space's token, or "" while it has no link."""
    serial = _serials(config).get(space)
    if not serial:
        return ""
    key = reminder_token.key_in(Path(config.data_dir) / _KEY_FILE)
    mac = hmac.new(key, f"{space}|{serial}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode("ascii").rstrip("=")


def renew(config, space: str) -> str:  # noqa: ANN001
    """A new link for the space, which ends the one before."""
    config.set_preference(PREF, {**_serials(config), space: secrets.token_hex(8)})
    return token_for(config, space)


def revoke(config, space: str) -> None:  # noqa: ANN001
    config.set_preference(PREF, {k: v for k, v in _serials(config).items() if k != space})


def revoke_all(config) -> None:  # noqa: ANN001
    """End every link: they are permissions handed out, so they go with the tool tokens and the paired computers."""
    if _serials(config):
        config.set_preference(PREF, {})


def space_of(config, token: str) -> str:  # noqa: ANN001
    """The space a token opens, or "". Every link is compared, in constant time."""
    found = ""
    for space in _serials(config):
        if token and hmac.compare_digest(token_for(config, space).encode(), token.encode()):
            found = space
    return found
