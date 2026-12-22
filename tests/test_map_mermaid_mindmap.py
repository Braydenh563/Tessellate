"""L-whiteboard-151: a map goes out as a Mermaid `mindmap` and a Mermaid `mindmap` comes in as a map."""

from __future__ import annotations


def _texts(client, board_id: int) -> list[str]:
    objs = client.get("/whiteboard/", params={"board_id": board_id}).json()["objects"]
    return sorted(o["data"].get("content", "") for o in objs)


def test_a_mindmap_comes_in_as_a_map_with_its_depth(client):
    source = (
        "mindmap\n"
        "  root((Trip plan))\n"
        "    Flights\n"
        "      Outbound\n"
        "      ::icon(fa fa-plane)\n"
        "    Hotel[Old town hotel]\n"
        "      Late check in\n"
        "    %% a comment\n"
        "    Food\n"
    )
    made = client.post("/whiteboard/boards/import", json={"format": "mermaid", "content": source}).json()
    assert made["title"] == "Trip plan"
    tree = client.get(f"/whiteboard/boards/{made['id']}/tree").json()
    root = tree["roots"][0] if "roots" in tree else tree[0]

    def shape(node):
        return [node["text"], [shape(c) for c in node.get("children", [])]]

    assert shape(root) == [
        "Trip plan",
        [["Flights", [["Outbound", []]]], ["Old town hotel", [["Late check in", []]]], ["Food", []]],
    ]


def test_a_map_goes_out_as_a_mindmap_and_back(client):
    made = client.post(
        "/whiteboard/boards/import",
        json={"format": "markdown", "content": "# M\n- Centre\n  - Left (one)\n    - Deep: leaf\n  - Right", "name": "Round"},
    ).json()
    text = client.get(f"/whiteboard/boards/{made['id']}/export", params={"format": "mermaid"}).text
    assert text.splitlines()[0] == "mindmap"
    assert "root((Centre))" in text and "Left one" in text and "Deep leaf" in text
    back = client.post("/whiteboard/boards/import", json={"format": "mermaid", "content": text}).json()
    assert _texts(client, back["id"]) == ["Centre", "Deep leaf", "Left one", "Right"]


def test_several_centres_hang_under_the_title(client):
    made = client.post(
        "/whiteboard/boards/import",
        json={"format": "markdown", "content": "# M\n- One\n- Two", "name": "Pair"},
    ).json()
    text = client.get(f"/whiteboard/boards/{made['id']}/export", params={"format": "mermaid"}).text
    assert "root((" in text and "    One" in text and "    Two" in text


def test_the_board_side_reads_a_mindmap_and_copies_a_frame():
    from tests._app_js import all_js_text

    js = all_js_text()
    assert 'if (/^mindmap\\b/i.test(first)) return "mindmap";' in js
    assert "wbMermaidKind.mindmap = function (source)" in js
    assert "wbExportMermaid.frame = async function (frame)" in js
    # Its icon came with the redesigned menu (every row has one, 1222).
    assert 'item("ph:tree-structure Copy as Mermaid"' in js
    assert 'wbExportMapText("mermaid")' in js
