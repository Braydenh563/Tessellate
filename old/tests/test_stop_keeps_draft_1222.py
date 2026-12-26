"""Source text: the stage runs in node, cut out of the page's script, since no Python drives a Stop.

Stop before the model's first word keeps the answer from the notes already on screen, and that answer is drawn
through the answer renderer (audit 2026-12-22 a1 harness, fake transport)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _stop(first_word: bool) -> dict:
    """`stage.fail` on an AbortError over a turn whose draft is on screen."""
    source = (JS / "chat-turn-after.js").read_text()
    keep = re.search(r"  function keepDraft\(t\) \{.*?\n  \}\n", source, re.S).group(0)
    fail = re.search(r"    fail\(t, error\) \{.*?\n    \},\n", source, re.S).group(0)
    script = f"""
let drawn = null;
const chatQueue = {{ leaving: false }};
const renderAnswerGrounding = (...args) => {{ drawn = args; }};
{keep}
const stage = {{ {fail} }};
const said = {json.dumps(["Peak"] if first_word else [])};
const t = {{
  status: {{}}, viewing: () => true, question: "q", groundingHolder: {{}}, previewNext: ["next?"],
  bubble: {{ querySelectorAll: () => [] }}, meta: {{ answered_by: "m", raw_results: [{{ id: 1 }}] }},
  timeline: {{ hasAnswer: () => said.length > 0, answer: (d) => said.push(d) }},
  draft: {{ isConnected: true, remove() {{ this.gone = true; }} }},
  draftEvent: {{ text: "Peak week is **68 km**.", grounding: [{{ note_id: 1 }}], support: {{ ratio: 1 }} }},
}};
stage.fail(t, {{ name: "AbortError" }});
console.log(JSON.stringify({{ said: said.join(""), composed: Boolean(t.meta.composed), by: t.meta.answered_by,
  rows: t.groundingSentences || null, support: t.groundingSupport || null, stopped: t.stopped, drawn: Boolean(drawn) }}));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the page's own function")
def test_stop_before_the_first_word_keeps_the_answer_from_the_notes():
    got = _stop(first_word=False)
    assert got["stopped"] and got["said"] == "Peak week is **68 km**."
    assert got["composed"] and got["by"] is None, "bylined as the notes' answer, not the model's"
    assert got["rows"] == [{"note_id": 1}] and got["support"] == {"ratio": 1} and got["drawn"]


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the page's own function")
def test_stop_after_the_first_word_leaves_the_models_answer():
    got = _stop(first_word=True)
    assert got["said"] == "Peak" and not got["composed"] and got["by"] == "m"


def test_the_draft_is_drawn_as_an_answer():
    source = (JS / "chat-turn-stream.js").read_text()
    drawn = source[source.index("onPreview: (event)"):source.index("onWebSources: (event)")]
    assert "renderMarkdown(t.draft, event.text)" in drawn and "textContent = event.text" not in drawn
