"""Source text: most of these assert wiring in browser-only files (markup, listeners) that only a browser can drive; each was driven in one.

Notes and the Library do what a new person expects (audit2 gap 1, scratchpad/audit2-1222/a-gap1.md)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from tests._app_js import script_file_text

ROOT = Path(__file__).resolve().parents[1]


def test_a_new_note_takes_the_open_view_as_a_removable_chip():
    """L-general-4653: with a category, tag or Favourites open, a new note went to Uncategorised, out of sight."""
    sidebar = script_file_text("notes-sidebar.js")
    assert "drawSidebar.viewChip = (anchor)" in sidebar and "drawSidebar.viewTaken = (anchor)" in sidebar
    for name in ("capture-card.js", "capture-save.js"):
        assert re.search(r"drawSidebar\??\.viewTaken\?\.\(", script_file_text(name)), name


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
    held = client.get("/library").json()["items"]
    assert got.json()["id"] in [i["id"] for i in held if i["kind"] == "file"]


def test_a_note_still_takes_only_pictures_pdfs_and_video_this_way(client):
    refused = client.post("/media/upload", files={"file": ("a.zip", b"PK", "application/zip")})
    assert refused.status_code == 415


def test_sound_goes_to_recordings_and_what_the_importer_refuses_is_kept():
    add = script_file_text("library-add-files.js")
    assert "renderRecordings.importAudio(sounds)" in add and "importLibraryDocuments(written, (file) => refused.push(file))" in add
    assert "renderRecordings.importAudio = " in script_file_text("meetings-recordings.js")


def test_an_unattachable_file_is_said_when_it_is_chosen():
    """L-general-4612: "4 files will be attached when you save", then the save refused two."""
    attach = script_file_text("attach-accept.js")
    assert "can't be attached to a note." in attach and '"Keep in Library"' in attach
    assert attach.index("const refused = others.filter") < attach.index("captureStagedFiles.push(...others)")


def test_a_note_prints_and_saves_as_a_pdf():
    """L-general-4601: the note menu has the row, and it goes through the document print sheet."""
    assert "Print or save as PDF" in script_file_text("entry-menu.js")
    assert "downloadBlob.print = " in script_file_text("skills.js")
    assert "docPaper.text = " in script_file_text("documents-print.js")
    assert "docExportHtmlRun.markdown = " in script_file_text("documents-export.js")


def test_ticked_notes_join_print_go_out_as_word_and_turn_private():
    """L-general-4603."""
    more = script_file_text("batch-more.js")
    for label in ("Merge into one note", "Print or save as PDF", "Download as Word", "Make private"):
        assert label in more, label
    #: One merge with one Undo, shared with Tidy's duplicates.
    assert "batchEach.merge = " in script_file_text("skills.js")
    assert "batchEach.merge(" in script_file_text("settings-controls-data.js")


def test_one_category_tag_or_search_goes_out_as_files_or_paper():
    """L-general-4635."""
    assert "downloadBlob.rows = " in script_file_text("skills.js")
    assert "downloadBlob.rows(" in script_file_text("notes-list-view-late.js")
    assert "downloadBlob.rows(" in script_file_text("tag-manager.js")
    html = (ROOT / "frontend/surfaces/notes.html").read_text(encoding="utf-8")
    assert 'id="notes-print-listed"' in html and 'id="notes-download-listed"' in html


def test_the_filter_menu_holds_real_filters():
    """L-general-4602: each picker writes the word the box reads."""
    html = (ROOT / "frontend/surfaces/notes.html").read_text(encoding="utf-8")
    for pick in ("category", "tag", "date", "kind", "file", "favourite"):
        assert f'id="filter-{pick}"' in html, pick
    js = script_file_text("notes-list-late.js")
    assert "showNotesFilter.menu = " in js
    for word in ('`cat:"${v}"`', "`after:${v}`", "`kind:${v}`", '"has:file"', '"is:favourite"'):
        assert word in js, word


def test_all_means_all_recordings_and_bookmarks_with_no_search(client):
    """L-general-4611."""
    client.post("/bookmarks", json={"url": "https://example.com/a", "title": "A page"}).raise_for_status()
    client.post("/recordings", json={"title": "talk", "mime": "audio/wav"}).raise_for_status()
    got = client.get("/library").json()
    kinds = {item["kind"] for item in got["items"]}
    assert {"link", "recording"} <= kinds, kinds
    assert got["counts"]["link"] == 1 and got["counts"]["recording"] == 1


def test_an_embed_by_name_shows_the_file_on_the_note():
    """L-general-4630: `![[cell.png]]` is the note's own file, never a note to create."""
    assert "renderNoteInline.files" in script_file_text("notes-list-late.js")
    card = script_file_text("entry-card.js")
    assert "function noteCardText(host, text, files, terms = []) {\n    renderNoteInline.files = files;" in card
    assert ": body, entry.attachments, searchHighlightTerms(entry.id))" in card


