"""L-graph-111: the map's read stays slim and `/graph/projection` is built once per notebook version.

Measured at 2,000 notes: `/graph?slim=1` 422 KB against 896 KB full, and the
projection 1,159 ms cold, 16 ms from the cache. The cold build tokenised each
note twice (once for the word vectors, once for the cluster names); it now does
it once.
"""

from __future__ import annotations

import re

from tessellate.api import meaning_map, routes_graph, routes_graph_projection
from tests._app_js import all_js_text


def test_every_key_of_the_slim_note_node_is_read_by_the_page(client):
    a = client.post("/entries", json={"content": "alpha note #tagged"}).json()
    b = client.post("/entries", json={"content": "beta note"}).json()
    client.post(f"/entries/{a['id']}/links", json={"target_id": b["id"]})
    client.put(f"/entries/{a['id']}", json={"content": "alpha note edited"})
    nodes = client.get("/graph?slim=1").json()["nodes"]
    keys = {k for n in nodes for k in n}
    text = all_js_text()
    unread = sorted(k for k in keys if not re.search(rf"\.{k}\b|\"{k}\"|\b{k}:", text))
    assert not unread, f"the slim node carries keys no page code reads: {unread}"


def test_projection_is_served_from_cache_until_a_note_changes(client, monkeypatch):
    built = []
    real = routes_graph_projection.build
    monkeypatch.setattr(routes_graph_projection, "build", lambda *a, **k: built.append(1) or real(*a, **k))
    first = client.post("/entries", json={"content": "garden plan tomatoes soil"}).json()["id"]
    for text in ("garden soil compost tomatoes", "dentist budget invoice", "dentist invoice plan"):
        client.post("/entries", json={"content": text})
    routes_graph.reset_graph_cache()
    one = client.get("/graph/projection").json()
    two = client.get("/graph/projection").json()
    assert one == two and len(built) == 1
    client.put(f"/entries/{first}", json={"content": "completely different words about sailing boats"})
    client.get("/graph/projection")
    assert len(built) == 2


def test_a_cold_projection_tokenises_each_note_once_and_an_edit_one_note(client, monkeypatch):
    from tessellate.ai import lexical_filing

    seen = []
    real = lexical_filing.clean
    monkeypatch.setattr(lexical_filing, "clean", lambda text: seen.append(text) or real(text))
    ids = []
    for i in range(8):
        ids.append(client.post("/entries", json={"content": f"garden soil tomatoes plan {i} compost"}).json()["id"])
    meaning_map._BAGS.clear()
    routes_graph.reset_graph_cache()
    seen.clear()
    assert client.get("/graph/projection").json()["points"]
    assert len(seen) == len(set(seen)) == 8, seen
    client.put(f"/entries/{ids[0]}", json={"content": "sailing boats and harbour tides"})
    seen.clear()
    client.get("/graph/projection")
    assert seen == ["sailing boats and harbour tides"]
