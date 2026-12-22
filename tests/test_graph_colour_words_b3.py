"""Audit b3 and c3, colour modes: a topic is outlined only where its notes sit
together, neighbouring topics do not get neighbouring hues, the legend says
names rather than stored keys, and Cluster says what joins a cluster."""

from tests._app_js import frontend_text
from tests.test_graph_label_clarity import _function, _run


def test_an_outline_is_drawn_only_where_the_topic_sits_together() -> None:
    script = _function(frontend_text("graph-canvas-legend.js"), "gcSitsTogether") + """
const d3 = { polygonContains: (hull, [x, y]) => x >= 0 && x <= 10 && y >= 0 && y <= 10 };
const at = (x) => ({ x, y: 1 });
const hull = [[0, 0], [10, 0], [10, 10]];
console.log(JSON.stringify([
  gcSitsTogether(hull, 3, [at(1), at(2), at(3), at(4), at(50)]),
  gcSitsTogether(hull, 3, [1, 2, 3, 4, 5, 6, 7].map(at)),
]));
"""
    assert _run(script) == [True, False]
    assert "gcSitsTogether(hull, points.length / 8, s.nodes)" in frontend_text("graph-canvas-regions.js")


def test_consecutive_topics_take_hues_far_apart() -> None:
    script = _function(frontend_text("graph-render.js"), "graphFarApartScheme") + """
const graphCalmScheme = () => [...Array(12).keys()];
console.log(JSON.stringify(graphFarApartScheme()));
"""
    hues = _run(script)
    assert sorted(hues) == list(range(12))
    assert all(min((a - b) % 12, (b - a) % 12) >= 4 for a, b in zip(hues, hues[1:]))
    assert "d3.scaleOrdinal(graphFarApartScheme())" in frontend_text("graph-canvas-render.js")


def test_the_legend_says_names_not_stored_keys() -> None:
    script = _function(frontend_text("graph-canvas-legend.js"), "gcKeyName") + """
const spacesCache = [{ id: "w1", name: "Work" }];
console.log(JSON.stringify([gcKeyName("space", "default"), gcKeyName("space", "w1"), gcKeyName("kind", "note"), gcKeyName("tag", "bread")]));
"""
    assert _run(script) == ["Default space", "Work", "Note", "bread"]
    assert "`Unconnected (${graphStructure.orphan_count})`" in frontend_text("graph-canvas-legend.js")


def test_cluster_says_that_a_shared_tag_joins() -> None:
    assert ">Cluster (links and tags)</option>" in frontend_text("surfaces/graph.html")
    assert "linked or sharing a tag" in frontend_text("graph-canvas-legend.js")
