"""The fingerprint of a text, for "has it changed under me" (the save check is `api/edit_conflicts`)."""

from __future__ import annotations

import hashlib


def content_hash(text: str | None) -> str:
    """A short, stable fingerprint of a text: 16 hex characters of SHA-256.

    Sixty-four bits is far past what two versions of one note could collide
    in, and short enough to ride on every list row for free.
    """
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]
