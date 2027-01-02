"""Source text: the browser behaviour was driven by hand (numbers in the ledger rows); these pin the cause of each.

Documents behave the same wherever they are met (audit 1222 a-gap1: L-general-4600 to 4664).
"""

from __future__ import annotations

from tests._app_js import JS_DIR as JS
from tessellate.entry import manager, manager_wiki, provenance


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _between(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def test_tab_in_a_note_marks_no_document():
    keys = _js("documents-edit-keys.js")
    assert "if (box.isDocument === false) return;" in keys
    body = _between(keys, "function indentDocSelection(", "function docCodeCommentRun(")
    assert "markDocDirty" not in body
    assert "docCmView.dispatch" not in _between(keys, "function docTableDispatch(", "function docTableGo(")


def test_new_document_is_one_blank_page_everywhere():
    body = _between(_js("library-skills-docs.js"), "async function libraryNewDocument(", "\n}\n")
    assert "startBlankDocument" in body and "createDocumentNamed" not in body


def test_a_new_page_has_its_formatting_button_and_its_own_position():
    text = _js("documents-templates.js")
    assert "docSyncFormatShow();" in _between(text, "async function ensureDocumentExists(", "renderDocList();")
    assert "scheduleDocFacts();" in _between(text, "async function startBlankDocument(", '$("doc-title").focus();')


def test_the_first_new_code_file_waits_for_the_languages():
    assert "await loadDocFileTypes();" in _between(_js("documents-templates.js"), "function docCodeLanguageRow(", "replaceChildren")


def test_dropped_files_redraw_the_list_in_front():
    assert "Promise.all([renderLibraryDocuments(), loadLibrary()])" in _js("library-skills-docs.js")


def test_one_list_of_document_actions_in_all_four_places():
    for name in ("library-render.js", "library-docs-images.js", "documents-surface.js", "documents-file-kind.js"):
        assert "libraryNewDocument.actions(" in _js(name), name
    rows = _js("documents-actions.js")
    for label in ("Rename", "Duplicate", "Move under", "Archive", "Move to bin", "Link to…"):
        assert label in rows, label
    #: Its tags, category and space are the one set every kind has (filed.js).
    assert 'filedLine.menu("document", doc.id, reload)' in rows and "Tags, category and space" in _js("filed.js")


def test_a_name_with_a_known_extension_sets_the_type():
    assert "docTypeState.choose(ext)" in _js("documents-save.js")


def test_a_date_from_another_year_says_so():
    #: The year is `clockOptions.day`'s to add, as for every other date; what it says for 200 days across the years is run
    #: in test_formatters_kept_1227.
    assert 'clockOptions.day(then, { day: "numeric", month: "short" })' in _between(_js("sheets-selects.js"), "function relativeTime(", "\n}\n")
    assert "when.getFullYear() !== new Date().getFullYear()" in _between(_js("prefs.js"), "clockOptions.day = ", "\n};\n")


def test_ctrl_p_and_clipping():
    wiring = _js("settings-wiring.js")
    assert '$("doc-export-pdf").click()' in _js("shortcut-run.js")
    assert 'pasteNote: { keys: "Alt+Shift+C"' in wiring


def test_a_link_to_a_heading_reaches_the_note(session):
    note = manager.create_entry(session, "# Osmosis\n\n## Water\n\nIt moves.")
    sharp = manager.create_entry(session, "C# notes\n\nbody")
    session.commit()
    assert manager_wiki.find_by_wiki_name(session, "Osmosis#Water|water part").id == note.id
    assert manager_wiki.find_by_wiki_name(session, "C# notes").id == sharp.id
    assert manager_wiki.find_by_wiki_name(session, "Nothing#Water") is None
    assert "wikiLinks.showHeading(target)" in _js("notes-list-late.js")
    #: With its one caller, which loads after `wikiLinks` (boot), never in a file that loads before it.
    assert "wikiLinks.showHeading = " in _js("notes-list-late.js")
    assert "wikiLinks.showHeading = " not in _js("notes-list.js")


def test_a_dropped_file_is_labelled_by_its_name():
    assert provenance.source_kind(None, "dropped:read.md") == ("file", "Imported from read.md")


def test_a_dropped_file_keeps_its_own_name_through_the_import(client):
    files = [("files", ("read.md", b"# Read\n\nwords", "text/markdown"))]
    made = client.post("/import/app?source=obsidian&dropped=1", files=files).json()
    note = client.get(f"/entries/{made['ids'][0]}").json()
    assert "Imported from read.md" in str(note) and "Obsidian" not in str(note)
