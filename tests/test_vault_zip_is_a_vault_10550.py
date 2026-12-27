"""L-general-10550, L-general-12404: a zipped vault picked under Import files keeps its canvas and pictures."""

import io
import zipfile


def _zip(**files) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, text in files.items():
            archive.writestr(name.replace("__", "/"), text)
    return out.getvalue()


def _preview(client, body: bytes) -> dict:
    return client.post("/import/markdown/preview", files={"files": ("v.zip", body)}).json()


def test_a_zip_with_a_canvas_or_a_picture_is_read_as_a_vault(client) -> None:
    assert _preview(client, _zip(**{"a.md": "A", "board.canvas": "{}"})).get("vault")
    assert _preview(client, _zip(**{"a.md": "A", "attachments__p.png": "x"})).get("vault")


def test_a_zip_of_notes_alone_stays_markdown(client) -> None:
    said = _preview(client, _zip(**{"a.md": "A", "pic.png": "x"}))
    assert not said.get("vault") and len(said["notes"]) == 1


def test_from_obsidian_takes_the_zip_itself(client) -> None:
    body = _zip(**{"a.md": "A", "b.md": "B"})
    said = client.post("/import/app?source=obsidian&dry_run=1", files={"files": ("v.zip", body)}).json()
    assert len(said["notes"]) == 2
