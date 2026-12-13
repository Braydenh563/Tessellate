"""The persona picker is not a model control any more.

2026-10-25 the owner made it one: with no model a persona was a prompt nobody
read, so the picker was disabled with the reason as its tooltip. 2026-12-07
the owner asked that the composer speak in any persona without a model, and it
does: a composed answer opens and closes in the persona's voice
(`tests/test_persona_composer_1207.py`). So the gate's stated intent moved
(2026-12-13, the persona and length pill): the persona stays live with no
model and the pill's menu says what it changes without one."""

from __future__ import annotations

import re

from tests._app_js import index_html_text, with_pieces

INDEX = index_html_text()
CHAT = with_pieces("chat.js")


def test_the_persona_picker_is_not_gated_on_a_model():
    tag = re.search(r'<select id="persona-select"[^>]*>', INDEX).group(0)
    assert "data-needs-model=" not in tag


def test_the_persona_title_is_its_description_not_a_saved_reason():
    assert "select.dataset.enabledTitle" not in CHAT
    assert "select.title = describe(active);" in CHAT


def test_the_help_says_what_a_persona_does_with_no_model():
    from tessellate.ai import help_chat

    text = " ".join(str(t.get("body", "")) for t in help_chat.HELP_TOPICS if t.get("id") == "notebook-questions")
    assert "persona" in text.lower() and "no model" in text.lower()
