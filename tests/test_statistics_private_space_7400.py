"""A private space that is open but not the one asked from is neither counted nor named by Statistics, as by Chat
(L-chat-7400): its goal left the goals answer with no facts to open, and its names on the cards."""

from __future__ import annotations

import pytest

from tessellate.core import spacelock
from tessellate.core.database import Category, Entry, Goal, GoalItem, Space

SECRET = "quokka"
READS = ("/statistics/widgets", "/statistics/items?thing=tasks_open", "/statistics/items?thing=goals_open")


def _asked(client, space: str) -> list[str]:
    headers = {"X-Workspace-ID": space} if space else {}
    said = [client.get(url, headers=headers).text for url in READS]
    questions = ("how many goals", "list my goals", "list my categories", "list my open tasks")
    return said + [client.post("/statistics/ask", json={"question": q}, headers=headers).text for q in questions]


@pytest.fixture
def held(client, session, unlocked_vault):
    client.headers["X-Auth-Token"] = "open"
    spacelock.open_for("open")
    session.add_all([Space(id="hid", name="Clinic", is_private=True), Goal(title="Run a mile"), Entry(content="Shopping\n- [ ] milk")])
    session.commit()
    return session


@pytest.mark.parametrize("space", ["", "all"])
def test_outside_it_nothing_of_it_is_counted_or_named(client, held, space):
    before = _asked(client, space)
    goal, category = Goal(title=f"{SECRET} goal", workspace_id="hid"), Category(name=f"{SECRET}cat", workspace_id="hid")
    held.add_all([goal, category])
    held.flush()
    held.add_all([GoalItem(goal_id=goal.id, text=f"{SECRET} step"), Entry(content=f"{SECRET}\n- [ ] {SECRET} box", workspace_id="hid", category_id=category.id)])
    held.commit()
    after = _asked(client, space)
    assert SECRET not in str(after)
    assert after[3:] == before[3:]  # the same figures and the same things to open
    assert SECRET in str(_asked(client, "hid")), "inside its own space its words are read"
