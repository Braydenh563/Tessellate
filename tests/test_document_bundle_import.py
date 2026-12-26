"""A document's own "with pictures" zip comes back as the document it was (roam 1226).

`export.zip` hands over the Markdown and its pictures; `/documents/import` answered it with
"Can't read a .zip", so the pictures could not be brought back into this notebook or another."""

from __future__ import annotations

import io
import re
import zipfile

from tests.test_wiki_rename_safety import _document, _ok, signed_in  # noqa: F401  # `signed_in` is its fixture

#: The smallest file that opens the way a PNG does, which is what the upload check reads.
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082"
)


def _import(client, name, data):
    return client.post("/documents/import", files={"file": (name, data, "application/zip")})


def _zip(**members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def test_the_bundle_comes_back_with_its_picture_and_title(client):
    up = _ok(client.post("/media/upload", files={"file": ("diagram.png", PNG, "image/png")}))
    body = f"# Plan\n\n| Step | Owner |\n|---|---|\n| Vendor | me |\n\n![diagram]({up['url']})\n"
    doc = _document(client, "Zebra: the plan", body)
    bundle = client.get(f"/documents/{doc['id']}/export.zip").content

    made = _ok(_import(client, "Zebra  the plan.zip", bundle))
    assert made["title"] == "Zebra: the plan"
    picture = re.search(r"!\[diagram\]\((/media/[^)]+)\)", made["content"]).group(1)
    assert made["content"] == body.replace(up["url"], picture)
    assert client.get(picture).content == PNG


def test_a_zip_that_is_not_one_document_says_what_it_wants(client):
    for data in (_zip(**{"a.md": "one", "b.md": "two"}), _zip(**{"a.txt": "one"}), b"PK not a zip"):
        refused = _import(client, "things.zip", data)
        assert refused.status_code == 422, refused.text
        assert "one Markdown file" in refused.json()["detail"]


def test_only_pictures_under_assets_are_taken(client):
    data = _zip(**{"a.md": "![x](assets/x.png) ![y](assets/y.png)", "assets/y.png": "<script>"})
    made = _ok(_import(client, "a.zip", data))
    assert made["content"] == "![x](assets/x.png) ![y](assets/y.png)"
