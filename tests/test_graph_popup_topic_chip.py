"""L-graph-1812: the popup's topic chip says "Topic x", never "#x" beside the note's real tags."""

from tests._app_js import with_pieces


def test_the_popup_topic_chip_is_labelled_topic_and_drops_a_leading_hash() -> None:
    js = with_pieces("graph.js")
    at = js.index("async function renderGraphPopupTopic")
    body = js[at : at + 1800]
    assert 'ph:circles-three Topic ${String(topic.name).replace(/^#/, "")}' in body
