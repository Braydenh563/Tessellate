""""Remind me" wrote raw Markdown into the reminder, "# Sourdough logLoaf 6" (audit 1222 B1, L-general-7352)."""

from __future__ import annotations

from tests import _js_run


def test_the_reminder_from_an_answer_is_in_plain_words():
    """Runs the chat's one-press reminder with the app's own namer and reads what it sends."""
    source = "\n".join((
        _js_run.function("chat-attach.js", "noteNamePlain"),
        _js_run.function("chat-keep.js", "reminderFromChatAnswer"),
    ))
    stands = """
    const sent = [];
    const stripFrontmatter = (t) => t, notePreviewText = (t) => t, clipText = (t) => t;
    const flattenNoteMarkdown = (t) => t.replace(/\\*\\*/g, "").replace(/\\[([^\\]]*)\\]\\([^)]*\\)/g, "$1");
    const presetDate = () => new Date(0), toast = () => {}, voiceLine = () => "", updateReminderBadge = () => {};
    const switchTab = async () => {}, loadReminders = () => {};
    const apiJson = async (url, o) => { sent.push(JSON.parse(o.body)); return { id: 1 }; };
    """
    said = _js_run.run(source, stands, 'await reminderFromChatAnswer("# Sourdough log\\n**Loaf 6** was dense."); return sent[0].text;')
    assert said == "Follow up: Sourdough log"


def test_the_reminder_from_a_note_is_named_the_same_way():
    """The card's and the map popup's Remind me fill the box inside long surface functions: their lines are read."""
    js = _js_run.JS
    assert "`Follow up: ${noteNamePlain(entry.content, 40)}`" in (js / "entry-card.js").read_text(encoding="utf-8")
    assert "`Follow up: ${noteNamePlain(entry.content, 60)}`" in (js / "graph-popup-more.js").read_text(encoding="utf-8")
