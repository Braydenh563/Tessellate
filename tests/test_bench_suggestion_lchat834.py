"""Source text: the welcome slide is page JS that needs a browser, so one test reads it; the rest run the code. L-chat-834: the welcome's model step suggests one model from the last bench report.

Fake transport only: the report is written by hand, no model is run, so whether the suggested
model is really the better one on real inference is unverified.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tessellate.ai import bench
from tessellate.core import deps

ROOT = Path(__file__).resolve().parent.parent

REPORT = {
    "models": [
        {"model": "good", "score": 0.84, "filing": 0.9, "citation": 0.8, "tools": 0.82, "answer_ms": 1800, "stopped": False},
        {"model": "worse", "score": 0.5, "filing": 0.5, "citation": 0.5, "tools": 0.5, "answer_ms": 900, "stopped": False},
    ],
    "recommended": "good",
    "items": 12,
    "stopped": None,
    "seconds": 30,
}


def test_the_suggestion_is_the_recommended_model_with_a_one_line_reason():
    said = bench.suggestion(REPORT, ["good:latest", "worse"], "worse")
    assert said == {
        "model": "good:latest",
        "reason": "Scored 84% on 12 of your notes: filing 90%, answers 80%, tools 82%.",
    }


def test_no_suggestion_when_nothing_was_recommended_or_it_is_already_the_chat_model():
    assert bench.suggestion(None, ["good"], "worse") is None
    assert bench.suggestion({**REPORT, "recommended": None}, ["good"], "worse") is None
    assert bench.suggestion(REPORT, ["good"], "good") is None
    assert bench.suggestion(REPORT, ["good:latest"], "good:latest") is None


def test_no_suggestion_for_a_model_that_is_not_installed():
    assert bench.suggestion(REPORT, ["worse"], "worse") is None


def test_the_route_reads_the_saved_report(ai_client, fake_ollama):
    fake_ollama.installed = [{"name": "good", "size": 1}, {"name": "worse", "size": 1}]
    assert ai_client.get("/models/bench/suggestion").json() == {"suggestion": None}
    (deps.get_config().data_dir / "bench.json").write_text(json.dumps(REPORT), encoding="utf-8")
    ai_client.post("/models/chat-model", json={"name": "worse"})
    said = ai_client.get("/models/bench/suggestion").json()["suggestion"]
    assert said["model"] == "good" and "84%" in said["reason"]
    #: Nothing switched by asking.
    assert deps.get_model_manager().chat_model() == "worse"


@pytest.mark.xfail(strict=True, reason="the one-card welcome (55c69ca1) dropped the model step; the suggestion needs a new surface (LEDGER L-chat-1650)")
def test_the_welcome_shows_it_and_only_a_click_switches():
    js = (ROOT / "frontend" / "js" / "onboarding.js").read_text(encoding="utf-8")
    assert "/models/bench/suggestion" in js
    body = js.split("function renderBenchSuggestion(", 1)[1].split("\n  }\n", 1)[0]
    #: The switch and the dismissal are each behind a button's click; nothing runs on draw.
    assert "addEventListener" not in body and body.count("smallButton(") == 2
    assert "/models/chat-model" in body and "Not now" in body
