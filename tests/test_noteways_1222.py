"""Notes and the Library do what a new person expects (audit2 gap 1, scratchpad/audit2-1222/a-gap1.md)."""

from __future__ import annotations

import pytest

from tests._app_js import app_js_text, script_file_text


def test_a_new_note_takes_the_open_view_as_a_removable_chip():
    """L-general-4653: with a category, tag or Favourites open, a new note went to Uncategorised, out of sight."""
    sidebar = script_file_text("notes-sidebar.js")
    assert "drawSidebar.viewChip = (anchor)" in sidebar and "drawSidebar.viewTaken = (anchor)" in sidebar
    for name in ("capture-card.js", "capture-save.js"):
        assert "drawSidebar.viewTaken?.(" in script_file_text(name), name


@pytest.mark.parametrize("name", ["plan.zip", "sheet.xlsx", "tool.exe", "data.db", "noending"])
def test_the_library_keeps_any_file_and_only_ever_downloads_it(client, name):
    """L-general-4610: a dropped zip or spreadsheet was refused."""
    body = b"<script>alert(1)</script> not really a " + name.encode()
    got = client.post("/media/upload", files={"file": (name, body, "text/html")}, data={"direct": "true"})
    assert got.status_code == 200, got.text
    served = client.get(got.json()["url"])
    assert served.status_code == 200 and served.content == body
    assert served.headers["content-type"] == "application/octet-stream"
    assert served.headers["content-disposition"].startswith("attachment")
    assert "sandbox" in served.headers["content-security-policy"]
    assert got.json()["id"] in [i["id"] for i in client.get("/library").json()["items"] if i["kind"] == "file"]


def test_a_note_still_takes_only_pictures_pdfs_and_video_this_way(client):
    refused = client.post("/media/upload", files={"file": ("a.zip", b"PK", "application/zip")})
    assert refused.status_code == 415


def test_sound_goes_to_recordings_and_what_the_importer_refuses_is_kept():
    add = script_file_text("library-add-files.js")
    assert "importAudioFiles(sounds)" in add and "importLibraryDocuments(written, (file) => refused.push(file))" in add
    assert "importAudioFiles });" in app_js_text() or "importAudioFiles" in script_file_text("meetings-recordings.js")


def test_an_unattachable_file_is_said_when_it_is_chosen():
    """L-general-4612: "4 files will be attached when you save", then the save refused two."""
    attach = script_file_text("attach-accept.js")
    assert "can't be attached to a note." in attach and '"Keep in Library"' in attach
    assert attach.index("const refused = others.filter") < attach.index("captureStagedFiles.push(...others)")
