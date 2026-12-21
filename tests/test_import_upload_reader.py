"""Deep audit 2026-12-21 N-2 and N-12: the markdown upload reader refuses a note no edit could save, and reads UTF-16."""
import io
from types import SimpleNamespace

from tessellate.entry.importer import read_markdown_upload


def _upload(raw: bytes, name: str = "a.md"):
    return SimpleNamespace(file=io.BytesIO(raw), filename=name)


def test_over_the_note_cap_is_refused_with_its_number():
    name, text, why = read_markdown_upload(_upload(b"a" * 500_001), 1_000_000)
    assert text == "" and "500,000" in why


def test_at_the_cap_is_read():
    assert read_markdown_upload(_upload(b"a" * 500_000), 1_000_000)[2] == ""


def test_utf16_with_bom_is_read():
    raw = "Garden notes\n".encode("utf-16")
    assert read_markdown_upload(_upload(raw), 1_000_000)[1] == "Garden notes\n"


def test_binary_is_still_refused():
    assert read_markdown_upload(_upload(b"ab\x00cd"), 1_000_000)[2] == "not a text file"
