"""Filing with no model: the notebook's own words (INBOX 434).

Before, with no chat model and no embedding model, every note went to
Uncategorised while the log said "the keyword fallback". These pin the real
fallback: it files from the notes already filed, says so, abstains when
unsure, and a move by hand afterwards is a correction it learns from.
"""

from __future__ import annotations

import time

from tessellate.ai import lexical_filing
from tessellate.ai.lexical_filing import tokens
from tests._clock import cpu_time
from tests._wait import Patience


def _wait_settled(client, entry_id, timeout=240.0):
    """Poll until the background filing pass settles the note.

    The ceiling is generous on purpose: it is not a speed claim (that is
    `test_it_stays_fast_on_a_large_notebook`), only how long a starved
    machine may take to schedule the filing thread before the test gives up.
    At 10 s it failed whenever four cores were shared with a dozen busy
    processes, and the assertion that followed blamed the filing logic."""
    patience = Patience(timeout)
    status = {}
    while patience.left():
        status = client.get(f"/entries/{entry_id}/filing").json()
        if status["filing_state"] != "pending":
            return status
        time.sleep(0.05)
    raise AssertionError(f"note {entry_id} was still pending after {timeout}s: {status}")


def _seed(client):
    for content, category in (
        ("Leg day: squats 5x5 at 80kg, deadlifts after", "Gym"),
        ("Bench press PR today, 60kg for 3 reps", "Gym"),
        ("Rowing machine 2k in 8 minutes, then squats", "Gym"),
        ("Pasta with garlic, chilli and lemon, serves two", "Recipes"),
        ("Banana bread: three bananas, flour, sugar, bake 50 minutes", "Recipes"),
        ("Lemon chicken traybake with potatoes and garlic", "Recipes"),
    ):
        client.post("/entries", json={"content": content, "category": category})


def _file(client, content):
    created = client.post("/entries", json={"content": content, "defer_filing": True}).json()
    return _wait_settled(client, created["id"]), created["id"]


def test_words_are_folded_and_stop_words_dropped():
    assert tokens("The Squats and the bananas, Cities!") == ["squat", "banana", "city"]
    assert tokens("5x5 at 80kg") == ["5x5", "80kg"]
    assert tokens("it is what it is") == []


def test_a_note_files_by_the_notebooks_own_words_with_no_model(client):
    _seed(client)
    status, _ = _file(client, "squats and deadlifts again, felt strong")
    assert status["category"] == "Gym"
    assert status["filed_by"] == "words"
    status, _ = _file(client, "garlic and lemon pasta for dinner")
    assert status["category"] == "Recipes"


def test_it_abstains_rather_than_guessing(client):
    _seed(client)
    status, _ = _file(client, "call the plumber about the boiler")
    assert status["category"] == "Uncategorised"
    assert status["filed_by"] == "none"


def test_a_clear_lead_files_even_when_a_stray_word_splits_the_share(session):
    """CI's E2E run, 2026-10-06: "Tried a sourdough focaccia: 75% hydration,
    olive oil, rosemary, baked hot" stayed Uncategorised with no model,
    because "oil" and "hot" also sit in other categories' notes and the share
    rule alone abstained. The decision (WORLD_CLASS 23) files on a lead
    (`FILE_LEAD`); a close race still abstains."""
    from tessellate.ai import lexical_filing
    from tessellate.entry import manager

    for content, category in (
        ("Sourdough loaf, 70% hydration, baked in a hot oven", "Cooking"),
        ("Focaccia with rosemary and olive oil", "Cooking"),
        ("Pasta with garlic and chilli oil", "Cooking"),
        ("Oil the squeaky hinge on the back door", "Home"),
        ("The hot water tank needs a new thermostat", "Home"),
        ("Hot bath for the sore back", "Health"),
        ("Physio exercises for the back", "Health"),
        ("Red notebook, spiral bound", "Stationery"),
        ("Red notebook for the desk", "Desk"),
        ("Red notebook, ruled", "Stationery"),
        ("Red notebook by the phone", "Desk"),
    ):
        manager.create_entry(session, content, category_name=category)
    session.commit()
    match = lexical_filing.lexical_category(session, "Tried a sourdough focaccia: 75% hydration, olive oil, rosemary, baked hot")
    assert match is not None and match.name == "Cooking" and match.confidence < 85
    assert match.why
    assert lexical_filing.lexical_category(session, "a red notebook") is None


def test_a_category_named_in_the_note_counts(client):
    _seed(client)
    status, _ = _file(client, "gym: new shoes arrived")
    assert status["category"] == "Gym"


def test_a_category_needs_two_examples(client):
    client.post("/entries", json={"content": "quarterly tax return lodged", "category": "Tax"})
    status, _ = _file(client, "tax return reminder")
    assert status["category"] == "Uncategorised"


def test_moving_a_words_filed_note_is_a_correction(client):
    _seed(client)
    status, entry_id = _file(client, "squats and deadlifts again")
    assert status["filing_state"] == "words"
    moved = client.put(f"/entries/{entry_id}", json={"category": "Recipes"})
    assert moved.status_code == 200
    after = client.get(f"/entries/{entry_id}/filing").json()
    assert after["filing_state"] == "done"
    assert after["filed_by"] == "user"


def test_it_stays_fast_on_a_large_notebook(client):
    from tessellate.core import deps

    words = "alpha beta gamma delta epsilon zeta eta theta iota kappa".split()
    with deps.get_db().session() as session:
        from tessellate.entry import manager

        for i in range(800):
            manager.create_entry(session, f"{words[i % 10]} note {i} about {words[(i * 3) % 10]}", category_name=f"C{i % 8}")
        session.commit()
        #: CPU time of this process, not the wall clock: the claim is that the
        #: pass does little work on 800 notes, and the wall clock also counts
        #: every slice the scheduler hands to other processes.
        #: The least of three cold passes (the corpus forgotten each time): a
        #: starved machine slows a pass by whatever it takes from the cache and
        #: the scheduler, never by less than the work, so the minimum is the work.
        #: The bound is the same 0.5 s of CPU; it failed at 0.8 with a dozen
        #: other test runs on four cores while the work itself was 0.1 s.
        took = 99.0
        for _ in range(3):
            lexical_filing.forget_corpus()
            with cpu_time() as cpu:
                lexical_filing.lexical_category(session, "alpha gamma note")
            took = min(took, cpu.took)
        assert took < 0.5, took


def test_an_unfiled_note_offers_categories_to_choose(client):
    _seed(client)
    status, _ = _file(client, "garlic for the weekend")
    if status["category"] == "Uncategorised":
        assert status["suggestions"][0] == "Recipes"
    status, _ = _file(client, "call the plumber about the boiler")
    assert status["category"] == "Uncategorised"
    # Nothing in its words: the categories used most recently.
    assert set(status["suggestions"]) <= {"Gym", "Recipes"} and status["suggestions"]


def test_a_filed_note_offers_nothing(client):
    _seed(client)
    status, _ = _file(client, "squats and deadlifts again, felt strong")
    assert status["suggestions"] == []