def test_import_a_document_takes_many_and_names_the_others():
    """L-general-4636."""
    html = (ROOT / "frontend/surfaces/settings.html").read_text(encoding="utf-8")
    assert re.search(r'id="import-document-file"[^>]*\bmultiple\b', html)
    for app in ("OneNote", "Google Keep", "Bear"):
        assert app in html, app
    assert "for (const file of files)" in script_file_text("settings-data.js")


def test_an_unknown_filter_word_says_so_and_the_day_words_are_read():
    """L-general-4640."""
    from datetime import date

    from tessellate.search.query import understand

    day = date(2026, 3, 10)
    for word in ("created", "date", "on"):
        asked = understand(f"{word}:today", day)
        assert (asked.since, asked.until, asked.notices) == (day, day, []), word
    #: A value the date reader takes as a time phrase no longer hides the notice.
    assert understand("colour:today", day).notices
    assert "created|date|on" in script_file_text("notes-list.js")
    assert "No filter reads" in script_file_text("notes-lazy.js")


def test_ctrl_k_knows_the_everyday_words():
    """L-general-4641."""
    source = script_file_text("app-features.js")
    rows = [" ".join(re.findall(r'(?:label|keywords): "([^"]*)"', line)).lower() for line in source.splitlines() if "label:" in line]
    for word in ("bold", "move to another space", "share", "copy link", "groups"):
        assert any(all(part in row for part in word.split()) for row in rows), word


def test_enter_carries_a_note_list_on_and_a_paste_takes_the_mark():
    """L-general-4655, L-general-4642."""
    boot = (ROOT / "frontend/js/editor-boot.js").read_text(encoding="utf-8")
    rule = boot[boot.index("//: note-list-keys") : boot.index("//: end note-list-keys")]
    probe = """
const cases = [["- milk", 6], ["1. a", 4], ["- [x] done", 10], ["- milk\\n- ", 9], ["plain", 5], ["```\\n- a", 7]];
const noteListKeys = editorDocIsCode.lists;
console.log(JSON.stringify([
  ...cases.map(([v, p]) => noteListKeys.enter(v, p)),
  noteListKeys.paste("- [ ] ", 6, "milk\\neggs\\nbread"),
  noteListKeys.paste("", 0, "milk\\neggs"),
]));
"""
    stub = "const document = { addEventListener() {} }; const EDITOR_SURFACES = {}; function editorDocIsCode() {}\n"
    out = json.loads(subprocess.run(["node", "-"], input=stub + rule + probe, capture_output=True, text=True, check=True).stdout)
    assert [c and c["text"] for c in out] == ["\n- ", "\n2. ", "\n- [ ] ", "", None, None, "milk\n- [ ] eggs\n- [ ] bread", None]
    assert out[3]["from"] == 7


def test_with_no_model_a_save_says_one_thing():
    """L-general-4656: no "Filing it now" first, and the why once per session."""
    note = (ROOT / "frontend/js/quick-note.js").read_text(encoding="utf-8")
    assert "const unsaid = pending && !opts.message && aiIsOff();" in note
    save = (ROOT / "frontend/js/capture-save.js").read_text(encoding="utf-8")
    assert "const text = watchFiling.said(status);" in save
    assert "watchFiling.explained = true;" in save


