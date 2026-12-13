"""Source text: the wiring and the CSS rule are read as text; `answerLead` itself runs under node, and the 6px gap was measured in the app.

An answer card has no empty band above its first line (L-chat-657).

Measured at 950px with the no-model composer: the settled gap from the persona
header to the first line is 6px (the card's own padding) and the answer's body
carries no stray text node. Two ways to an empty band were reproducible in the
render path, and are closed here: text that opens with a blank line plus a
zero-width character drew an empty first `<p>` (23px plus a 0.5rem margin), and
an answer block with nothing in it kept its 13px of padding.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "02-chat-graph.css"


def _lead(*texts: str) -> list[str]:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    src = (JS / "capture-ask.js").read_text(encoding="utf-8")
    start = src.index("function answerLead(")
    fn = src[start : src.index("function holdPictureTokens(", start)]
    script = fn + f"\nconsole.log(JSON.stringify({json.dumps(list(texts))}.map(answerLead)));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def test_leading_blank_lines_and_invisible_characters_go():
    got = _lead("\n\nHello", "​\n\nHello", "﻿\n  \nHello", "​Hello", "  \n\n- a\n- b")
    assert got == ["Hello", "Hello", "Hello", "Hello", "- a\n- b"]


def test_nothing_but_blank_is_empty_and_a_first_line_indent_stays():
    assert _lead("", "\n\n", "​ \n​") == ["", "", ""]
    assert _lead("    code first", "\n    code", "Hello\n\nWorld", None) == ["    code first", "    code", "Hello\n\nWorld", ""]


def test_every_answer_render_goes_through_it():
    agent = (JS / "chat-turn-agent.js").read_text(encoding="utf-8")
    assert not re.search(r"renderMarkdown\((node|step)\.body, (step\.(text|raw)|markdown)\)", agent)
    assert agent.count("answerLead(") == 3
    assert "answerLead(version.text)" in (JS / "chat-turn.js").read_text(encoding="utf-8")
    assert "latest = answerLead(text);" in (JS / "capture-ask.js").read_text(encoding="utf-8")


def test_an_empty_answer_block_takes_no_room_but_the_streaming_one_keeps_its_caret():
    css = CSS.read_text(encoding="utf-8")
    assert re.search(r"\.msg\.assistant \.bubble-answer:empty:not\(\.is-streaming\)\s*\{\s*display: none;", css)
