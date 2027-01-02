"""L-chat-349: the Guide's first topic for 99 in-app questions, ratcheted.

Without a model the Guide answers from its first topic, so a question whose first
topic is another control's (a chat pin answered with note starring) is a wrong
answer. Each row is a question and the topic ids that may lead it. The controls
the audit found unanswered (composer, plan mode, confirm, stop) are rows.
"""

from __future__ import annotations

import re

import pytest

from tessellate.ai import help_chat

LEADS = [
    ("how do I pin a chat", "chat-list"),
    ("how do I rename a chat", "chat-list"),
    ("how do I search my old chats", "chat-list"),
    ("how do I fork a conversation", "chat-controls"),
    ("how do I regenerate an answer", "chat-controls"),
    ("what does Evidence show", "why-this-answer|chat-controls"),
    ("what is Ask", "ask-chat"),
    ("what is agent mode", "ask-chat"),
    ("how do I stop an answer", "chat-controls"),
    ("how do I stop the AI mid answer", "chat-controls"),
    ("how do I compress a long chat", "chat-controls"),
    ("how do I attach a note to a chat", "chat-controls"),
    ("what is plan mode", "chat-controls|plan-mode"),
    ("how do I plan first before an answer", "chat-controls"),
    ("how do I use the composer", "ask-chat"),
    ("what is the composer", "ask-chat"),
    ("what does the composer do without a model", "ask-chat"),
    ("how do I confirm an action", "chat-acts"),
    ("what does Confirm do on a card", "chat-acts"),
    ("why does Atlas ask me to confirm", "chat-acts"),
    ("how do I undo an action Atlas did", "chat-acts"),
    ("how do I rename the gym note from chat", "chat-acts|ask-chat"),
    ("what can I say in chat to change things", "chat-acts|ask-chat"),
    ("what is the desk companion", "companion"),
    ("how do I move the companion", "companion"),
    ("how do I turn off the companion", "companion"),
    ("how do I make the companion quiet", "companion-remarks"),
    ("how do I open a cited note", "answers-from-notes"),
    ("what are the source cards under an answer", "answers-from-notes"),
    ("why was this note used in the answer", "why-this-answer"),
    ("how do I see why Atlas answered that", "why-this-answer"),
    ("how do I delete a message", "chat-controls"),
    ("how do I delete a chat", "chat-list"),
    ("where is the web panel", "websearch"),
    ("how do I turn on web search", "websearch"),
    ("what is search by meaning", "search-index"),
    ("how do I search by meaning", "search-index"),
    ("how do I change the theme", "themes|appearance"),
    ("how do I switch to dark mode", "themes|appearance"),
    ("how do I back up my notes", "import-export"),
    ("how do I export my notes", "import-export"),
    ("how do I restore a deleted note", "undo-bin"),
    ("how do I empty the bin", "undo-bin"),
    ("how do I make a reminder", "reminders"),
    ("how do I set a recurring reminder", "reminders"),
    ("how do I open the graph", "graph"),
    ("how do I filter the graph", "graph-controls|graph"),
    ("how do I make a mind map", "mind-maps"),
    ("how do I draw on the whiteboard", "whiteboard"),
    ("how do I dictate a note", "voice"),
    ("how do I record a meeting", "meetings"),
    ("how do I lock the app", "lock|security"),
    ("how do I change my password", "change-password"),
    ("how do I tag a note", "tags-categories"),
    ("how do I make a document", "documents"),
    ("how do I check spelling", "spelling-check"),
    ("how do I change the model", "chat-model-picker|models"),
    ("how do I download a model", "model-downloads"),
    ("how do I use a skill", "skills"),
    ("how do I make a skill", "skills"),
    ("how do I make a goal", "goals-lists"),
    ("how do I use a template", "templates"),
    ("how do I start a private chat", "chat-private"),
    ("how do I make a private note", "private-spaces|security"),
    ("how do I use the command palette", "command-palette"),
    ("what are the keyboard shortcuts", "shortcuts"),
    ("how do I use quick add", "quick-add"),
    ("how do I clip a web page", "web-clipper-bookmark"),
    ("how do I scan a picture with OCR", "ocr-workspace|files-images"),
    ("how do I translate a note", "translate"),
    ("how do I set a timer", "timer"),
    ("how do I use the calculator", "calculator"),
    ("how do I see my statistics", "statistics"),
    ("how do I change the persona", "personas"),
    ("how do I install the app", "install-app"),
    ("how do I update the app", "updates"),
    ("how do I see the logs", "logs"),
    ("how do I reset settings", "settings-reset|settings-overview"),
    ("how do I use it on my phone", "phone"),
    ("how do I fix a slow app", "performance"),
    ("how do I use the margin reader", "margin-reader"),
    ("how do I get the tour again", "tour"),
    ("how do I link two notes", "links"),
    ("how do I find a note", "search|find-anything"),
    ("how do I search with operators", "search"),
    ("how do I see my timeline", "timeline"),
    ("how do I share a note", "share-note"),
    ("how do I tidy my notes", "tidy"),
    ("how do I file notes automatically", "filing|tags-categories"),
    ("how do I use categories", "tags-categories"),
    ("how do I favourite a note", "favourites|act-pin"),
    ("how do I archive a note", "archive"),
    ("how do I add a sticky note to the board", "sticky-notes|whiteboard"),
    ("how do I export a board to PDF", "board-pdf|documents"),
    ("how do I make a diagram", "make-a-diagram"),
    ("how do I run code", "code-run"),
    ("how do I use vim keys", "vim-keys"),
    ("how do I see what the AI learned", "learned"),
    ("how do I change the answer style", "answer-style"),
    ("how do I use Atlas to write", "write-with-atlas"),
    ("how do I see background tasks", "background-tasks"),
    ("how do I ask a follow up", "follow-up-trail"),
    ("how do I rename Atlas", "nicknames|personas"),
    ("how do I change the thinking words", "personas"),
    ("does it work offline", "privacy"),
    ("how do I add a file to a note", "attachments"),
    ("how do I sort my notes", "notes-list"),
    ("how do I change the context window", "chat-context|context-window"),
]


def test_the_set_is_a_hundred_questions():
    assert len(LEADS) >= 95


@pytest.mark.parametrize(("question", "leads"), LEADS)
def test_the_first_topic_answers_the_question(question, leads):
    topics = help_chat.topics_for(question)
    assert topics and topics[0]["id"] in leads.split("|"), (question, topics[0]["id"] if topics else None)


def test_every_opening_names_a_sentence_its_topic_still_has():
    """A reworded sentence left "how do I search by tag" opening on what search is, with nothing said (2026-12-26)."""
    from tessellate.ai import guide_lead, help_topics_core

    by_id = {t["id"]: t for t in help_topics_core.HELP_TOPICS}
    lost = [
        (topic_id, starts)
        for _, topic_id, starts in guide_lead._OPENINGS
        if topic_id not in by_id or (starts and not any(re.match(starts, s) for s in guide_lead._sentences(by_id[topic_id])))
    ]
    assert lost == []
