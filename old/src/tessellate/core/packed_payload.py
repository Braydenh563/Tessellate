"""Audit payload text kept compressed (L-general-1571, 1563).

An event's payload holds whole field values (`before` and `after`), and for a note that is its whole body, a
second copy of what `entries` and `entry_revisions` hold: 8.5 MB of a 27 MB scratch notebook. A long string in a
payload is stored as `{"~tz1": "<base64 of zlib>"}` when that is smaller, and read back as the string, so every
reader (undo, replay, history, compaction, export) still sees the plain dict. A row written before this stays plain
and reads back unchanged. The same rule `PackedText` and `packed_vector` follow.
"""

from __future__ import annotations

import base64
import zlib
from typing import Any

from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator

MARK = "~tz1"
#: Shorter text is not worth the wrapper.
MIN_CHARS = 200
#: Payloads nest `{"before": {"content": ...}}`; deeper values are board JSON strings, left whole.
MAX_DEPTH = 4


def _deflate(raw: bytes, ref: bytes | None) -> str:
    """zlib of `raw`, primed with `ref` (the edit's other side) so a small edit costs the edit, not the note again."""
    packer = zlib.compressobj(9, zlib.DEFLATED, 15, 9, zlib.Z_DEFAULT_STRATEGY, ref[-32768:]) if ref else zlib.compressobj(9)
    return base64.b64encode(packer.compress(raw) + packer.flush()).decode("ascii")


def _inflate(packed: str, ref: bytes | None) -> str:
    unpacker = zlib.decompressobj(15, ref[-32768:]) if ref else zlib.decompressobj()
    return (unpacker.decompress(base64.b64decode(packed)) + unpacker.flush()).decode("utf-8")


def _pack_text(text: str, ref: str | None = None) -> Any:
    raw = text.encode("utf-8")
    packed = _deflate(raw, ref.encode("utf-8") if ref else None)
    if len(packed) + 12 >= len(raw):
        return text
    return {MARK: packed, "ref": 1} if ref else {MARK: packed}


def _walk(value: Any, leaf, depth: int) -> Any:  # noqa: ANN001
    if isinstance(value, dict):
        if depth < MAX_DEPTH:
            return {key: _walk(item, leaf, depth + 1) for key, item in value.items()}
        return value
    if isinstance(value, list):
        return [_walk(item, leaf, depth + 1) for item in value] if depth < MAX_DEPTH else value
    return leaf(value)


def _long(value: Any) -> bool:
    return isinstance(value, str) and len(value) >= MIN_CHARS


def pack(payload: Any) -> Any:
    """A copy of `payload` with every long string packed; the caller's own value is not touched.

    An event's `after` field is packed against its `before` (`"ref": 1`: the other side of the same edit), so an edited
    note's second copy costs only what changed."""
    packed = _walk(payload, lambda v: _pack_text(v) if _long(v) else v, 0)
    if isinstance(payload, dict) and isinstance(payload.get("before"), dict) and isinstance(payload.get("after"), dict):
        for key, after in payload["after"].items():
            before = payload["before"].get(key)
            if _long(after) and _long(before):
                packed["after"][key] = _pack_text(after, before)
    return packed


def unpack(payload: Any, before: dict | None = None, key: str = "") -> Any:
    """`payload` with every packed string read back; a payload that holds none is returned as it is."""
    if isinstance(payload, dict):
        if isinstance(payload.get(MARK), str):
            ref = (before or {}).get(key) if payload.get("ref") else None
            return _inflate(payload[MARK], ref.encode("utf-8") if isinstance(ref, str) else None)
        out = {name: unpack(item) for name, item in payload.items() if name != "after"}
        if "after" in payload:
            after = payload["after"]
            out["after"] = {name: unpack(item, out.get("before") if isinstance(out.get("before"), dict) else None, name) for name, item in after.items()} if isinstance(after, dict) else unpack(after)
        return out
    if isinstance(payload, list):
        return [unpack(item) for item in payload]
    return payload


class PackedJSON(TypeDecorator):
    """A JSON column whose long strings are kept compressed; `payload["private"]` and the other top-level keys stay
    queryable, which is why the value is packed and not the whole document."""

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value, dialect):  # noqa: ANN001, ANN201
        return pack(value) if isinstance(value, (dict, list)) else value

    def process_result_value(self, value, dialect):  # noqa: ANN001, ANN201
        return unpack(value) if isinstance(value, (dict, list)) else value
