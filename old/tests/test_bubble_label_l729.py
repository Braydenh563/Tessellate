"""Source text: the bubble label and the Why trail name are built in page JS that needs a rendered chat, so the test pins the words that choose them.

L729 (owner, 2026-11-12), amended by L-chat-278 (owner, 2026-12-05): the answer bubble's label is Composer, from
your notes with no model and Atlas, <model> with one; the Why trail says the same name. The 2026-11-12 name was
"Atlas's assistant"; the owner reported it still read that way on a composed answer and asked for the composer's
own name, so these assertions moved with that intent (CHAT_PLAN decision 76 amendment)."""

from tests._app_js import frontend_text
from pathlib import Path


def test_chat_and_ask_labels_name_atlas():
    js = frontend_text("reply-kit.js") + frontend_text("ask-compose.js")
    assert "Composer, from your notes" in js and "Atlas's assistant, from your notes" not in js
    assert "`Atlas, ${shortModelName(model)}`" in js and "`Atlas, ${shortModelName(meta.answered_by)}`" in js
    assert '"From your notes", "Answered from your notes with no model' not in js


def test_why_trail_uses_the_same_name():
    from tessellate.ai import why

    source = Path(why.__file__).read_text(encoding="utf-8")
    assert "The composer wrote it from your notes" in source and "Atlas's assistant wrote it" not in source
