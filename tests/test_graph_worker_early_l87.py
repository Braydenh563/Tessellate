"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

L-general-87: the Graph tab's first frame after its data, under 300 ms.

Measured before (8781, fresh boot, `scratchpad/ui-sweeps/graph.js`): 394 to
572 ms. The worker's own work for the map is about 40 ms once it is running
and about 80 ms from a fresh `new Worker` on a quiet page; the rest was the
worker starting during the tab switch, its script fetched through tasks on
the busy main thread, after the bundle had arrived and `renderGraphCanvas`
asked for it. It is now started when the bundle is asked for, so it loads
beside the bundle, and the tab's map adopts it (`gcSpawnWorker`).
"""

from __future__ import annotations

from tests._app_js import app_js_text
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _body(text: str, head: str) -> str:
    start = text.index(head)
    return text[start : text.index("\n}\n", start) if text[start:].startswith("function") else text.index("\n  }\n", start)]


def test_asking_for_the_graph_bundle_starts_its_worker_before_the_scripts() -> None:
    """Source text: start order against the bundle's scripts needs a browser Worker; gwork.js measured the earlier frame in the running app."""
    body = _body(app_js_text(), "function ensureModule(name)")
    start = body.index('/js/graph-worker.js')
    assert start < body.index("files.map(lazyScript)"), body
    assert "ensureModule.graphWorker" in body


def test_the_map_adopts_the_early_worker_and_keeps_its_error() -> None:
    """Source text: adoption needs a real Worker and canvas; the graph sweep drives the map in a browser."""
    canvas = (JS / "graph-canvas-worker.js").read_text(encoding="utf-8")
    body = _body(canvas, "  function gcSpawnWorker(")
    assert "ensureModule.graphWorker" in body
    assert "s === gcTab" in body
    #: an error before the handlers bind is kept, as for a worker started here
    assert "failed" in body
