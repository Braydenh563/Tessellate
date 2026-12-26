"""INBOX 1323: "Grounded in" as a source list, and no raw front matter.

The owner's screenshot showed chip 1 as "--- type: Meeting date: ...": a
note's front matter printed as its title. `flattenNoteMarkdown` feeds every
note-label chip, so the strip lives there.
"""

from pathlib import Path
from tests._app_js import with_pieces
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def test_note_labels_skip_front_matter():
    text = with_pieces("chat-attach.js")
    body = text[text.index("function flattenNoteMarkdown(md) {"):][:400]
    assert "stripFrontmatter(md)" in body


def test_grounding_is_a_source_list_in_the_reply_kit_css():
    lazy = (CSS / "reply-kit-lazy.css").read_text(encoding="utf-8")
    for rule in (".answer-grounding-label {", ".answer-grounding-thumbs {", "button.answer-grounding-thumb {"):
        assert rule in lazy, rule
    boot = (CSS / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    assert ".answer-grounding-thumbs {" not in boot, "the thumbnails' rules moved, not copied"


def test_grounded_in_is_one_native_fold_shared_by_ask_and_chat():
    #: The fold became one list of sources, drawn by one renderer for Ask and Chat (L-chat-8500), which still
    #: loads the reply kit's sheet for a source's thumbnails.
    src = with_pieces("capture-ask.js")
    assert "Kit.answerSources(target" in src[src.index("function renderAnswerGrounding(") :]
    assert 'ensureModule("replyKit")' in frontend_text("answer-sources.js")


def test_chat_text_renders_empty_links_task_boxes_and_action_rows():
    # 2026-10-19 (INBOX 1345): "[](#/notes/85)" printed its brackets, "[ ]" in
    # prose stayed text, and "Open your notes" was underlined prose.
    lists = frontend_text("notes-list.js")
    assert r"\[([^\]\n]{0,200})\]\(" in lists and r"\[([^\]]{0,200})\]\(" in lists
    assert "!linkText.trim() ||" in lists
    assert "function appendPlainText(" in lists
    nav = frontend_text("navigation.js")
    assert 'row.className = "row"' in nav and 'button.className = "ghost small"' in nav
