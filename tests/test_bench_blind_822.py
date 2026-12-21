"""Source text: blind A and B model comparison with votes and reveal (L-chat-822).

Two columns answer one prompt through a fake provider; the answers come back as
A and B with the names hidden, a vote reveals them and is tallied in the data
folder. Real inference is not exercised: the provider is a fake.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from tessellate.ai import bench_blind
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


class _Fake:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def chat(self, model, messages, mode=None):  # noqa: ANN001, ANN201
        self.calls.append((model, messages, mode))
        if model == "broken":
            raise RuntimeError("no such model")
        return {"content": f"answer from {model}"}


COLUMNS = [{"model": "alpha", "mode": "quick", "instruction": "Be brief."}, {"model": "beta"}]


def test_answers_come_back_as_a_and_b_with_no_names():
    fake = _Fake()
    result = bench_blind.compare(fake, "Plan a walk", COLUMNS, rng=random.Random(1))
    assert [a["slot"] for a in result["answers"]] == ["A", "B"]
    assert "alpha" not in json.dumps({k: v for k, v in result.items() if k != "answers"})
    assert {a["text"] for a in result["answers"]} == {"answer from alpha", "answer from beta"}
    #: Per-column settings reach the provider: alpha with its preset and instruction, beta with the defaults.
    by_model = {c[0]: c for c in fake.calls}
    assert by_model["alpha"][2] == "quick"
    assert by_model["alpha"][1][0] == {"role": "system", "content": "Be brief."}
    assert by_model["beta"][2] == "normal" and by_model["beta"][1] == [{"role": "user", "content": "Plan a walk"}]


def test_the_order_is_shuffled():
    firsts = {bench_blind.compare(_Fake(), "x", COLUMNS, rng=random.Random(seed))["answers"][0]["text"] for seed in range(8)}
    assert firsts == {"answer from alpha", "answer from beta"}


def test_a_vote_reveals_and_tallies(tmp_path):
    path = tmp_path / "bench_votes.json"
    result = bench_blind.compare(_Fake(), "x", COLUMNS, rng=random.Random(2))
    a_text = result["answers"][0]["text"]
    out = bench_blind.vote(path, result["id"], "A")
    winner = a_text.removeprefix("answer from ")
    assert out["revealed"][0]["model"] == winner and out["revealed"][0]["slot"] == "A"
    assert out["tally"][0] == {"model": winner, "wins": 1, "losses": 0, "ties": 0, "share": 1.0}
    stored = json.loads(path.read_text())
    assert stored["votes"] == 1
    #: A second vote on the same comparison is refused: it is spent.
    with pytest.raises(bench_blind.BlindError):
        bench_blind.vote(path, result["id"], "B")


def test_a_tie_counts_for_both(tmp_path):
    path = tmp_path / "v.json"
    result = bench_blind.compare(_Fake(), "x", COLUMNS)
    out = bench_blind.vote(path, result["id"], "tie")
    assert {r["model"]: r["ties"] for r in out["tally"]} == {"alpha": 1, "beta": 1}
    assert all(r["share"] == 0.5 for r in out["tally"])


def test_a_failing_column_still_shows_the_other():
    result = bench_blind.compare(_Fake(), "x", [{"model": "broken"}, {"model": "beta"}])
    texts = sorted(a["text"] for a in result["answers"])
    assert texts[0] == "This model did not answer: no such model" and texts[1] == "answer from beta"


@pytest.mark.parametrize("prompt, columns", [("", COLUMNS), ("x", COLUMNS[:1]), ("x", [{"model": ""}, {"model": "b"}])])
def test_bad_requests_are_said(prompt, columns):
    with pytest.raises(bench_blind.BlindError):
        bench_blind.compare(_Fake(), prompt, columns)


def test_a_bad_pick_and_an_unknown_id_are_refused(tmp_path):
    with pytest.raises(bench_blind.BlindError):
        bench_blind.vote(tmp_path / "v.json", "nope", "A")
    result = bench_blind.compare(_Fake(), "x", COLUMNS)
    with pytest.raises(bench_blind.BlindError):
        bench_blind.vote(tmp_path / "v.json", result["id"], "C")


def test_summary_groups_samples_and_lists_lengths(tmp_path):
    out = bench_blind.summary(tmp_path / "none.json")
    assert {g["group"] for g in out["samples"]} >= {"Writing", "Reasoning"}
    assert all(g["prompts"] for g in out["samples"])
    assert [m["id"] for m in out["modes"]] == ["quick", "normal", "detailed"]
    assert out["standings"] == [] and out["votes"] == 0


def test_routes_compare_and_vote(ai_client, fake_ollama):
    """The compare is a read (GET, names in the query); the vote is a write with an Undo and a Redo route."""
    fake_ollama.installed = [{"name": "alpha", "size": 1}, {"name": "beta", "size": 1}]
    before = ai_client.get("/models/bench/blind").json()
    assert before["votes"] == 0
    missing = ai_client.get("/models/bench/blind/answers", params={"prompt": "x", "a_model": "alpha", "b_model": "gamma"})
    assert missing.status_code == 400
    made = ai_client.get("/models/bench/blind/answers", params={"prompt": "x", "a_model": "alpha", "b_model": "beta", "b_mode": "quick"})
    assert made.status_code == 200, made.text
    assert [a["slot"] for a in made.json()["answers"]] == ["A", "B"]
    voted = ai_client.post("/models/bench/blind/vote", json={"id": made.json()["id"], "pick": "B"})
    assert voted.status_code == 200 and voted.json()["revealed"][1]["slot"] == "B"
    record = voted.json()["vote"]
    counted = ai_client.get("/models/bench/blind").json()
    assert counted["votes"] == 1
    undone = ai_client.post("/models/bench/blind/vote/undo", json=record)
    assert undone.status_code == 200
    assert all(r["wins"] == r["losses"] == 0 for r in undone.json()["tally"])
    after_undo = ai_client.get("/models/bench/blind").json()
    assert after_undo["votes"] == 0
    redone = ai_client.post("/models/bench/blind/vote/redo", json=record)
    assert redone.status_code == 200
    after_redo = ai_client.get("/models/bench/blind").json()
    assert after_redo["votes"] == 1
    short = ai_client.post("/models/bench/blind/vote/undo", json={"models": ["alpha"], "pick": "A"})
    assert short.status_code == 422


def test_retract_never_goes_below_zero(tmp_path):
    path = tmp_path / "v.json"
    out = bench_blind.retract(path, ["alpha", "beta"], "A")
    assert {r["model"]: (r["wins"], r["losses"]) for r in out["tally"]} == {"alpha": (0, 0), "beta": (0, 0)}
    with pytest.raises(bench_blind.BlindError):
        bench_blind.recast(path, ["alpha", "beta"], "C")


def test_the_settings_box_draws_the_blind_compare():
    js = frontend_text("model-bench.js")
    for needle in ("/models/bench/blind/answers?", "/models/bench/blind/vote/undo", "offerUndo(", "A is better", "B is better", "About the same", "Sample prompts", "optgroup"):
        assert needle in js
    assert 'id="bench-blind"' in (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
