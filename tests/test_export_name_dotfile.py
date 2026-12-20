"""A document titled `.env` downloads as `.env`, not `env.txt` (the leading dot was stripped)."""

import pytest

from tessellate.api.document_files import export_name


@pytest.mark.parametrize(
    ("title", "ext", "name"),
    [
        (".env", "txt", ".env"),
        (".gitignore", "txt", ".gitignore"),
        ("..hidden", "txt", "hidden.txt"),
        ("notes", "txt", "notes.txt"),
        (".", "txt", "document.txt"),
    ],
)
def test_a_bare_dotfile_title_keeps_its_name(title, ext, name):
    assert export_name(title, ext) == name
