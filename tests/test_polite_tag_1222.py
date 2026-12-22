"""A tag asked for politely, and a skill called by its name (2026-12-22 audit, a1)."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_suggest, capability, skill_composer, skill_names, which_one
from tests._chat_acts import ask, events, note, said


@pytest.mark.parametrize("lead", ["", "please ", "can you ", "could you ", "would you ", "Could you please "])
def test_a_polite_tag_is_the_same_tag(client, lead):
    kept = note(client, "# Harbor project\nPlan the pier")
    line, card = ask(client, f"{lead}tag Harbor project as work")
    assert card and card["steps"] == [{"name": "tag_note", "arguments": {"note_ids": [kept], "add": ["work"]}}], line


@pytest.mark.parametrize("sentence", ["can you tag notes?", "can you tag my notes", "do you file notes", "could you file my notes under categories", "can you tag things as work"])
def test_what_it_can_do_is_still_a_question(sentence):
    assert capability.asks(sentence)


@pytest.mark.parametrize("sentence", ["tag the harbor note work", "can you tag the harbor note work for me", "tag harbor as work", "move the harbor note to Work"])
def test_one_of_several_is_asked_about(client, sentence):
    for title in ("Harbor project", "Harbor prototype feedback", "Harbor meeting notes"):
        note(client, f"# {title}\nThe pier")
    line, card = ask(client, sentence)
    assert card is None and line.startswith("Which note about “harbor”"), line


@pytest.mark.parametrize("asked", ["tag the harbor note work", "could you tag harbor as work", "pin the harbor note", "delete harbor"])
@pytest.mark.parametrize("reply", ["Harbor prototype feedback", "the prototype one", "the feedback note please"])
def test_the_answer_to_which_note_carries_the_act_on(client, asked, reply):
    ids = {title: note(client, f"# {title}\nThe pier") for title in ("Harbor project", "Harbor prototype feedback")}
    line, _ = ask(client, asked)
    line, card = ask(client, reply, [{"question": asked, "answer": line}])
    assert card, line
    args = card["steps"][0]["arguments"]
    assert (args.get("note_ids") or [args.get("note_id")]) == [ids["Harbor prototype feedback"]]


def test_the_second_one_is_the_second_named_and_a_new_question_is_its_own():
    last = [{"question": "tag harbor as work", "answer": "Which note about “harbor”: “Harbor a” or “Harbor b”?"}]
    assert which_one.fill("the second one", composer_suggest.reference("the second one"), last) == "tag Harbor b as work"
    assert which_one.fill("the last", composer_suggest.reference("the last"), last) == "tag Harbor b as work"
    for other in ("the third", "harbor", "never mind", "what is due today?", "buy milk", "yes"):
        assert which_one.fill(other, composer_suggest.reference(other), last) is None, other


def test_a_set_of_notes_is_still_a_set(client):
    for title in ("Harbor project", "Harbor plans"):
        note(client, f"# {title}\nThe pier")
    line, card = ask(client, "tag my notes about harbor with work")
    assert card and len(card["steps"][0]["arguments"]["note_ids"]) == 2, line


@pytest.mark.parametrize(("sentence", "name"), [
    ("Auto-tag my notes", "Auto-tag my notes"), ("auto tag my notes", "Auto-tag my notes"), ("suggest tags for my notes", "Auto-tag my notes"),
    ("Tidy suggestions", "Tidy suggestions"), ("tidy my notes", "Tidy suggestions"), ("clean up my notes", "Tidy suggestions"),
    ("notebook health check", "Notebook health check"), ("Find notes worth combining", "Find notes worth combining"), ("find loose ends", "Find loose ends"),
])
def test_a_skill_is_run_by_its_name(client, sentence, name):
    note(client, "Buy milk")
    turn = events(client, sentence)
    assert f"“{name}”" in said(turn), turn
    assert name in skill_composer.RUNS


def test_every_skill_that_runs_with_no_model_is_understood_typed(client):
    note(client, "Buy milk")
    for name, (kind, _) in skill_composer.RUNS.items():
        if name == "Catch up on a topic":  # asks for its topic in the Skill menu
            continue
        assert skill_names.read(name) == name or kind == "ask" or name == "Link related notes", name


@pytest.mark.parametrize("sentence", ["tag the untagged note as home", "find loose change", "tidy the shed", "health check at the doctor", "clean up the kitchen"])
def test_a_note_about_tidying_is_not_a_skill(sentence):
    assert skill_names.read(sentence) is None
