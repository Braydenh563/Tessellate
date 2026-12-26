"""A document's own "with pictures" zip comes back as the document it was (roam 1226).

`export.zip` hands over the Markdown and its pictures; `/documents/import` answered it with
"Can't read a .zip", so the pictures could not be brought back into this notebook or another."""

from __future__ import annotations

import hashlib
import io
import json
import re
import stat
import zipfile

import pytest

from tessellate.api import document_bundle, routes_documents
from tessellate.core import deps, filetypes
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


def _media_files():
    media = deps.get_config().data_dir / "media"
    return sorted(path.name for path in media.iterdir()) if media.exists() else []


def _uploads(client):
    return client.get("/media").json()


def _nothing_landed(client):
    assert _media_files() == [] and _uploads(client) == [] and client.get("/documents").json() == []


def test_the_pictures_are_capped_together_not_each(client, monkeypatch):
    monkeypatch.setattr(routes_documents, "MAX_IMPORT_BYTES", 4096)
    big = PNG + b"\0" * 1500
    pictures = {f"assets/{i}.png": big for i in range(4)}
    text = "".join(f"![p]({name})" for name in pictures)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in {"a.md": text, **pictures}.items():
            archive.writestr(name, data)
    refused = _import(client, "a.zip", buffer.getvalue())
    assert refused.status_code == 413, refused.text
    assert "together" in refused.json()["detail"]
    _nothing_landed(client)


def test_a_zip_of_very_many_files_is_refused(client):
    data = _zip(**{"a.md": "x"}, **{f"assets/{i}.png": PNG for i in range(300)})
    refused = _import(client, "a.zip", data)
    assert refused.status_code == 422, refused.text
    _nothing_landed(client)


def test_a_name_twice_in_the_zip_is_stored_once_and_an_unlinked_one_never(client):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive, pytest.warns(UserWarning):
        archive.writestr("a.md", "![a](assets/x.png) ![b](assets/x.png) assets/y.png")
        archive.writestr("assets/x.png", PNG)
        archive.writestr("assets/x.png", PNG)
        archive.writestr("assets/y.png", PNG)
    _ok(_import(client, "a.zip", buffer.getvalue()))
    assert len(_media_files()) == 1


@pytest.mark.parametrize("text", ["x" * (filetypes.max_chars("md") + 1), "a\0b"], ids=["too long", "a NUL"])
def test_a_text_a_save_would_refuse_is_refused(client, text):
    refused = _import(client, "a.zip", _zip(**{"a.md": f"![p](assets/x.png)\n{text}", "assets/x.png": PNG}))
    assert refused.status_code == 422, refused.text[:300]
    _nothing_landed(client)


def test_a_damaged_second_picture_leaves_nothing_behind(client):
    data = bytearray(_zip(**{"a.md": "![a](assets/a.png) ![b](assets/b.png)", "assets/a.png": PNG, "assets/b.png": PNG + b"tail-mark"}))
    data[data.index(b"tail-mark")] ^= 1
    refused = _import(client, "a.zip", bytes(data))
    assert refused.status_code == 422, refused.text
    _nothing_landed(client)


