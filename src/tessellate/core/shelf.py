"""A shelf: one read-only file of many short texts, each found by its key without reading the rest.

The offline dictionary and reference (`ai/composer_reference.py`) hold tens of thousands of entries. As one JSON file each
would cost its whole size in memory and a slow first question, so the texts sit in small compressed blocks behind an
index of keys: a look-up unpacks one block. The file is made by `scripts/build_reference.py` and only read here.

Layout: b"SHELF1", the index's length in four bytes, the index (zlib JSON: `about`, `ends`, `keys`), then the blocks.
"""

from __future__ import annotations

import bisect
import functools
import json
import struct
import zlib
from array import array
from collections.abc import Iterator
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


class _Keys:
    """Sorted keys in one run of bytes (UTF-8 keeps their order), not a string object each."""

    def __init__(self, keys: list[str]) -> None:
        held = [key.encode("utf-8", "surrogatepass") for key in keys]
        self._ends = array("I", [0])
        for key in held:
            self._ends.append(self._ends[-1] + len(key))
        self._held = b"".join(held)

    def __len__(self) -> int:
        return len(self._ends) - 1

    def __iter__(self) -> Iterator[str]:
        """The keys as text; `[i]` is the bytes the search compares."""
        return (self[i].decode("utf-8", "surrogatepass") for i in range(len(self)))

    def __getitem__(self, i: int) -> bytes:
        return self._held[self._ends[i] : self._ends[i + 1]]


class Shelf:
    """A shelf file open for reading. A missing or damaged file is an empty shelf: the reference is a help, never a need."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.about: dict = {}
        self.places = _Keys([])  #: the keys, in order
        self._at = array("I")  #: where each key, in order, sits in the shelf
        self._ends: list[int] = []
        self._start = 0
        try:
            with path.open("rb") as f:
                if f.read(len(MAGIC)) != MAGIC:
                    return
                size = struct.unpack(">I", f.read(4))[0]
                index = json.loads(zlib.decompress(f.read(size)))
            about, ends, keys = dict(index["about"]), [int(end) for end in index["ends"]], [str(key) for key in index["keys"]]
        except _DAMAGED:
            return
        self.about, self._ends = about, ends
        self._at = array("I", sorted(range(len(keys)), key=keys.__getitem__))
        self.places = _Keys([keys[i] for i in self._at])
        self._start = len(MAGIC) + 4 + size
        self._block = functools.lru_cache(maxsize=4)(self._read_block)

    def __contains__(self, key: str) -> bool:
        return self._place(key) is not None

    def _place(self, key: str) -> int | None:
        wanted = key.encode("utf-8", "surrogatepass")
        i = bisect.bisect_left(self.places, wanted)
        return self._at[i] if i < len(self.places) and self.places[i] == wanted else None

    def keys(self) -> list[str]:
        """Every key, as the shelf was written."""
        written = sorted((at, i) for i, at in enumerate(self._at))
        return [self.places[i].decode("utf-8", "surrogatepass") for _at, i in written]

    def _read_block(self, number: int) -> list:
        start = self._ends[number - 1] if number else 0
        with self.path.open("rb") as f:
            f.seek(self._start + start)
            return json.loads(zlib.decompress(f.read(self._ends[number] - start)))

    def get(self, key: str) -> object | None:
        place = self._place(key)
        if place is None:
            return None
        try:
            return self._block(place // PER_BLOCK)[place % PER_BLOCK]
        except _DAMAGED:
            return None
