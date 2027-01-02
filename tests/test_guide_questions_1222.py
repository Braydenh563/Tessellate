"""The Guide answers the question asked (audit 1222 b1, c1, a1): each of these
was answered with another subject, or not at all, or with a claim the app
does not keep."""

from __future__ import annotations

import pytest

from tessellate.ai import guide_lead, guide_table, help_chat

_BY_ID = {t["id"]: t for t in help_chat.HELP_TOPICS}

#: The question, the topic that answers it, words its answer must hold.
ASKED = [
    ("how do I turn off the AI?", "models", "no single switch"),
    ("how do I turn off AI completely?", "models", "no single switch"),
    ("how do I stop it sending anything to the internet?", "privacy", "Offline lock"),
    ("how do I lock a note?", "private-note", "Make private"),
    ("how do I set up a PIN?", "security", "Set up a PIN"),
    ("can other people see my notes?", "privacy", "Nobody else"),
    ("does web search send my notes?", "websearch", "never your notes"),
    ("how do I uninstall?", "delete-data", "Export full backup"),
    ("how do I delete my account?", "delete-data", "no account"),
    ("make the text bigger", "accessibility", "Text size"),
    ("how do I make text bigger", "accessibility", "Text size"),
    ("how do I add a table?", "markdown", "pick Table"),
    ("merge two notes", "merge-duplicate", "Near-duplicate notes"),
    ("how do I merge notes", "merge-duplicate", "Near-duplicate notes"),
    ("combine notes", "merge-duplicate", "Near-duplicate notes"),
    ("how do I duplicate a note", "merge-duplicate", "Duplicate"),
    ("export to PDF", "documents", "PDF"),
    ("what are the keyboard shortcuts?", "shortcuts", "Press ?"),
    ("keyboard shortcuts", "shortcuts", "Press ?"),
    ("rename a category", "manage-categories", "Rename"),
    ("delete a category", "manage-categories", "Delete"),
    ("delete a chat", "chat-list", "deletes"),
    ("how do I delete a chat", "chat-list", "deletes"),
    ("old versions of a note", "note-history", "earlier version"),
    ("cancel a download", "model-downloads", "Cancel download"),
    ("what is Needle?", "needle", "does not write replies"),
    ("what is the Needle extra", "needle", "does not write replies"),
    ("what is Plan?", "plan-mode", "needs a model"),
    ("how do I select many notes", "notes-controls", "Select ticks"),
    ("how do I draw", "quick-sketch", "Quick sketch"),
    ("how do I change the language", "app-language", "English only"),
    ("how do I use markdown", "markdown", "heading"),
    ("how do I turn off automatic filing", "filing-settings", "no switch that turns filing off"),
    ("how do I turn off notifications", "notifications", "Mute notifications"),
    ("how do I encrypt everything", "encryption", "no switch that encrypts every note"),
    ("what does keep in chat do", "pinned-chat-context", "every chat"),
    ("how do I turn on search by meaning", "search-index", "Download search by meaning"),
    ("how do I export one note as markdown", "share-note", "Download .md"),
    #: Exports now ask before writing private notes (33db570654), so the warning is in those words.
    ("how do I make a note private", "private-note", "An export says how many private notes"),
]


@pytest.mark.parametrize(("question", "topic", "words"), ASKED, ids=[a[0] for a in ASKED])
def test_the_answer_is_about_the_question(question, topic, words):
    assert [t["id"] for t in help_chat.topics_for(question)][:1] == [topic]
    said = help_chat.offline_answer(question)["content"]
    assert words.lower() in said.lower(), said
    assert "outside the app" not in said


@pytest.mark.parametrize("row", guide_table.ROWS, ids=[r.topic for r in guide_table.ROWS])
def test_every_row_quotes_its_topic(row):
    """A row's sentences are the topic's own, so an edited topic cannot leave
    a row answering with nothing."""
    sentences = guide_lead.help_sentences(_BY_ID[row.topic]["body"])
    for start in row.starts:
        assert guide_table._said(sentences, start), (row.topic, start)  # noqa: SLF001


@pytest.mark.parametrize("question", [
    "make the text bigger on the board", "how do I add a table to a board", "how do I turn off single-key shortcuts",
    "how do I merge tags", "how do I change the spelling language", "what did I plan for the kitchen",
])
def test_a_near_question_is_left_to_its_own_topic(question):
    assert guide_table.row(question) is None


@pytest.mark.parametrize("question", ["what is on Friday?", "what's on tomorrow", "what do I have on today"])
def test_a_day_s_plans_are_read_as_the_notebooks(question):
    #: Handed to Chat with a chip until L-general-3110: the Guide's box answers it itself now (`api/onebox.py`).
    assert guide_lead.asks_notes(question)


def test_nothing_said_claims_what_the_app_does_not_do():
    bodies = " ".join(t["body"] for t in help_chat.HELP_TOPICS)
    assert "exports and Atlas until you open it again" not in bodies
    assert "unless you explicitly turn on web search" not in bodies
    #: Chat answers from the notes with no model.
    assert "Everything except Chat" not in bodies
    assert "Everything except Chat" not in help_chat.offline_answer("does chat work without a model")["content"]


def test_merging_is_not_offered_as_a_button_that_is_not_there():
    from tessellate.ai import act_registry

    assert "use Merge" not in (act_registry.app_verb_line("merge these notes") or "")


def test_whether_it_works_without_a_model_is_answered_yes():
    """"Does chat work without a model" was answered "No." before saying that it does (audit 1222 A1)."""
    for asked in ("does chat work without a model", "will it still work without a model?"):
        assert help_chat.offline_answer(asked)["content"].startswith("Yes."), asked
    assert help_chat.offline_answer("do I need a model?")["content"].startswith("No.")
