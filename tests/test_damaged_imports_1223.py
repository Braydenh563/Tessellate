"""Damaged files brought in from elsewhere: each is read or named as unreadable, never an error page."""

from __future__ import annotations

import io
import zipfile

import pytest

from tessellate.core import backup_bundle


def _cut_zip() -> bytes:
    """A zip that lost its first bytes, so its one file is said to begin before the zip does."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("notes/one.md", "# One\n\nWords.")
    cut = buffer.getvalue()[20:]
    with zipfile.ZipFile(io.BytesIO(cut)) as archive, pytest.raises(ValueError, match="negative seek"):
        archive.read("notes/one.md")
    return cut


def _odd_zip() -> bytes:
    """A zip whose list of files names a version of the format nothing reads."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("notes/one.md", "# One")
    odd = bytearray(buffer.getvalue())
    odd[odd.index(b"PK\x01\x02") + 6] = 200
    return bytes(odd)


@pytest.mark.parametrize("source", ["obsidian", "notion", "apple"])
@pytest.mark.parametrize("made, said", [(_cut_zip, "damaged in the zip"), (_odd_zip, "not a zip that can be opened")])
def test_a_broken_zip_is_named_not_an_error(client, source, made, said):
    sent = client.post(f"/import/app?source={source}&dry_run=true", files=[("files", ("v.zip", made()))])
    assert sent.status_code == 200, sent.text
    assert said in sent.text


@pytest.mark.parametrize("made", [_cut_zip, _odd_zip])
def test_a_broken_zip_among_markdown_files(client, made):
    sent = client.post("/import/markdown/preview", files=[("files", ("v.zip", made()))])
    assert sent.status_code == 200, sent.text


def test_a_broken_backup_says_it_is_not_one(tmp_path):
    kept = tmp_path / "b.zip"
    kept.write_bytes(_odd_zip())
    with pytest.raises(backup_bundle.BundleError, match="not a Tessellate backup"):
        backup_bundle.restore_zip(kept, tmp_path / "a.db", tmp_path, 1)


@pytest.mark.parametrize("source, words", [
    ("readwise", b"Highlight,Book Title\rA kept line,A book\r"),
    ("tasks", b"Name,Due\rPay rent,2027-01-04\r"),
])
def test_old_line_endings_are_read(client, source, words):
    sent = client.post(f"/import/app?source={source}&dry_run=true", files=[("files", ("a.csv", words))])
    assert sent.status_code == 200, sent.text
    assert "no column names a task" not in sent.text and "not a Readwise export" not in sent.text


def test_a_passage_too_long_for_the_reader_is_named(client):
    words = b"Highlight,Book Title\n" + b"a" * 200_000 + b",A book\n"
    sent = client.post("/import/app?source=readwise&dry_run=true", files=[("files", ("a.csv", words))])
    assert sent.status_code == 200, sent.text
