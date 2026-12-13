"""12z learnability (UI_MODERNISATION, INBOX 749), measure 4: the Guide answers
the twenty tasks of a first week, each with a topic that tells how, first.

Measured 2026-12-05 before the keywords here: 12 of 20 first-time right;
"how do I write my first note" matched nothing, "import my notes from another
app" led with MCP links, "attach a picture to a note" with chat controls. Where
two topics both answer (the theme lives under Appearance, a model under its
downloads), either counts.
"""

from __future__ import annotations

import pytest

from tessellate.ai import help_chat

FIRST_WEEK = [
    ("how do I write my first note", {"capture"}),
    ("how do I find a note I wrote last week", {"search", "timeline"}),
    ("how do I tag a note", {"tags-categories"}),
    ("how do I ask a question about my notes", {"ask-chat"}),
    ("how do I set a reminder", {"reminders"}),
    ("how do I start a new document", {"documents"}),
    ("how do I make a whiteboard", {"whiteboard"}),
    ("how do I make a mind map", {"mind-maps"}),
    ("how do I attach a picture to a note", {"attachments", "files-images"}),
    ("how do I import my notes from another app", {"import-apps", "import-export"}),
    ("how do I back up my notes", {"import-export"}),
    ("how do I delete a note and get it back", {"undo-bin"}),
    ("how do I change the theme to dark", {"themes", "appearance"}),
    ("how do I download a model", {"models", "model-downloads"}),
    ("how do I see how my notes connect", {"graph"}),
    ("how do I keep a note private", {"security", "private-spaces"}),
    ("how do I pin a note to the top", {"favourites"}),
    ("what keyboard shortcuts are there", {"shortcuts"}),
    ("how do I lock the app", {"security", "lock"}),
    ("how do I take the tour again", {"tour"}),
]


@pytest.mark.parametrize(("question", "answers"), FIRST_WEEK)
def test_the_guide_answers_a_first_week_task_first_time(question, answers):
    topics = help_chat._matching_topics(question)
    assert topics, f"nothing matched {question!r}"
    assert topics[0]["id"] in answers, (question, [t["id"] for t in topics[:3]])


def test_twenty_tasks_are_measured():
    assert len(FIRST_WEEK) == 20 and len({q for q, _ in FIRST_WEEK}) == 20
