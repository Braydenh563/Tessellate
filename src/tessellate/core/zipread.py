"""Reading a member of somebody else's zip without believing what it says of itself.

A zip states each member's unpacked size, and `ZipFile.read` inflates the whole
member before it compares: 2 KB said to hold 10 bytes took 3 GB of memory
(audit w-security-1222). `member_bytes` stops at the cap whatever the header says.
"""

from __future__ import annotations

import zipfile
import zlib
from lzma import LZMAError

#: What reading a damaged, cut, locked or unknown member raises, `OSError` from
#: bz2 aside: a full disk is an `OSError` too, and that is not the zip's fault.
UNREADABLE = (zipfile.BadZipFile, zlib.error, LZMAError, NotImplementedError, EOFError, RuntimeError)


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
