"""A skill run stops asking when a rewritten step draws the same words, and speaks in words, not tool ids (audit
2026-12-22 a1 harness, fake transport)."""

from __future__ import annotations

import shutil
import subprocess
from types import SimpleNamespace

import pytest

from tessellate.ai import skill_runner
from tessellate.api import chat_turn
from tests._app_js import with_pieces
from tests._skill_run import run_for_test
from tests.test_harness_verifier import COUNTING_SKILL, _save


def _run(fake_ollama):
    _save(COUNTING_SKILL)
    fake_ollama.tool_script = [[]]  # answers in words, never calls the tool
    return run_for_test(fake_ollama, skill="count_them")


def _states(run) -> list[str]:
    return [e["state"] for e in run.events if e["type"] == "step"]


def test_a_rewrite_that_draws_the_same_reply_ends_the_run(app_state, fake_ollama, fake_embeddings, session):
    run = _run(fake_ollama)
    states = _states(run)
    assert states.count("replanned") == 1, "a second rewrite is not spent on the same words"
    assert states.count("stalled") == 2 and states[-1] == "stalled"
    assert states.count("retrying") == 2, "the rewritten step is asked once, not three times"
    last = [e for e in run.events if e["type"] == "step"][-1]
    assert "Tried 4 times" in last["reason"]


def test_a_run_speaks_in_words(app_state, fake_ollama, fake_embeddings, session):
    run = _run(fake_ollama)
    said = [e["reason"] for e in run.events if e["type"] == "step" and e.get("reason")] + [run.verification.reason]
    assert said
    for line in said:
        assert "count_notes" not in line and "attempt(s)" not in line and "postcondition" not in line, line
    plan = next(e for e in run.events if e["type"] == "plan")
    assert plan["tools"] == ["count_notes"] and plan["tools_said"] == ["count your notes"]
    assert run.verification.reason == "the run stopped at step 1 of 1, so the result was not checked"


def test_the_writes_line_says_what_the_tool_does(session):
    from tessellate.ai import plan_writes
    from tests._clock import SUITE_LOCAL

    assert plan_writes.step_writes(session, "For each pair, call rename_tag on the odd one.", SUITE_LOCAL) == ["maybe rename a tag"]


@pytest.mark.skipif(not shutil.which("node"), reason="node reads the page's own line")
def test_the_tools_line_reads_as_words_on_a_saved_run_too():
    source = with_pieces("chat-turn-agent.js")
    start = source.index("line.textContent = `This run can:") + len("line.textContent = ")
    line = source[start : source.index("\n", start)].rstrip(";")
    for plan, said in (("{tools:['tag_note'],tools_said:['tag a note']}", "tag a note"), ("{tools:['tag_note']}", "tag note")):
        out = subprocess.run(["node", "-e", f"const plan = {plan}; console.log({line})"], capture_output=True, text=True, check=True)
        assert out.stdout.strip() == f"This run can: {said}"


def test_a_reason_follows_the_steps_own_words():
    source = with_pieces("chat-turn-agent.js")
    assert 'item.insertBefore(why, item.querySelector(".plan-step-writes"))' in source


@pytest.mark.parametrize("reply", ["I could not find anything in your notes about that.", "There are no notes.", "Sorry, no."])
def test_a_reply_that_is_no_instruction_never_becomes_the_steps_name(reply):
    from tessellate.ai import skill_runner

    assert skill_runner._NOT_A_STEP.match(reply)
    assert not skill_runner._NOT_A_STEP.match("Call list_entries once and read the titles")
    assert not skill_runner._NOT_A_STEP.match("Identify the notes")


def test_a_refused_try_takes_its_words_with_it():
    """Eight tries at a step left one sentence in the answer eight times (blind test 1222)."""
    step = with_pieces("chat-turn-agent.js").split("answerSteps.splice(tryFrom)", 1)
    assert len(step) == 2 and "step.el.remove()" in step[1][:80]
    assert '"retrying"' in step[0][-200:] and '"replanned"' in step[0][-200:]


def test_the_saved_answer_drops_a_refused_try_too():
    """The page dropped the words and the closing `answer_final` put all eight back."""
    turn = SimpleNamespace(answer_text="", in_prose=False, try_from=0, touched_note_ids=[], web_failed="")

    def say(kind, **payload):
        chat_turn._fold_event(turn, kind, payload, None)

    say("step", state="running")
    say("answer", delta="Kept.")
    say("step", state="done")
    say("step", state="running")
    for state in ("retrying", "retrying", "stalled", "replanned"):
        say("answer", delta="Nothing found.")
        say("step", state=state)
    assert turn.answer_text == "Kept."
    say("answer", delta="Nothing found.")
    say("step", state="stalled")
    assert turn.answer_text == "Kept.\n\nNothing found."


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_step_that_ends_in_a_full_stop_is_followed_by_a_sentence():
    source = with_pieces("chat-turn-agent.js")
    after = source[source.index("const afterStep = ") : source.index("};", source.index("const afterStep = ")) + 2]
    script = after + 'console.log(afterStep("Read them.", "nothing changed") + "|" + afterStep("Read them", "nothing changed"));'
    said = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.strip("\n")
    assert said == " Nothing changed|, nothing changed"
    assert "why.textContent = afterStep(" in source


def test_the_plan_row_says_the_rewritten_call_in_words():
    """The row shows the instruction that ran (test_agent_plan.py), but the tool's id is the model's word for it."""
    step = "Find the notes I saved in the last 7 days."
    shown = skill_runner._shown(skill_runner._fallback_replan(step, {"tools": ["list_notes"]}))
    assert shown == f"{step} Only list your notes, once."
    assert skill_runner._shown(skill_runner._fallback_replan(step, {})) == f"{step} Do one thing only."
    assert skill_runner._shown(step) == step
