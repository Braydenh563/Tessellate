"""Source text: the page's wiring runs in a browser, driven by hand; the answers are asserted by behaviour.

What a new person was told wrongly: goal links in Chat (L-general-4691), renaming a task and tagging many
notes in the Guide (L-general-4693, 4694), menus that outlive their view (4690), "dark" in settings search (4696)."""

from __future__ import annotations

import re

from tessellate.ai import composer_goals, help_chat
from tessellate.ai.composer_study import Ctx
from tessellate.api import chat_named_links
from tessellate.repo import goals as goals_repo
from tests._app_js import frontend_text
from tests._clock import pin_clock
from tests.test_composer_goals import NOW


def test_a_goal_named_in_an_answer_is_a_link_outside_the_bold(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    made = goals_repo.create(session, "Run 100 km")
    shopping = goals_repo.create(session, "Shopping", kind="list", items=[{"text": "Milk"}])
    session.commit()
    from tessellate.api import chat_extra

    goals = chat_extra._goals(session)  # noqa: SLF001
    for question, goal in (("what are my goals?", made), ("what is on my Shopping list?", shopping)):
        said = composer_goals.answer(Ctx(question=question, notes=[], now=NOW, goals=goals)).text
        assert f"[**{goal.title}**](#/notes/goals/{goal.id})" in said, said
        assert "**[" not in chat_named_links.link_names(session, said)


def _guide(question: str) -> str:
    return help_chat.offline_answer(question)["content"]


def test_the_guide_renames_a_task_where_tasks_are():
    said = _guide("how do I rename a task?")
    assert "click its title" in said and "gym note" not in said, said


def test_the_guide_says_select_then_tags_for_many_notes():
    said = _guide("how do I add a tag to many notes?")
    assert "Select" in said and "press Tags" in said, said


def test_a_view_change_closes_every_menu():
    assert "closeActionMenus()" in frontend_text("navigation.js").split("function recordTabVisit(")[1][:900]
    assert "closeActionMenus()" in frontend_text("router.js").split('addEventListener("popstate"')[1][:200]


def test_dark_finds_the_mode_switch_first():
    """L-general-4696: the Mode switch carries the word people type for it."""
    html = (__import__("pathlib").Path(__file__).parents[1] / "frontend/surfaces/settings.html").read_text(encoding="utf-8")
    assert re.search(r'class="setting-label" data-synonyms="dark light theme night">\s*<span class="setting-hint-row"><span>Mode<', html)
