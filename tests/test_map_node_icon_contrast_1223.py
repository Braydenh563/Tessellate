"""L-ui-modernisation-3064: a map topic's icon is its branch colour mixed with ink, never the bare colour."""

import re

from tests._app_js import frontend_text


def test_the_topic_icon_is_mixed_with_the_text_colour():
    css = frontend_text("css/library-lazy.css")
    rule = re.search(r"\n\.wb-map-node-icon \{(.*?)\}", css, re.S).group(1)
    assert "color-mix(in oklab, var(--wb-branch) 60%, var(--text))" in rule
