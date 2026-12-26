"""Source text: the body's one MutationObserver (status-bar.js) leaves a board's own layers out.

L-whiteboard-180: opening a 300-item board added every card under `.wb-html-layer` and every
line under `.wb-svg-layer`, and the observer's overlay, select and model-gate scans ran over
each record: 94 ms (inclusive, CDP profile) of the open at 4x CPU. With the layers skipped,
the open's longest task went from 534 to 803 ms (four runs) to 458 to 587 ms (three runs).
Nothing a subscriber looks for (a dialog, an overlay, a select, a date field, a control marked
`data-needs-model`) is ever built inside those layers.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_board_layer_records_never_reach_the_subscribers():
    text = (JS / "status-bar.js").read_text()
    body = text[text.index("const bodyNodesAdded = "):]
    body = body[: body.index("bodyNodesAdded.observer.observe(document.body")]
    skip = 'const records = all.filter((r) => !r.target.closest?.(".wb-html-layer, .wb-svg-layer"))'
    assert skip in body
    assert body.index(skip) < body.index("for (const each of bodyNodesAdded.watch) each(records);")


def test_no_board_item_builds_what_a_subscriber_looks_for():
    for name in ("whiteboard-items.js", "whiteboard-map-node.js", "whiteboard-label.js", "whiteboard-connectors.js"):
        text = (JS / name).read_text()
        for marker in ('createElement("select")', "data-needs-model", "modal-overlay", 'type="date"'):
            assert marker not in text, f"{name} builds {marker} inside a board layer the body watch skips"
