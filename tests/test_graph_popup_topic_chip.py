"""L-graph-1812: the popup's topic says "Topic" and its name, never "#x" beside the note's real tags.
Since 2026-12-22 "Topic" is the row's label, so the chip holds the bare name."""

from tests._app_js import with_pieces


def test_the_popup_topic_chip_is_labelled_topic_and_drops_a_leading_hash() -> None:
    js = with_pieces("graph.js")
    at = js.index("async function renderGraphPopupTopic")
    body = js[at : at + 1800]
    assert 'String(topic.name).replace(/^#/, "")' in body and 'chip(name, "refs"' in body
