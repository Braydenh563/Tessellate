"""Source text: L-graph-126. The Notes selection bar's More menu has a "Write a
document" row that composes the ticked notes into one draft through the same
`expandNoteIntoDocument(ids)` the graph dock's "Compose into a draft" uses.
"""

from tests._app_js import frontend_text

JS = frontend_text("batch-more.js")
GRAPH = frontend_text("graph-popup.js")


def test_the_list_bar_writes_a_document_from_the_ticked_notes():
    assert 'label: "ph:file-text Write a document"' in JS
    row = JS[JS.index("Write a document") :].split("\n")[0]
    assert "expandNoteIntoDocument(batchSelection())" in row


def test_the_graph_dock_has_the_same_action():
    assert "Compose into a draft" in GRAPH and "expandNoteIntoDocument(ids)" in GRAPH
