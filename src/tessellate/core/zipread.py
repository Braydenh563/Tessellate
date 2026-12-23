"""Reading a member of somebody else's zip without believing what it says of itself.

A zip states each member's unpacked size, and `ZipFile.read` inflates the whole
member before it compares: 2 KB said to hold 10 bytes took 3 GB of memory
(audit w-security-1222). `member_bytes` stops at the cap whatever the header says.
"""

from __future__ import annotations

import zipfile
import zlib
from collections.abc import Iterator
from lzma import LZMAError

#: What reading a damaged, cut, locked or unknown member raises, `OSError` from
#: bz2 aside: a full disk is an `OSError` too, and that is not the zip's fault. `ValueError` is a zip that lost
#: its front: the member is said to begin before the file does.
UNREADABLE = (zipfile.BadZipFile, zlib.error, LZMAError, NotImplementedError, EOFError, RuntimeError, ValueError)

#: What opening a zip raises when it is damaged: beside the usual, names that are not text (`ValueError`)
#: and a version nothing reads (`NotImplementedError`).
UNOPENABLE = (zipfile.BadZipFile, ValueError, NotImplementedError, EOFError)

STEP_BYTES = 1024 * 1024


class MemberTooLarge(ValueError):
    """The member unpacks to more than its reader takes."""


class MemberUnreadable(ValueError):
    """Damaged, cut short, locked with a password, or packed in a way this app does not read."""


def why_not(info: zipfile.ZipInfo, exc: ValueError, cap: int) -> str:
    """The reason a member was left out, as the import report says it."""
    if isinstance(exc, MemberTooLarge):
        return f"larger than {cap // (1024 * 1024)} MB"
    return "locked with a password; unpack the zip first" if info.flag_bits & 1 else "damaged in the zip"


def member_bytes(archive: zipfile.ZipFile, info: zipfile.ZipInfo, cap: int) -> bytes:
    """The member's bytes, never inflating more than `cap` of them."""
    if info.file_size > cap:
        raise MemberTooLarge(info.filename)
    try:
        with archive.open(info) as member:
            data = bytearray()
            # A step at a time: one read of the whole cap would inflate that much before looking.
            while len(data) <= cap and (step := member.read(STEP_BYTES)):
                data += step
    except (*UNREADABLE, OSError) as exc:
        raise MemberUnreadable(info.filename) from exc
    if len(data) > cap:
        raise MemberTooLarge(info.filename)
    return bytes(data)


class Member:
    """A member still in its zip, for a file too large to hold beside the others: read when it is
    written, and read through once here first, so a damaged one is named before anything is made."""

    def __init__(self, archive: zipfile.ZipFile, info: zipfile.ZipInfo, cap: int) -> None:
        if info.file_size > cap:
            raise MemberTooLarge(info.filename)
        self._archive, self._info, self._cap = archive, info, cap
        self._size = sum(len(step) for step in self.steps())

    def __len__(self) -> int:
        return self._size

    def steps(self) -> Iterator[bytes]:
        """Its bytes a step at a time, never more than the cap of them."""
        seen = 0
        try:
            with self._archive.open(self._info) as member:
                while step := member.read(STEP_BYTES):
                    seen += len(step)
                    if seen > self._cap:
                        raise MemberTooLarge(self._info.filename)
                    yield step
        except MemberTooLarge:
            raise
        except (*UNREADABLE, OSError) as exc:
            raise MemberUnreadable(self._info.filename) from exc


class Loose:
    """The same for a file already on disk by itself: one of a picked folder's, staged by its parts."""

    def __init__(self, path: str, size: int) -> None:
        self._path, self._size = path, size

    def __len__(self) -> int:
        return self._size

    def steps(self) -> Iterator[bytes]:
        with open(self._path, "rb") as fh:
            while step := fh.read(STEP_BYTES):
                yield step


def steps(data: bytes | Member | Loose) -> Iterator[bytes]:
    """The bytes of a file read whole or still where it lies, a step at a time."""
    return iter((data,)) if isinstance(data, bytes) else data.steps()
