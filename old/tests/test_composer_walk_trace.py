"""Trace's "Generate from path" with no model (the owner, 2026-11-30): the path's
notes were written in the order the instruction's words ranked them, with a
closing line saying no note mentions "narrative". The flag `path_steps` asks for
a walk: the notes in path order, one cited step each, nothing outside the path.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import date

import pytest

from tessellate.ai import composer_walk
from tessellate.entry import manager
from tests._app_js import frontend_text
from tests.test_composer_route_688 import _ask

TODAY = date(2026, 11, 30)
ASK = (
    "Write a cohesive, publishable narrative weaving these thoughts together. Follow the exact order "
    "the notes are attached in."
)
PATH = [
    "# Harbor ferry\n\nThe ferry leaves at 7:40. The crossing takes twenty minutes.",
    "# Commute plan\n\nI leave home by 7:15 to reach the harbor in time.",
    "# Morning routine\n\nWake at 6:30 and run for half an hour.",
    "# Sleep schedule\n\nBed by 10:30 keeps the early wake up easy.",
]
OUTSIDE = "# Gym log\n\nBench press went up five kilos. Ferry and commute and narrative all missing here."


def _seed(session) -> list[int]:
    ids = [manager.create_entry(session, text).id for text in PATH]
    manager.create_entry(session, OUTSIDE)
    session.commit()
    return ids


def _walk(client, ids, steps):
    return _ask(client, ASK, note_ids=ids, attached_notes_only=True, path_steps=steps, use_tools=False)


def test_the_walk_follows_the_path_in_order(client, session):
    ids = _seed(session)
    events = _walk(client, ids, ["the commute depends on the ferry", "", "sleep sets the wake time"])
    text = events["text"]
    order = [text.index(name) for name in ("Harbor ferry", "Commute plan", "Morning routine", "Sleep schedule")]
    assert order == sorted(order), text


def test_every_step_is_cited_and_nothing_outside_the_path_is(client, session):
    ids = _seed(session)
    events = _walk(client, ids, ["", "", ""])
    rows = events["grounding"][0]["sentences"]
    cited = {row["note_id"] for row in rows}
    assert cited == set(ids), cited
    assert "Gym log" not in events["text"] and "Bench press" not in events["text"]


def test_no_related_panel_names_a_note_outside_the_path(client, session):
    ids = _seed(session)
    events = _walk(client, ids, ["", "", ""])
    assert not events.get("related"), events.get("related")


def test_the_instruction_words_are_not_searched_for(client, session):
    ids = _seed(session)
    text = _walk(client, ids, ["", "", ""])["text"]
    assert "None of these notes" not in text and "narrative" not in text.lower(), text


def test_a_link_reason_is_quoted_as_the_persons_and_a_missing_one_still_joins_the_notes(client, session):
    """The intent moved (L-graph-53): a link with no reason used to be left
    unsaid, which the owner found useless; it is now said plainly."""
    ids = _seed(session)
    text = _walk(client, ids, ["the commute depends on the ferry", "", ""])["text"]
    assert "“the commute depends on the ferry”" in text, text
    assert text.count("in your words") == 1, text
    assert text.count(" the path goes on to ") == 2, text


def test_the_shape_is_a_walk_in_sentence_case_without_dashes(client, session):
    ids = _seed(session)
    text = _walk(client, ids, ["the routine feeds the commute", "", ""])["text"]
    assert "\u2014" not in text and "!" not in text, text
    assert text.startswith("Here is the path"), text
    assert text.count("It starts with ") == 1 and text.count(" reaches ") == 1
    assert text.count("It reads: ") == 3
    for paragraph in re.split(r"\n\n+", text.strip()):
        #: A paragraph may open on a note's bold name: the case is the first letter's.
        assert paragraph.lstrip("*“")[:1].isupper(), paragraph


def test_the_walk_quotes_at_most_two_sentences_of_a_step():
    notes = [{"id": 1, "content": "# A\n\nOne is a thing. Two is a thing too. Three is a third thing."}, {"id": 2, "content": "# B\n\nFour is the last thing."}]
    got = composer_walk.walk(notes, [""], today=TODAY)
    assert got["text"].count("Three is") == 0 and got["text"].count("Two is") == 1, got["text"]


def test_a_single_note_is_not_a_path():
    assert composer_walk.walk([{"id": 1, "content": "# A\n\nOne is a thing."}], [], today=TODAY) is None


def test_without_the_flag_the_answer_is_the_ordinary_one(client, session):
    ids = _seed(session)
    events = _ask(client, ASK, note_ids=ids, attached_notes_only=True, use_tools=False)
    assert "Here is the path" not in events["text"]


# L-graph-53 (owner, "Generate from path does not work well with the composer"):
# measured before the fix on a seeded five-note path, 0 of 4 link sentences
# named both notes ("The link between them says"), and the two links without a
# typed reason said nothing about how the notes connect. The page now sends
# each link as the trace says it, and every step says how the two notes join.

def _pairs(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.])\s+", text)]


def test_every_link_is_one_sentence_naming_both_notes(client, session):
    ids = _seed(session)
    steps = ["linked to (the commute depends on the ferry)", "linked to", "shares #health with"]
    text = _walk(client, ids, steps)["text"]
    names = ["Harbor ferry", "Commute plan", "Morning routine", "Sleep schedule"]
    for a, b in zip(names, names[1:]):
        assert any(a in s and b in s for s in _pairs(text)), (a, b, text)
    assert "“the commute depends on the ferry”" in text, text
    assert "**Commute plan** is linked to **Morning routine**." in text, text
    assert "both tagged #health" in text, text


def test_a_guessed_reason_is_not_quoted_as_the_persons():
    notes = [{"id": 1, "content": "# A\n\nOne is a thing."}, {"id": 2, "content": "# B\n\nTwo is a thing."}]
    text = composer_walk.walk(notes, ["linked to (both are things, 72% confidence, deduced)"], today=TODAY)["text"]
    assert "72%" not in text and "deduced" not in text and "your words" not in text, text
    assert "guess" in text and "“both are things”" in text, text


def test_a_stop_that_is_not_a_note_is_said_as_what_joins_them():
    notes = [{"id": 1, "content": "# A\n\nOne is a thing."}, {"id": 2, "content": "# B\n\nTwo is a thing."}]
    said = lambda step: composer_walk.walk(notes, [step], today=TODAY)["text"]  # noqa: E731
    assert "**A** and **B** both name Paris." in said("via entity “Paris”"), said("via entity “Paris”")
    assert "share the attached document “Spec”" in said("via document “Spec”")
    assert "read alike" in said("is related to")
    assert "same reply thread" in said("was replied to by")


def test_the_walk_closes_by_saying_how_far_it_went(client, session):
    ids = _seed(session)
    text = _walk(client, ids, ["", "", ""])["text"]
    assert text.rstrip().endswith("So **Harbor ferry** reaches **Sleep schedule** in 3 links."), text


def _hand_off(route: dict) -> dict:
    source = frontend_text("graph-trace.js")
    match = re.search(r"^function tracePathHandOff\(route\) \{.*?^\}", source, re.S | re.M)
    assert match, "tracePathHandOff is gone from graph-trace.js"
    script = match.group(0) + f"\nprocess.stdout.write(JSON.stringify(tracePathHandOff({json.dumps(route)})));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_sends_only_notes_and_one_step_between_each_pair():
    """A document or entity stop has a string id the chat request refuses
    (`note_ids` are integers): the page sent the route's ids whole."""
    route = {
        "nodes": [{"id": 1, "type": "note"}, {"id": "entity:4", "type": "entity", "preview": "Paris"}, {"id": 2}, {"id": 3}],
        "steps": [{"how": "names"}, {"how": "is named in"}, {"how": "linked to (a reason)"}],
    }
    got = _hand_off(route)
    assert got == {"noteIds": [1, 2, 3], "pathSteps": ["via entity “Paris”", "linked to (a reason)"]}, got
