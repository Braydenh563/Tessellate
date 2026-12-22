"""A .txt saved by Notepad or Excel (Windows-1252) keeps its accents and dashes on the way in; it came in as "�"."""

from tessellate.core import textdecode
from tessellate.entry import import_types, importer

WORDS = "Café résumé – naïve “quoted” £5"


def test_the_decoder_reads_the_three_encodings_a_text_file_is_saved_in():
    assert textdecode.decode(WORDS.encode("utf-8")) == (WORDS, "utf-8")
    assert textdecode.decode(WORDS.encode("utf-8-sig")) == (WORDS, "utf-8")
    assert textdecode.decode(WORDS.encode("utf-16")) == (WORDS, "utf-16")
    assert textdecode.decode(WORDS.encode("cp1252")) == (WORDS, "windows-1252")


def test_one_bad_byte_in_a_utf8_file_does_not_turn_the_rest_into_mojibake():
    text, used = textdecode.decode("é è ü ".encode() + b"\xff end")
    assert used == "utf-8" and text == "é è ü \ufffd end"


def test_a_document_import_keeps_the_letters_and_says_how_it_read_them(client):
    made = client.post("/documents/import", files={"file": ("old.txt", WORDS.encode("cp1252"), "text/plain")})
    body = made.json()
    assert body["content"] == WORDS
    assert "Windows-1252" in body["encoding_note"]


def test_a_utf8_import_says_nothing(client):
    made = client.post("/documents/import", files={"file": ("new.txt", WORDS.encode(), "text/plain")})
    assert made.json()["encoding_note"] == ""


def test_note_imports_read_it_too(tmp_path):
    path = tmp_path / "old.txt"
    path.write_bytes(WORDS.encode("cp1252"))
    assert importer.convert_to_markdown(path) == WORDS
    #: An even number of bytes used to decode as UTF-16: pages of Chinese.
    assert import_types._text(WORDS.encode("cp1252") + b" ") == WORDS + " "
    upload = type("Upload", (), {"filename": "old.md", "file": path.open("rb")})()
    assert importer.read_markdown_upload(upload, 1_000_000) == ("old.md", WORDS, "")
