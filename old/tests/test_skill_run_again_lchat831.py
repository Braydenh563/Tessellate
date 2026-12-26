"""Source text: Run again is page JS drawn under a finished skill answer, so the test pins the source; the browser run is in CHANGELOG.

L-chat-831: a finished skill run offers "Run again", which reopens the dialog the first run used,
filled with that run's values, and starts the same skill with what is chosen.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
TURN = (JS / "chat-turn.js").read_text(encoding="utf-8")
AFTER = (JS / "chat-turn-after.js").read_text(encoding="utf-8")


def _run_again() -> str:
    return TURN.split('label: "ph:arrow-clockwise Run again"', 1)[1].split("function addBubble(", 1)[0]


def test_a_finished_skill_run_gets_run_again_and_nothing_else_does():
    assert "} else if (!stopped && spec.skill) {" in TURN
    #: Last in the chain: a stopped, paused or round-limited run keeps its own Resume or Continue.
    assert TURN.index("} else if (!stopped && spec.skill) {") > TURN.index("} else if (!stopped && ranOutOfRounds) {")


def test_it_reuses_the_first_runs_dialog_prefilled_and_the_same_start():
    body = _run_again()
    assert "askSkillInputs(skill," in body and "spec.skillInputs" in body
    assert "startSkill(skill, values)" in body
    assert 'ensureModule("skills")' in body
    fn = AFTER.split("function askSkillInputs(", 1)[1].split("const close", 1)[0]
    assert "prior[item.name]" in fn


def test_a_cancelled_dialog_leaves_the_offer_standing():
    assert "if (ran === false) button.disabled = false;" in TURN
    assert "cancelled()" in AFTER and '$("skill-run-cancel").onclick = cancel;' in AFTER


def test_a_finished_skill_turn_is_saved_with_its_run_state_so_reopening_keeps_it():
    assert "resumeState.ranOutOfRounds ||\n        resumeState.skill" in TURN
