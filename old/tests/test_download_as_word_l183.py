"""Source text: the writer and the menus are browser code that needs a DOM and a download, so the test pins the source and the browser sweep drives it.

L-documents-183: a note and a chat answer download as Word through the vendored docx writer.

The writer is documents-word.js (lazy, never on boot); the note menu and the answer actions call one helper."""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _t(name):
    return (JS / name).read_text(encoding="utf-8")


def test_the_word_writer_has_a_text_entry_and_the_document_export_uses_it():
    word = _t("documents-word.js")
    assert "async function docWordSave(title, text, setup = null)" in word
    assert "docWordExport.save = docWordSave" in word
    assert "return docWordSave(currentDoc.title" in word


def test_one_helper_loads_the_writer_on_first_use():
    skills = _t("skills.js")
    start = skills.index("downloadBlob.asWord = async")
    body = skills[start : skills.index("\n};\n", start)]
    assert 'ensureModule("library")' in body and '"/js/documents-word.js"' in body and "docWordExport.save(" in body


def test_a_note_and_an_answer_offer_it():
    assert "Download as Word" in _t("entry-menu.js") and "downloadBlob.asWord(" in _t("entry-menu.js")
    assert "Download this answer as Word" in _t("chat-turn.js") and "downloadBlob.asWord(" in _t("chat-turn.js")


def test_nothing_on_boot_names_the_word_writer():
    index = (JS.parent / "index.html").read_text(encoding="utf-8")
    assert "documents-word" not in index and "docx.min" not in index
