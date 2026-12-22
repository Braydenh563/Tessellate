"""A skill run stops asking when a rewritten step draws the same words, and speaks in words, not tool ids (audit
2026-12-22 a1 harness, fake transport)."""

from __future__ import annotations

import shutil
import subprocess

import pytest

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