def test_a_failure_after_the_pictures_takes_them_back(client, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("disk")

    monkeypatch.setattr(routes_documents, "log_action", broken)
    with pytest.raises(RuntimeError):
        _import(client, "a.zip", _zip(**{"a.md": "![a](assets/a.png)", "assets/a.png": PNG}))
    monkeypatch.undo()
    _nothing_landed(client)


@pytest.mark.parametrize(
    "title, body",
    [
        ("Plan", "# Plan\n\nbody"),
        ("Plan", "\n\n## Sub\n\nbody\n"),
        ("Plan", "# plan #\nbody"),
        ("Plan", "body"),
        ("Plan", "# Other\n\nbody"),
        ("Remarks", "Some ==words== %%about them%% and [@k].\n\n[@k]: <https://example.org/p>\n"),
    ],
)
def test_export_and_import_round_trip_exactly(client, title, body):
    doc = _document(client, title, body)
    bundle = client.get(f"/documents/{doc['id']}/export.zip").content
    made = _ok(_import(client, "whatever.zip", bundle))
    assert (made["title"], made["content"]) == (title, doc["content"])


def test_an_edited_bundle_is_read_as_its_markdown(client):
    doc = _document(client, "Plan", "Some ==words== %%about them%%.\n")
    bundle = zipfile.ZipFile(io.BytesIO(client.get(f"/documents/{doc['id']}/export.zip").content))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as edited:
        edited.comment = bundle.comment
        for name in bundle.namelist():
            edited.writestr(name, "# Mine now\n\nnew words" if name == "Plan.md" else bundle.read(name))
    made = _ok(_import(client, "a.zip", buffer.getvalue()))
    assert (made["title"], made["content"]) == ("Mine now", "new words")


def test_a_captioned_picture_travels_both_ways(client):
    up = _ok(client.post("/media/upload", files={"file": ("d.png", PNG, "image/png")}))
    doc = _document(client, "Cap", f'![d]({up["url"]} "the caption")\n')
    bundle = client.get(f"/documents/{doc['id']}/export.zip").content
    name = up["url"].rsplit("/", 1)[1]
    assert f'![d](assets/{name} "the caption")' in zipfile.ZipFile(io.BytesIO(bundle)).read("Cap.md").decode()
    client.delete(f"/documents/{doc['id']}")  # still here, it would answer for itself (test_document_import_twice)
    made = _ok(_import(client, "Cap.zip", bundle))
    picture = re.search(r'!\[d\]\((/media/\S+) "the caption"\)', made["content"]).group(1)
    assert picture != up["url"] and client.get(picture).content == PNG


def test_assets_obey_the_rules_of_an_ordinary_picture_upload(client):
    """A symlink entry is only its target's name, an SVG is board-only, and a name does not make a picture."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("a.md", "![l](assets/link.png) ![s](assets/s.svg) ![t](assets/t.png)")
        link = zipfile.ZipInfo("assets/link.png")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(link, "/etc/passwd")
        archive.writestr("assets/s.svg", '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')
        archive.writestr("assets/t.png", "<html><script>alert(1)</script></html>")
    made = _ok(_import(client, "a.zip", buffer.getvalue()))
    assert made["content"] == "![l](assets/link.png) ![s](assets/s.svg) ![t](assets/t.png)"
    assert _media_files() == []


def test_nothing_lands_while_the_space_is_locked(client):
    space = _ok(client.post("/spaces", json={"name": "Sealed", "is_private": True}))["id"]
    client.post("/private-spaces/lock")
    data = _zip(**{"a.md": "![a](assets/a.png)", "assets/a.png": PNG})
    refused = client.post("/documents/import", files={"file": ("a.zip", data, "application/zip")}, headers={"X-Workspace-ID": space})
    assert refused.status_code >= 400, refused.text
    _nothing_landed(client)


def _bundle(client, title, body):
    doc = _document(client, title, body)
    return doc, zipfile.ZipFile(io.BytesIO(client.get(f"/documents/{doc['id']}/export.zip").content))


def _repack(bundle, prefix="", change=lambda name, data: data, extra=None):
    """The export's files zipped again by another tool: the zip's comment is gone."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in bundle.namelist():
            archive.writestr(prefix + name, change(name, bundle.read(name)))
        for name, data in (extra or {}).items():
            archive.writestr(name, data)
    return buffer.getvalue()


@pytest.mark.parametrize(
    "title, body",
    [
        ("Plan", "# Plan\n\nbody"),
        ("Plan", "\n\n## Sub\n\nbody\n"),
        ("Plan", "body"),
        ("Remarks", "Some ==words== %%about them%%.\n"),
        ("Plan", "# plan #\nbody"),
    ],
)
def test_a_repacked_export_still_comes_back_as_it_was(client, title, body):
    doc, bundle = _bundle(client, title, body)
    made = _ok(_import(client, f"{title}.zip", _repack(bundle)))
    assert (made["title"].lower(), made["content"]) == (title.lower(), doc["content"])


@pytest.mark.parametrize("body", ["# Plan\n\nbody\n", "Some ==words== %%about them%%.\n"])
def test_windows_line_ends_add_no_blank_lines(client, body):
    _, bundle = _bundle(client, "Plan", body)
    crlf = _repack(bundle, change=lambda name, data: data.replace(b"\n", b"\r\n") if name == "Plan.md" else data)
    made = _ok(_import(client, "Plan.zip", crlf))
    assert made["content"] == body


def test_a_hand_made_zip_with_windows_line_ends_starts_at_its_words(client):
    made = _ok(_import(client, "a.zip", _zip(**{"a.md": "# Title\r\n\r\nwords\r\n"})))
    assert (made["title"], made["content"]) == ("Title", "words\n")


def test_a_hidden_source_that_disagrees_with_the_visible_markdown_is_not_read(client):
    _, bundle = _bundle(client, "Plan", "Some ==words== %%about them%%.\n")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as altered:
        altered.comment = bundle.comment
        for name in bundle.namelist():
            altered.writestr(name, "something nobody sees" if name == "assets/.document.md" else bundle.read(name))
    made = _ok(_import(client, "a.zip", buffer.getvalue()))
    assert "nobody sees" not in made["content"] and "about them" in made["content"]


@pytest.mark.parametrize("folder", ["", "Plan/"])
def test_a_zip_made_again_on_a_mac_or_windows_still_imports(client, folder):
    up = _ok(client.post("/media/upload", files={"file": ("d.png", PNG, "image/png")}))
    doc, bundle = _bundle(client, "Plan", f"![d]({up['url']})\n")
    junk = {".DS_Store": b"x", f"__MACOSX/{folder}._Plan.md": b"x", f"{folder}assets/.DS_Store": b"x", f"{folder}assets/Thumbs.db": b"x"}
    again = _repack(bundle, prefix=folder, extra={**junk, f"{folder}assets/": b""})
    made = _ok(_import(client, "Plan.zip", again))
    assert made["title"] == "Plan" and "](/media/" in made["content"]


def test_folders_in_the_zip_are_not_counted_as_pictures(client, monkeypatch):
    monkeypatch.setattr(document_bundle, "MAX_PICTURES", 2)
    data = _zip(**{"a.md": "x", "assets/": b"", "assets/a/": b"", "assets/b/": b"", "assets/c/": b"", "assets/d.png": PNG})
    _ok(_import(client, "a.zip", data))


@pytest.mark.parametrize("over", ["count", "weight"])
def test_an_export_that_could_not_come_back_says_so(client, monkeypatch, over):
    urls = [_ok(client.post("/media/upload", files={"file": (f"{i}.png", PNG + bytes([i]), "image/png")}))["url"] for i in range(3)]
    doc = _document(client, "Big", "".join(f"![p]({url})" for url in urls))
    plain = client.get(f"/documents/{doc['id']}/export.zip")
    assert "x-reimport" not in plain.headers
    if over == "count":
        monkeypatch.setattr(document_bundle, "MAX_PICTURES", 2)
    else:
        monkeypatch.setattr(routes_documents, "MAX_IMPORT_BYTES", len(PNG) * 2)
    exported = client.get(f"/documents/{doc['id']}/export.zip")
    assert exported.status_code == 200 and "can't be imported" in exported.headers["x-reimport"]
    refused = _import(client, "Big.zip", exported.content)
    assert refused.status_code in (413, 422), refused.text


def test_imported_pictures_are_read_like_a_saved_documents(client, monkeypatch):
    seen = []
    monkeypatch.setattr(routes_documents, "_process_committed_media", lambda session, content: seen.append(content))
    made = _ok(_import(client, "a.zip", _zip(**{"a.md": "![x](assets/x.png)", "assets/x.png": PNG})))
    assert seen == [made["content"]]


@pytest.mark.parametrize("added", [-3, 99])
def test_a_comment_that_says_more_than_the_text_holds_is_not_followed(client, added):
    text = "abcdefgh"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("a.md", text)
        sha = hashlib.sha256(text.encode()).hexdigest()
        archive.comment = json.dumps({"title": "T", "added": added, "sha": sha}).encode()
    assert _ok(_import(client, "a.zip", buffer.getvalue()))["content"] == text
