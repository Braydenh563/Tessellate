"""A zip that says a member holds 10 bytes and holds gigabytes is stopped at the cap (T18, w-security-1222).

`ZipFile.read` inflates a whole member and only then compares it with the
header, so 2 KB of upload took 2 to 3 GB of memory in the server process.
"""

from __future__ import annotations

import io
import struct
import tracemalloc
import zipfile
import zlib

import pytest

from tessellate.core import docview, zipread
from tessellate.entry import app_import

MB = 1024 * 1024


def lying_zip(name: str, unpacked_mb: int) -> bytes:
    """One deflated member of `unpacked_mb` MB of zeros whose headers say 10 bytes, with the right check for them."""
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    body = b"".join(packer.compress(b"\0" * MB) for _ in range(unpacked_mb)) + packer.flush()
    raw, check = name.encode(), zlib.crc32(b"\0" * 10)
    local = struct.pack("<4s5H3I2H", b"PK\3\4", 20, 0, 8, 0, 0, check, len(body), 10, len(raw), 0) + raw
    central = struct.pack("<4s6H3I5H2I", b"PK\1\2", 20, 20, 0, 8, 0, 0, check, len(body), 10, len(raw), 0, 0, 0, 0, 0, 0) + raw
    end = struct.pack("<4s4H2IH", b"PK\5\6", 0, 0, 1, 1, len(central), len(local) + len(body), 0)
    return local + body + central + end


def _peak_mb(work) -> float:
    tracemalloc.start()
    try:
        work()
        return tracemalloc.get_traced_memory()[1] / MB
    finally:
        tracemalloc.stop()


def test_the_zip_really_lies():
    with zipfile.ZipFile(io.BytesIO(lying_zip("a.md", 120))) as archive:
        info = archive.infolist()[0]
        assert info.file_size == 10
        assert _peak_mb(lambda: archive.read(info)) > 100


def test_an_import_stops_at_the_cap():
    bomb = lying_zip("a.md", 120)
    assert _peak_mb(lambda: app_import.expand([("vault.zip", bomb)])) < 30


def test_a_word_file_stops_at_the_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(docview, "_DOCX_PART_CAP", MB)
    path = tmp_path / "a.docx"
    path.write_bytes(lying_zip("word/document.xml", 120))
    assert _peak_mb(lambda: docview.docx_has_revisions(path)) < 30
    assert _peak_mb(lambda: docview._docx_parts(path)) < 30


def test_one_bad_member_is_named_and_the_rest_arrive():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("good.md", "# Bread\n\nflour")
        zf.writestr("bad.md", "damaged-body-here")
    raw = bytearray(out.getvalue())
    raw[raw.find(b"damaged-body-here")] ^= 1
    skipped: list[str] = []
    files = app_import.expand([("vault.zip", bytes(raw))], skipped)
    assert [name for name, _ in files] == ["good.md"]
    assert skipped == ["bad.md: damaged in the zip"]


def test_too_many_files_are_refused_before_one_is_read(monkeypatch):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for n in range(6):
            zf.writestr(f"{n}.md", "")
    monkeypatch.setattr(app_import, "MAX_MEMBERS", 5)
    with pytest.raises(app_import.TooBig, match="more files"):
        app_import.expand([("vault.zip", out.getvalue())])


def test_the_reader_names_what_is_wrong(tmp_path):
    with zipfile.ZipFile(io.BytesIO(lying_zip("a", 2))) as archive:
        assert len(zipread.member_bytes(archive, archive.infolist()[0], MB)) <= 10
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr("a", b"x" * 50)
    with zipfile.ZipFile(out) as archive, pytest.raises(zipread.MemberTooLarge):
        zipread.member_bytes(archive, archive.infolist()[0], 49)
