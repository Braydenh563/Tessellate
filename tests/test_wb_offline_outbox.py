"""Board writes made while the server cannot be reached are kept and sent again (L-whiteboard-109).

A stroke or shape drawn offline used to be thrown away, and a drag went back where it started, while the toast
said "Retrying". Now the tab keeps them (`wbInstances.outbox`, whiteboard-instances.js) and sends them when the
server answers again; a sketch, card or object create carries a `client_key`, so a resend whose first answer was lost does not
draw twice. The live half aborts every non-GET /whiteboard/ request in a browser, draws, drags, lets the writes
through and reads the server back.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKETCH = {"data": json.dumps({"d": "M0 0L10 10", "color": "#000", "width": 3})}


def test_a_sketch_sent_twice_with_one_client_key_is_one_sketch(client):
    first = client.post("/whiteboard/sketches", json={**SKETCH, "client_key": "wb-k1"})
    again = client.post("/whiteboard/sketches", json={**SKETCH, "client_key": "wb-k1"})
    other = client.post("/whiteboard/sketches", json={**SKETCH, "client_key": "wb-k2"})
    assert first.status_code == again.status_code == 200, again.text
    assert again.json()["id"] == first.json()["id"]
    assert other.json()["id"] != first.json()["id"]
    assert len(client.get("/whiteboard/").json()["sketches"]) == 2


def test_a_sketch_without_a_key_is_made_each_time(client):
    a = client.post("/whiteboard/sketches", json=SKETCH).json()["id"]
    b = client.post("/whiteboard/sketches", json=SKETCH).json()["id"]
    assert a != b


def test_a_card_resent_with_its_client_key_is_the_card_it_made_not_moved_back(client):
    """The answer to a card's create was lost and the outbox sends it again: the card already made is answered as
    it stands, not put back where the resend says (a move made since stays) and never a second card."""
    note = client.post("/entries", json={"content": "a card made offline", "tags": []}).json()
    body = {"entry_id": note["id"], "x": 10, "y": 20, "client_key": "wb-n1"}
    first = client.post("/whiteboard/nodes", json=body).json()
    moved = client.put(f"/whiteboard/nodes/{first['id']}", json={"entry_id": note["id"], "x": 500, "y": 20})
    assert moved.status_code == 200, moved.text
    again = client.post("/whiteboard/nodes", json=body)
    assert again.status_code == 200, again.text
    assert again.json()["id"] == first["id"]
    assert again.json()["x"] == 500
    assert len(client.get("/whiteboard/").json()["nodes"]) == 1


def test_an_object_sent_twice_with_one_client_key_is_one_object(client):
    box = {"kind": "text", "data": {"content": "kept"}, "x": 0, "y": 0, "width": 160, "height": 60}
    first = client.post("/whiteboard/objects", json={**box, "client_key": "wb-o1"})
    again = client.post("/whiteboard/objects", json={**box, "client_key": "wb-o1"})
    other = client.post("/whiteboard/objects", json={**box, "client_key": "wb-o2"})
    plain = client.post("/whiteboard/objects", json=box)
    assert first.status_code == again.status_code == 201, again.text
    assert again.json()["id"] == first.json()["id"]
    assert len({first.json()["id"], other.json()["id"], plain.json()["id"]}) == 3
    assert len(client.get("/whiteboard/").json()["objects"]) == 3


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def measured(tmp_path_factory: pytest.TempPathFactory):
    if not shutil.which("node"):
        pytest.skip("needs node")
    data = tmp_path_factory.mktemp("wb109-data")
    port = _free_port()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)],
        env=env, stdout=log, stderr=log, cwd=ROOT,
    )
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("the server did not come up")
        node_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data)}
        node_env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        node_env["NODE_PATH"] = os.pathsep.join(filter(None, [node_env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        run = subprocess.run(["node", str(ROOT / "tests" / "_wb_offline_live.js")], capture_output=True, text=True, env=node_env, timeout=240)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        yield json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_a_stroke_and_a_shape_drawn_offline_stay_drawn_and_reach_the_server_once(measured) -> None:
    assert measured["offline"]["sketches"] == 2, measured
    assert measured["server"]["sketches"] == 2, measured
    assert measured["after"] == {**measured["after"], "sketches": 2, "unsaved": 0}, measured


def test_a_drag_made_offline_stays_where_it_was_dropped_and_is_saved(measured) -> None:
    assert measured["dragFound"], measured
    assert measured["localX"] - measured["startX"] >= 150, measured
    assert measured["server"]["textX"] == measured["localX"], measured


def test_a_card_and_a_text_box_made_offline_stay_drawn_and_reach_the_server_once(measured) -> None:
    """Read 1.5 s after the last one landed: one card, the moved text box plus the new one and the picture, nothing twice."""
    assert measured["offline"]["nodes"] == 1 and measured["offline"]["objects"] == 3, measured
    assert measured["offline"]["unsavedDrawn"] == 5, measured  # two sketches, the card, the text box and the picture, faded
    assert measured["server"]["nodes"] == 1 and measured["server"]["objects"] == 3, measured
    assert measured["after"]["nodes"] == 1 and measured["after"]["objects"] == 3, measured


def test_a_picture_pasted_offline_is_uploaded_with_its_create(measured) -> None:
    assert measured["server"]["pictures"] == ["/media/"], measured


def test_what_was_typed_into_a_pending_text_box_rides_on_its_create(measured) -> None:
    assert measured["server"]["typed"] == ["typed offline"], measured


def test_each_create_is_one_undo_step_once_it_lands(measured) -> None:
    assert sorted(measured["after"]["undo"]) == ["node:number", "object:number", "object:number", "sketch:number", "sketch:number"], measured


def test_the_toast_says_what_is_kept_not_retrying(measured) -> None:
    said = " | ".join(measured["offline"]["toasts"])
    assert "Couldn't" not in said and "went back" not in said, said
    assert "Kept on this tab until it's back: 2 drawings, 1 card, 1 text box, 1 picture and 1 move." in said, said
