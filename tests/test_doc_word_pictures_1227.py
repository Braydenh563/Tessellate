"""A Word file with tracked changes keeps its pictures on import (L-documents-9100)."""

from __future__ import annotations

import io
import zipfile

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c626001000000ffff03000006000557bfabd40000000049454e44ae426082"
)
_NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
)


def _docx(picture: bytes = PNG) -> bytes:
    drawing = '<w:r><w:drawing><wp:inline><wp:docPr id="1" name="p" descr="Red [box]"/><a:blip r:embed="rId9"/></wp:inline></w:drawing></w:r>'
    body = f'<w:p><w:ins w:id="1" w:author="a"><w:r><w:t>Added.</w:t></w:r></w:ins></w:p><w:p>{drawing}</w:p>'
    rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
        'Target="media/image1.png"/></Relationships>'
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("word/document.xml", f"<w:document {_NS}><w:body>{body}</w:body></w:document>")
        z.writestr("word/_rels/document.xml.rels", rels)
        z.writestr("word/media/image1.png", picture)
    return out.getvalue()


def _import(client, data: bytes):
    return client.post("/documents/import", files={"file": ("Reviewed.docx", data, "application/octet-stream")})


def _media(client) -> list:
    from tessellate.core import deps

    folder = deps.get_config().data_dir / "media"
    return sorted(folder.iterdir()) if folder.exists() else []


def test_the_picture_is_stored_and_linked(client):
    made = _import(client, _docx()).json()
    (stored,) = _media(client)
    assert f"![Red box](/media/{stored.name})" in made["content"]
    assert "{++Added.++}" in made["content"]
    assert client.get(f"/media/{stored.name}").content == PNG
    #: The same file again is the same document, and leaves no second copy.
    again = _import(client, _docx()).json()
    assert again["already_here"] and again["id"] == made["id"]
    assert _media(client) == [stored]


def test_what_is_not_a_picture_is_not_stored(client):
    made = _import(client, _docx(b"<script>alert(1)</script>")).json()
    assert "Red box" in made["content"] and "/media/" not in made["content"]
    assert _media(client) == []


def test_a_view_stores_and_links_nothing(tmp_path):
    from tessellate.core import docview

    path = tmp_path / "r.docx"
    path.write_bytes(_docx())
    text = docview.extract(path).text
    assert "{++Added.++}" in text and "![" not in text and "\x00" not in text