def test_an_empty_category_says_so_and_offers_a_note():
    """L-general-4657."""
    hint = script_file_text("notes-lazy.js")
    assert "`Nothing in ${place} yet`" in hint
    notes = (ROOT / "frontend/surfaces/notes.html").read_text(encoding="utf-8")
    box = notes[notes.index('id="no-match-message"') :]
    assert 'data-empty-action="capture"' in box[: box.index("</div>")]


def test_double_click_and_ctrl_click_do_what_they_do_elsewhere():
    """L-general-4654, L-general-4658."""
    nav = (ROOT / "frontend/js/notes-lazy.js").read_text(encoding="utf-8")
    assert 'document.addEventListener("dblclick"' in nav
    assert "openNoteEditor(" in nav and "#category-list > li" in nav
    assert "await enterSelectMode();" in nav and '"mousedown"' in nav


def test_each_search_box_on_notes_says_what_it_does():
    """L-general-4648."""
    html = (ROOT / "frontend/surfaces/notes.html").read_text(encoding="utf-8")
    assert 'placeholder="Search, then Enter"' in html
    assert 'placeholder="Filter notes"' in html
    js = (ROOT / "frontend/js/notes-list.js").read_text(encoding="utf-8")
    live, engine = (re.search(rf"const {n}_QUERY_RE = /(.*)/gi;", js).group(1) for n in ("LIVE", "ENGINE"))
    assert not re.search(live, "type:note", re.I) and re.search(live, "type:meeting", re.I) and re.search(live, "type:notebook", re.I)
    assert re.search(engine, "type:note", re.I) and not re.search(engine, "type:meeting", re.I)


def test_a_mark_typed_after_the_one_enter_gave_replaces_it():
    """"- [ ] " from Enter, then "- [ ] book" typed by habit, must not read "- [ ] - [ ] book"."""
    boot = (ROOT / "frontend/js/editor-boot.js").read_text(encoding="utf-8")
    rule = boot[boot.index("//: note-list-keys") : boot.index("//: end note-list-keys")]
    probe = """
const k = editorDocIsCode.lists;
const t = (v) => k.retyped(v, v.length, v.lastIndexOf("\\n") + 1);
process.stdout.write(JSON.stringify([
  t("- [ ] a\\n- [ ] - "), t("- a\\n- * "), t("1. a\\n2. 2. "), t("- a\\n- milk "), t("- a\\n- 1. "), t("- [ ] a\\n- [ ] "),
]));
"""
    stub = "const EDITOR_SURFACES={};const document={addEventListener(){}};function editorDocIsCode(){}\n"
    out = json.loads(subprocess.run(["node", "-"], input=stub + rule + probe, capture_output=True, text=True, check=True).stdout)
    assert out[0] == {"from": 8, "to": 16, "text": "- "}
    assert out[1] == {"from": 4, "to": 8, "text": "* "}
    assert out[2] == {"from": 5, "to": 11, "text": "2. "}
    assert out[3:] == [None, None, None]


def test_an_empty_meetings_list_offers_to_start_one():
    """Source text: the box is painted by the app's own scope. L-general-12202: the sidebar's Meetings was
    "No notes match your filter" on a new notebook, with no way to make one."""
    assert '"No meetings yet"' in script_file_text("notes-lazy.js")
    assert "meeting: () => openNewMeeting()" in script_file_text("navigation.js")
    notes = (ROOT / "frontend/surfaces/notes.html").read_text(encoding="utf-8")
    box = notes[notes.index('id="no-match-message"') :]
    assert 'data-empty-action="meeting"' in box[: box.index("</div>")]


def test_the_meetings_list_keeps_a_way_to_start_one() -> None:
    """With meetings already listed the empty state is gone; the add row carries the start (L-general-12202)."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "frontend"
    assert 'id="capture-bar-meeting" data-empty-action="meeting"' in (root / "surfaces/notes.html").read_text(encoding="utf-8")
    view = (root / "js/notes-list-view.js").read_text(encoding="utf-8")
    assert 'closest?.("[data-empty-action]")) return;' in view
    assert '"capture-bar-meeting")?.classList.toggle("hidden", noteSearch !== "tag:meeting")' in view
