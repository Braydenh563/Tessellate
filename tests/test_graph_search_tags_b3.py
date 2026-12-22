"""Audit b3: typing `thesis` in the graph's Highlight box lit 3 notes and
`#thesis` lit 6, with nothing saying tags were skipped."""

from tests._app_js import frontend_text
from tests.test_graph_label_clarity import _function, _run


def test_a_plain_word_lights_the_notes_tagged_with_it() -> None:
    src = frontend_text("graph-search.js")
    script = "".join(_function(src, n) for n in ("graphPreviewLower", "graphNodeHolds", "graphNodeMatches")) + """
const graphPhrase = { q: "", ids: null, rest: "", words: null };
const node = { id: 1, preview: "Chapter two draft", tags: ["Thesis"] };
console.log(JSON.stringify(["thesis", "thes", "draft", "bread"].map((q) => graphNodeMatches(node, q))));
"""
    assert _run(script) == [True, False, True, False]
