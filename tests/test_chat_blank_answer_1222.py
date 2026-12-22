"""A saved question with no answer says so when its chat is opened again (chat hunt, 2026-12-22).

A reload or a model error before the first word leaves a saved turn with nothing in it: the chat showed an empty card.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_empty_saved_answer_has_words():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = (JS_DIR / "chat-list.js").read_text(encoding="utf-8")
    rule = re.search(r"^replaySavedAssistantMessage\.ended = (function .*?^\});", js, re.S | re.M).group(1)
    script = f"""const document = {{ createElement: () => ({{}}) }};
const said = (message) => {{ const out = []; ({rule})(message, {{ append: (el) => out.push(el.textContent) }}); return out.join(); }};
console.log(JSON.stringify([said({{ content: "" }}), said({{ content: "", stopped: true }}), said({{ content: "Hi" }}), said({{ content: "", tools: [1] }}), said({{ content: "", acts: [1] }}), said({{ content: "", chart: {{}} }}), said({{ content: "", steps: [1] }})]));"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == ["This question got no answer. Regenerate asks it again.", "Stopped before an answer.", "", "", "", "", "Stopped before an answer."]
