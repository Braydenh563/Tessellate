"""Source text: the Skills tab's Run state is frontend JS in the library and settings files, which pytest cannot run.

L-chat-294: the Skills tab's Run follows the chat picker's no-model predicate.

The owner: with no model the Skills tab kept every skill enabled while the chat picker greyed the ones that write in
their own words. the card's `syncGate` closure is run for real under node with stubbed globals; the What may run lines: reads source text because
each line is copy that must match the code it describes, so it is read from source and each checked against the code it describes (see the comment above `LEARNED_SWITCH_COPY`).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
CARDS = (JS / "library-create-skills.js").read_text(encoding="utf-8")
LEARNED = (JS / "settings-controls-learned.js").read_text(encoding="utf-8")


def _sync() -> str:
    start = CARDS.index("  const syncGate = () => {")
    return CARDS[start : CARDS.index("\n  };", start) + 5]


def gate(off: bool, composer: bool) -> dict:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    script = f"""
const aiIsOff = () => {json.dumps(off)};
const SKILL_NEEDS_MODEL = "WHY";  // skills-boot.js since L-general-153: the card reads it before skills.js is in
const run = {{ disabled: false, title: "" }}, gate = {{ hidden: true }};
const skill = {{ name: "S", composer: {json.dumps(composer)} }};
{_sync()}
syncGate();
console.log(JSON.stringify({{ disabled: run.disabled, title: run.title, gateHidden: gate.hidden }}));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def test_no_model_greys_a_skill_that_writes_in_its_own_words():
    state = gate(off=True, composer=False)
    assert state == {"disabled": True, "title": "WHY", "gateHidden": False}


def test_no_model_leaves_a_composer_skill_open():
    assert gate(off=True, composer=True)["disabled"] is False


def test_a_model_opens_every_skill_and_hides_the_reason():
    state = gate(off=False, composer=False)
    assert state["disabled"] is False and state["gateHidden"] is True
    assert state["title"].startswith("Run ")


def test_the_card_rereads_on_a_model_change():
    assert 'document.addEventListener("mm-model-gate"' in CARDS and "syncGate();" in CARDS


def test_what_may_run_says_what_a_model_changes():
    block = LEARNED[LEARNED.index("const LEARNED_SWITCH_COPY") :][:1800]
    kinds = dict(re.findall(r"(\w+): \[\"[^\"]+\", \"[^\"]+\", \"(works|better|needs)\"\]", block))
    assert kinds == {
        "night_shift": "better", "margin_reader": "works", "open_questions": "better", "resurfacing": "works",
        "evidence_checks": "works", "corrections": "works", "model_bench": "needs",
    }
    assert "Works without a model." in LEARNED and "Better with a model." in LEARNED
    assert "noModel = needs === \"needs\" && aiIsOff()" in LEARNED and "box.disabled = paused || noModel" in LEARNED
