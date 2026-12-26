"""Source text: the dashboard's opt-in goals widget is frontend JS that pytest cannot run; the composer's goal answers are run for behaviour in the other tests.

Owner, 2026-12-05: "the agent and composer cant interact with or see goals".
"what goals do I have?" was answered "I couldn't find anything on 'goals'"
while the Goals tab held "Finish Snipdeck" (no steps) and "Finish Tessellate"
(0 of 5). The composer now reads the Goals table: the list with X of Y done,
one goal's open steps, and with a model up the same answer is handed over as
facts (CHAT_PLAN decision 75, parity).

Reads source text because: the Dashboard Goals widget is opt-in wiring across three
scripts, and its presence in the widget list is a load-order fact a unit test cannot
render; the bar width is measured in the CHANGELOG line."""

from __future__ import annotations

import re

from datetime import datetime

import pytest

from tessellate.ai import composer_goals
from tessellate.ai.composer_study import Ctx
from tessellate.api import chat_extra
from tessellate.repo import goals as goals_repo
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 5, 10, 0)
STEPS = ["Write the docs", "Fix the graph", "Ship the installer", "Record the demo", "Tag the release"]


@pytest.fixture
def goals(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    goals_repo.create(session, "Finish Snipdeck")
    goals_repo.create(session, "Finish Tessellate", target_date="2026-12-31", items=[{"text": s} for s in STEPS])
    goals_repo.create(session, "Groceries", kind="list", items=[{"text": "Milk"}])
    session.commit()
    return session


@pytest.mark.parametrize("said", [
    "what goals do I have?", "what are my goals", "show me my goals", "list my goals", "my goals",
    "how are my goals going?", "progress on my goals", "do I have any goals", "goals",
])
def test_the_goals_ask_lists_each_goal_with_progress(client, goals, said):
    text = _ask(client, said, use_tools=False)["text"]
    assert "couldn't find" not in text, text
    assert "Finish Snipdeck" in text and "Finish Tessellate" in text, text
    assert "0 of 5" in text, text
    assert "Groceries" not in text, text  # a list is not a goal


@pytest.mark.parametrize("said", [
    "what's left on Finish Tessellate", "what is left for tessellate?", "how far am I with finish tessellate",
    "what are the steps for Finish Tessellate", "progress on tessellate",
])
def test_one_goal_names_its_open_steps(client, goals, said):
    text = _ask(client, said, use_tools=False)["text"]
    assert "Finish Tessellate" in text and "0 of 5" in text, text
    assert all(s in text for s in STEPS), text
    assert "31 December" in text, text


def test_a_goal_with_no_steps_says_so(goals):
    reply = composer_goals.answer(Ctx(question="what's left on snipdeck", notes=[], now=NOW, goals=chat_extra._goals(goals)))  # noqa: SLF001
    assert reply is not None and "no steps yet" in reply.text, reply


def test_no_table_goals_leaves_the_ask_to_the_notes(session):
    """L254: notes tagged or titled goal answer when the Goals tab is empty."""
    assert composer_goals.answer(Ctx(question="what goals do I have", notes=[], now=NOW, goals=[])) is None


def test_unrelated_asks_are_left_alone(goals):
    got = chat_extra._goals(goals)  # noqa: SLF001
    for said in ["what is the capital of France", "my goals note from monday says what", "remind me to call mum", "what's left in the fridge"]:
        assert composer_goals.answer(Ctx(question=said, notes=[], now=NOW, goals=got)) is None, said


def test_the_answer_offers_follow_ons(goals):
    reply = composer_goals.answer(Ctx(question="what goals do I have", notes=[], now=NOW, goals=chat_extra._goals(goals)))  # noqa: SLF001
    assert any("Finish Tessellate" in a for a in reply.asks), reply.asks


def test_with_a_model_the_same_answer_is_facts(goals):
    """Parity: `facts_events` hands the model the goals the composer says."""
    events = chat_extra.facts_events(goals, "what goals do I have?", now=NOW)
    said = "".join(e.get("delta", "") for e in events or [])
    assert "Finish Tessellate" in said and "0 of 5" in said, events


def test_the_dashboard_has_an_opt_in_goals_widget(client, goals):
    """Owner: goals "could maybe do with a dashboard widget". Opt-in, as every
    widget added after the dashboard shipped (INBOX 270)."""
    from pathlib import Path

    js = "".join((Path("frontend/js") / f).read_text() for f in ("dashboard.js", "dashboard-cards.js", "navigation.js"))
    assert 'goals: { title: "ph:target Goals"' in js
    assert re.search(r'DASH_OPT_IN = \[[^\]]*"goals"', js)
    body = js[js.index("DASH_WIDGETS.goals.render = async function renderGoalsWidget"):][:1800]
    #: Its figures moved to the Statistics page's `goals_open` (038cb4a25, one route for the dashboard): what the old
    #: `/goals?kind=goal&state=open` and "X of Y done" held is asked of that route.
    assert "(await dashFigures()).all.goals_open?.rows" in body and 'run: "goals"' in body
    assert "meta: goal.side" in body and "value: goal.percent" in body
    goals_repo.create(goals, "Old goal", items=[{"text": "a", "done": True}])
    done = goals_repo.create(goals, "Done goal")
    done.done_at = NOW
    goals.commit()
    rows = client.get("/statistics/widgets").json()["all"]["goals_open"]["rows"]
    assert {row["title"]: row["side"] for row in rows} == {
        "Finish Snipdeck": "No steps yet", "Finish Tessellate": "0 of 5 done", "Old goal": "1 of 1 done"}
    assert {row["title"]: row["percent"] for row in rows}["Old goal"] == 100
    assert 'goals: () => showNotesSection("goals"' in js


def test_the_goals_page_has_one_name_its_tabs():
    """L-ui-modernisation-6962 (1): the tab said "Goals and lists" and the page under it "Goals". The page's title is read
    from the tab, and an answer that sends somebody there says the same words."""
    from pathlib import Path

    notes = Path("frontend/surfaces/notes.html").read_text(encoding="utf-8")
    tab = re.search(r'data-section="goals"[^>]*>([^<]+)</button>', notes).group(1)
    assert tab == composer_goals.PAGE
    assert '<h2 id="goals-heading"></h2>' in notes, "the title is not typed a second time"
    init = Path("frontend/js/goals-view.js").read_text(encoding="utf-8").split("function initGoalsView", 1)[1]
    assert """$("goals-heading").textContent = document.querySelector('#notes-subtabs [data-section="goals"]').textContent""" in init


def test_the_guide_says_what_the_composer_and_widget_read():
    from tessellate.ai.help_topics_more_front import FRONT_TOPICS as TOPICS

    body = next(t["body"] for t in TOPICS if t["id"] == "goals-lists")
    assert "what's left on a goal" in body and "Goals widget" in body


@pytest.mark.parametrize("said", ["how am I doing on my goals", "how am I doing with my goals?", "show my Groceries list", "what's on my groceries list"])
def test_goal_and_list_asks_read_the_goals_table_not_note_text(client, goals, said):
    """L-chat-339: a noun naming a goal or list goes to that store."""
    text = _ask(client, said, use_tools=False)["text"]
    assert ("Finish Tessellate" in text) or ("Milk" in text), text
