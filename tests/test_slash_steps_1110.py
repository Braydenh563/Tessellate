"""Source text: one test reads the lazy helper's names, because the panel is measured in a browser that may be missing.
L-chat-1110: a bare /list is a stepped guide (which kinds, which period, which word) that fills the command line as it
goes, with Back and Cancel, the kinds ticked rather than typed.

The owner, 2026-10-12: a command typed with no words guides, a step at a time, writing the line it will send. The steps
are served by `ai/slash_args.py` (`GET /chat/commands/args`); every line the guide can write is read by `/list` itself
(`ai/slash_list.py`), asserted here; the panel is measured in the browser by `tests/_slash_steps_live.js`.
"""

from __future__ import annotations

import itertools
from datetime import datetime

import pytest

from tessellate.ai import slash, slash_args, slash_extra
from tessellate.entry import manager
from tests import _slash_live

NOW = datetime(2026, 10, 17, 12, 0)
STEPS = slash_args.ARGS["list"]["steps"]


def _line(picks: list) -> str:
    """The line the guide writes (`stepLine`, slash-args.js), for the same picks."""
    parts = ["/list"]
    for step, got in zip(STEPS, picks, strict=True):
        if not got:
            continue
        if step.get("lead"):
            parts.append(step["lead"])
        parts.append(" ".join(got) if step.get("multi") else f'"{got}"' if step.get("free") and " " in got else got)
    return " ".join(parts)


def test_the_list_guide_asks_kinds_then_when_then_a_word():
    assert [s["ask"] for s in STEPS] == ["Which kinds?", "Changed when?", "Holding which word?"]
    assert STEPS[0]["multi"] and "mind maps" in STEPS[0]["chips"] and "meetings" in STEPS[0]["chips"]
    assert [s.get("lead") for s in STEPS] == [None, "edited", "with"]
    assert STEPS[1]["skip"] == "Any time" and STEPS[2]["skip"] == "Any word"


def test_the_route_serves_the_steps(client):
    served = client.get("/chat/commands/args").json()["args"]["list"]
    assert served["steps"] == STEPS


@pytest.fixture()
def notebook(session):
    manager.create_entry(session, "# Golf\n\nNine holes with Sam.", "Sport", ["golf"])
    session.commit()
    return session


KINDS = [["notes"], ["notes", "mind maps"], ["documents", "boards", "files"], ["reminders", "meetings"]]
SPANS = ["", *STEPS[1]["chips"]]
WORDS = ["", "golf", "nine holes"]


@pytest.mark.parametrize(("kinds", "span", "word"), list(itertools.product(KINDS, SPANS, WORDS)))
def test_every_line_the_guide_writes_is_read_by_list(notebook, kinds, span, word):
    line = _line([kinds, span, word])
    if len(kinds) == 1 and not span and not word:  # a plain single kind is the sentence "list my notes", which the turn answers
        assert slash_extra.SAID["list"](kinds[0]) == f"list my {kinds[0]}"
        return
    answer = slash.answer(notebook, line, NOW, typed_only=True)
    assert answer and "couldn't" not in answer and "Say which" not in answer, (line, answer)
    if word == "nine holes" and kinds == ["notes"] and not span:  # a phrase in quotes is one phrase
        assert "[**Golf**]" in answer, answer


def test_the_guide_lives_in_the_lazy_helper():
    js = (_slash_live.ROOT / "frontend" / "js" / "slash-args.js").read_text(encoding="utf-8")
    for needle in ("function stepLine", "slash-steps-back", "slash-steps-cancel", "spec.steps ? buildSteps() : build(spec)"):
        assert needle in js, needle


needs_node = pytest.mark.skipif(not _slash_live.NODE, reason="needs node")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return _slash_live.run_live(tmp_path_factory, "_slash_steps_live.js")


@needs_node
def test_the_first_step_ticks_kinds_and_writes_the_line(live):
    first = live["first"]
    assert first["ask"] == "Step 1 of 3: Which kinds?" and first["nextOff"] and first["backOff"]
    assert live["ticked"]["pressed"] == ["notes", "mind maps"] and live["ticked"]["input"] == "/list notes mind maps "
    assert live["unticked"]["pressed"] == ["mind maps"] and live["unticked"]["input"] == "/list mind maps "


@needs_node
def test_the_period_and_word_steps_fill_the_line_and_back_keeps_them(live):
    assert live["period"]["ask"] == "Step 2 of 3: Changed when?" and live["period"]["next"] == "Any time"
    assert live["periodPicked"]["input"] == "/list mind maps notes edited last week " and live["periodPicked"]["next"] == "Next"
    assert live["word"]["word"] and live["word"]["next"] == "Done"
    assert live["word"]["input"] == '/list mind maps notes edited last week with "night guard" '
    assert live["back"]["pressed"] == ["last week"] and not live["back"]["backOff"]


@needs_node
def test_done_leaves_the_line_to_send_and_cancel_clears_it(live):
    assert live["done"] is None and live["doneFocus"] == "chat-input"
    assert live["doneInput"] == '/list mind maps notes edited last week with "night guard" '
    assert live["cancelled"] is None and live["cancelInput"] == ""


@needs_node
def test_the_guide_never_covers_send(live):
    for key in ("first", "period", "word"):
        assert live[key]["box"]["bottom"] <= live[key]["send"]["top"], key
        assert live[key]["overflow"] == 0, key
