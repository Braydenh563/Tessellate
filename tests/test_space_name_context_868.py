"""The space the person is in reaches the model and the composer's awareness (L-chat-868)."""

from __future__ import annotations

from tessellate.ai import composer_aware
from tessellate.core.database import Space


def test_the_space_name_is_in_the_model_context_block():
    aw = composer_aware.build(tab="Chat", space="Work")
    assert aw.space == "Work"
    assert "space: Work" in composer_aware.model_context(aw)


def test_no_space_adds_nothing_and_a_space_alone_is_not_awareness():
    assert "space" not in composer_aware.model_context(composer_aware.build(tab="Chat"))
    assert composer_aware.build(space="Work").known is False


def test_the_chat_names_the_space_it_is_in(session):
    from tessellate.api import chat_recent

    session.add(Space(id="lab868", name="Lab", icon="ph-briefcase"))
    session.commit()
    session.info["workspace_id"] = "lab868"
    assert chat_recent.space_name(session) == "Lab"
    session.info["workspace_id"] = "all"
    assert chat_recent.space_name(session) == ""
