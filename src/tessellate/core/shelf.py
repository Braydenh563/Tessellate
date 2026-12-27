"""A shelf: one read-only file of many short texts, each found by its key without reading the rest.

The offline dictionary and reference (`ai/composer_reference.py`) hold tens of thousands of entries. As one JSON file each
would cost its whole size in memory and a slow first question, so the texts sit in small compressed blocks behind an
index of keys: a look-up unpacks one block. The file is made by `scripts/build_reference.py` and only read here.

Layout: b"SHELF1", the index's length in four bytes, the index (zlib JSON: `about`, `ends`, `keys`), then the blocks.
"""

from __future__ import annotations

import functools
import json
import struct
import zlib
from pathlib import Path

MAGIC = b"SHELF1"
#: Texts to a block: small enough that one look-up is a fraction of a millisecond.
PER_BLOCK = 48
#: What a file cut short or written wrong raises: bytes that do not unpack, and an index or a block of another shape.
_DAMAGED = (OSError, ValueError, TypeError, KeyError, IndexError, struct.error, zlib.error)


def write(path: Path, rows: list[tuple[str, object]], about: dict) -> int:
    """Writes the shelf and returns its size. `rows` are (key, value) pairs, the value anything JSON holds."""
    blocks = [zlib.compress(json.dumps([v for _k, v in rows[i:i + PER_BLOCK]], ensure_ascii=False, separators=(",", ":")).encode(), 9)
              for i in range(0, len(rows), PER_BLOCK)]
    ends, at = [], 0
    for block in blocks:
        at += len(block)
        ends.append(at)
    index = zlib.compress(json.dumps({"about": about, "ends": ends, "keys": [k for k, _v in rows]}, ensure_ascii=False, separators=(",", ":")).encode(), 9)
    data = b"".join([MAGIC, struct.pack(">I", len(index)), index, *blocks])
    path.write_bytes(data)
    return len(data)


class Shelf:
    """A shelf file open for reading. A missing or damaged file is an empty shelf: the reference is a help, never a need."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.about: dict = {}
        self.places: dict[str, int] = {}
        self._ends: list[int] = []
        self._start = 0
        try:
            with path.open("rb") as f:
                if f.read(len(MAGIC)) != MAGIC:
                    return
                size = struct.unpack(">I", f.read(4))[0]
                index = json.loads(zlib.decompress(f.read(size)))
            about, ends, places = dict(index["about"]), [int(end) for end in index["ends"]], {str(key): i for i, key in enumerate(index["keys"])}
        except _DAMAGED:
            return
        self.about, self._ends, self.places = about, ends, places
        self._start = len(MAGIC) + 4 + size
        self._block = functools.lru_cache(maxsize=16)(self._read_block)

    def __contains__(self, key: str) -> bool:
        return key in self.places

    def _read_block(self, number: int) -> list:
        start = self._ends[number - 1] if number else 0
        with self.path.open("rb") as f:
            f.seek(self._start + start)
            return json.loads(zlib.decompress(f.read(self._ends[number] - start)))

    def get(self, key: str) -> object | None:
        place = self.places.get(key)
        if place is None:
            return None
        try:
            return self._block(place // PER_BLOCK)[place % PER_BLOCK]
        except _DAMAGED:
            return None
