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

from tests._js_run import run

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_board_layer_records_never_reach_the_subscribers():
    """The shipped watch, run in node: what it hands its subscribers when the board's layers and the page change."""
    lines = (JS / "status-bar.js").read_text(encoding="utf-8").split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("const bodyNodesAdded = "))
    end = next(i for i in range(at, len(lines)) if lines[i].startswith("bodyNodesAdded.observer.observe(document.body"))
    seen = run("\n".join(lines[at : end + 1]), """
    let deliver; class MutationObserver { constructor(fn) { deliver = fn; } observe() {} }
    const document = { body: {} }, modelStatus = null, syncModelGatedControls = () => {};
    """, """
    const got = { watch: [], records: [], hook: 0 };
    bodyNodesAdded.watch.push((records) => got.watch.push(records.map((r) => r.id)));
    bodyNodesAdded.records.push((records) => got.records.push(records.map((r) => r.id)));
    bodyNodesAdded.hook = () => { got.hook += 1; };
    const under = (cls) => ({ closest: (selector) => (selector.split(",").map((s) => s.trim()).includes(cls) ? {} : null) });
    const record = (id, cls) => ({ id, type: "childList", target: under(cls), addedNodes: [] });
    deliver([record("card", ".wb-html-layer"), record("line", ".wb-svg-layer")]);
    const board = JSON.parse(JSON.stringify(got));
    deliver([record("card2", ".wb-html-layer"), record("toast", ".toasts")]);
    return [board, got];
    """)
    assert seen == [{"watch": [], "records": [], "hook": 0}, {"watch": [["toast"]], "records": [["toast"]], "hook": 1}]


def test_no_board_item_builds_what_a_subscriber_looks_for():
    for name in ("whiteboard-items.js", "whiteboard-map-node.js", "whiteboard-label.js", "whiteboard-connectors.js"):
        text = (JS / name).read_text()
        for marker in ('createElement("select")', "data-needs-model", "modal-overlay", 'type="date"'):
            assert marker not in text, f"{name} builds {marker} inside a board layer the body watch skips"
