"""L-general-1122: read aloud outlived its document, and the next edit mapped its sentences past the end
("Position 4 is out of range for changeset of length 0", CodeMirror's update listener)."""

from tests._app_js import frontend_text


def test_reading_stops_when_another_document_is_set():
    assert "docReadAloud.docId !== id) docReadAloudStop();" in frontend_text("documents-cm-load.js")


def test_a_sentence_past_the_edit_is_never_mapped():
    listener = frontend_text("documents-prose-grammar.js").split("function docReadAloudExtension")[1]
    assert listener.index("sentence.to > update.changes.length") < listener.index("mapPos(sentence.from")
