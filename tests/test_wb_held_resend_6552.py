"""A board change resent after the app was away says how long it waited (`X-Held-For`), and is refused if the item
was changed since (L-general-6552): it was written over the newer one."""

from __future__ import annotations

import time

import pytest

KINDS = {
    "objects": ({"kind": "text", "data": {"content": "first"}, "x": 1, "y": 1, "width": 160, "height": 60}, {"data": {"content": "newer"}}, {"data": {"content": "held"}}),
    "sketches": ({"data": '{"type":"path","d":"M0 0L1 1"}', "x": 0, "y": 0}, {"x": 5}, {"x": 9}),
}


@pytest.mark.parametrize("kind", list(KINDS))
@pytest.mark.parametrize("bulk", [False, True])
def test_a_held_change_is_refused_over_a_newer_one(client, kind: str, bulk: bool) -> None:
    body, newer, held = KINDS[kind]
    made = client.post(f"/whiteboard/{kind}", json=body).json()
    time.sleep(0.05)
    #: Newer than what waited, saved alone or in the board's bulk save.
    if bulk:
        saved = client.put("/whiteboard/items/save-many", json={kind: [{**body, **newer, "id": made["id"]}]})
    else:
        saved = client.put(f"/whiteboard/{kind}/{made['id']}", json={**body, **newer})
    assert saved.status_code == 200, saved.text
    refused = client.put(f"/whiteboard/{kind}/{made['id']}", json={**body, **held}, headers={"X-Held-For": "40"})
    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] == "changed_since", refused.text
    #: The server's copy travels with the refusal, the newer change in it.
    current = refused.json()["detail"]["current"]
    assert current["id"] == made["id"] and {key: current[key] for key in newer} == newer, current


def test_a_held_change_with_nothing_newer_is_saved(client) -> None:
    body = KINDS["objects"][0]
    made = client.post("/whiteboard/objects", json=body).json()
    time.sleep(0.05)
    #: Held for 10 ms: the make is older than that.
    ok = client.put(f"/whiteboard/objects/{made['id']}", json={**body, "x": 30}, headers={"X-Held-For": "10"})
    assert ok.status_code == 200 and ok.json()["x"] == 30, ok.text
    node = client.post("/entries", json={"content": "a card"}).json()
    card = client.post("/whiteboard/nodes", json={"entry_id": node["id"], "x": 0, "y": 0}).json()
    time.sleep(0.05)
    moved = client.put(f"/whiteboard/nodes/{card['id']}", json={"entry_id": node["id"], "x": 4, "y": 0}, headers={"X-Held-For": "10"})
    assert moved.status_code == 200, moved.text
    again = client.put(f"/whiteboard/nodes/{card['id']}", json={"entry_id": node["id"], "x": 8, "y": 0}, headers={"X-Held-For": "60000"})
    assert again.status_code == 409, again.text


@pytest.mark.parametrize("kind", list(KINDS))
def test_what_a_lost_create_made_is_deleted_by_its_key(client, kind: str) -> None:
    """The board has no id for it: its answer never came."""
    made = client.post(f"/whiteboard/{kind}", json={**KINDS[kind][0], "client_key": "wb-lost"}).json()
    url = f"/whiteboard/made/{ {'objects': 'object', 'sketches': 'sketch'}[kind]}/wb-lost"
    answer = client.delete(url)
    assert answer.status_code == 200
    answer = client.put(f"/whiteboard/{kind}/{made['id']}", json=KINDS[kind][0])
    assert answer.status_code == 404
    answer = client.delete(url)
    assert answer.status_code == 404
