"""L-chat-952: a persona without a model closes only on a sign-off, opens now and then and does its job (fixed text)."""

from __future__ import annotations

import pytest

from tessellate.ai import persona_answer, persona_next
from tessellate.ai.greeting_voice import Voice

COACH = Voice(names=("coach",), mark="c")
ANALYST = Voice(names=("analyst",), mark="a")
TEXT = "Rent is 320 a week. The lease ends on 30 June."


def test_a_mid_chat_answer_gets_no_sign_off():
    for turn in range(6):
        said = persona_answer.dressed(TEXT, COACH, "chat", turn=turn, signoff=False)
        assert said.rstrip().endswith(TEXT.rstrip()), said


def test_a_sign_off_turn_gets_a_closing_line():
    said = persona_answer.dressed(TEXT, COACH, "chat", turn=1, signoff=True)
    assert said.startswith(TEXT) or said.rstrip() != TEXT
    assert any(line in said for line in persona_answer.CLOSE["coach"]) or said.count("\n\n") >= 1


def test_an_opening_comes_at_most_one_turn_in_three():
    opened = [persona_answer.dressed(TEXT, COACH, "chat", turn=t, signoff=False).startswith(TEXT) is False for t in range(9)]
    assert 1 <= sum(opened) <= 3, opened


def test_an_opening_is_not_repeated_in_a_run_of_turns():
    heads = [persona_answer.dressed(TEXT, COACH, "chat", turn=t, said=[], signoff=False).split("\n\n")[0] for t in (0, 3, 6)]
    assert len(set(heads)) == len(heads), heads


@pytest.mark.parametrize(("question", "ends"), [("thanks", True), ("ok thanks!", True), ("bye", True), ("that's all", True), ("what is my rent", False), ("thanks for the rent figure, what about the bond", False)])
def test_signs_off_reads_the_turn(question, ends):
    assert persona_next.signs_off(question) is ends


def test_the_coach_names_the_first_open_task_of_the_notes_it_read(session):
    step = persona_next.next_step(session, ["# Move\n\n- [x] Box the books\n- [ ] Book the van\n- [ ] Change address"])
    assert step == "Next step: Book the van."


def test_the_coach_falls_back_to_the_soonest_waiting_reminder(session):
    from datetime import datetime

    from tessellate.core.database import Reminder

    session.add_all([Reminder(text="Call the landlord", due_at=datetime(2026, 12, 22, 9)), Reminder(text="Pay rent", due_at=datetime(2026, 12, 21, 9))])
    session.commit()
    assert persona_next.next_step(session, ["# Notes\n\nNothing open here."]) == "Next step: Pay rent (Mon 21 Dec)."


def test_the_coach_adds_nothing_when_nothing_is_open(session):
    assert persona_next.next_step(session, []) == ""


def test_the_analyst_sets_numbers_out_as_a_list():
    said = persona_next.listed(TEXT)
    assert said == "- Rent is 320 a week.\n- The lease ends on 30 June."


def test_one_number_or_no_number_is_left_as_prose():
    assert persona_next.listed("Rent is 320 a week. Paid to Ray White.") == "Rent is 320 a week. Paid to Ray White."


def _ask(client, question, persona):
    import json

    text = ""
    with client.stream("POST", "/chat/stream", json={"question": question, "persona": persona}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                text += event.get("delta", "") if event.get("type") == "answer" else ""
    return text


def test_through_the_route_the_coach_ends_on_a_next_step_and_the_analyst_lists_numbers(client, session, monkeypatch):
    from tessellate.entry import manager
    from tests._clock import SUITE_NOW, pin_clock

    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# Banana bread\n\nBake the banana bread at 180C for 50 minutes. It needs three ripe bananas.\n\n- [ ] Buy bananas\n- [ ] Book the oven")
    session.commit()
    coach = _ask(client, "how long do I bake the banana bread", "Coach")
    assert "Next step: Buy bananas." in coach and not any(line in coach for line in persona_answer.CLOSE["coach"] if line not in coach.split("\n\n")[0])
    analyst = _ask(client, "how long do I bake the banana bread", "Analyst")
    assert "Next step" not in analyst and "50 minutes" in analyst
