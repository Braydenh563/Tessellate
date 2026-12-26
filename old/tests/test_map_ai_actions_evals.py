"""L-mindmap-40 on a real model: which of the map's AI actions fall back to the words rule.

Branches from my notes (`/suggest`) and Summarise branch (`/summary`) ask the model; Expand
from note asks none. The fake-transport tests are `tests/test_map_suggest.py`. Here each
action runs three times and the source it answered from is counted. Needs `pytest -m evals`
with TESSELLATE_EVALS_URL and _MODEL.
"""

from __future__ import annotations

import pytest

from tests.test_harness_evals import needs_a_model, notebook  # noqa: F401

NOTES = (
    "# Tomato pruning\n\ngardening: pinch the side shoots every week in July",
    "# Compost heap\n\ngardening: turn it weekly, add brown leaves",
    "# Seed order\n\ngardening: carrots, beans and lettuce from the spring catalogue",
)


@pytest.mark.evals
@needs_a_model
def test_a_real_model_answers_the_maps_ai_actions_not_the_words_rule(notebook):  # noqa: F811
    for text in NOTES:
        notebook.post("/entries", json={"content": text})
    board = notebook.post("/whiteboard/boards", json={"name": "Garden map", "type": "map"}).json()
    bid = board["id"]
    root = notebook.post(f"/whiteboard/boards/{bid}/nodes", json={"kind": "topic", "text": "Gardening"}).json()["id"]
    sources = {"suggest": [], "summary": []}
    for _ in range(3):
        got = notebook.post(f"/whiteboard/boards/{bid}/nodes/{root}/suggest").json()
        sources["suggest"].append((got["source"], got["reason"], [s["text"] for s in got["suggestions"]]))
    added = notebook.post(f"/whiteboard/boards/{bid}/nodes/{root}/branches", json={"items": [{"text": t} for t in ("Pruning", "Compost", "Seeds")]})
    assert added.status_code == 201, added.text
    for _ in range(3):
        got = notebook.post(f"/whiteboard/boards/{bid}/nodes/{root}/summary").json()
        sources["summary"].append((got["source"], got["reason"], got["summary"]))
    for action, rows in sources.items():
        print(f"\n  {action}: " + "; ".join(f"{s}/{r}: {out}" for s, r, out in rows))
    by_model = {action: sum(s == "model" for s, _r, _o in rows) for action, rows in sources.items()}
    print(f"\n  answered by the model: {by_model}")
    assert all(n >= 2 for n in by_model.values()), by_model
