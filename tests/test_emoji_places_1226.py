"""Source text: the last check reads the files for a cut no page run would reach; the rest is run in node.

A place the server counts in a note lands on the same letter in the page (the owner, 2026-12-26: "random ? emojis").

Python counts an emoji as one character and JavaScript as two, so a passage ending in one was marked only up to its
first half, and both halves were drawn as "�".
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
NOTE = "Left the oven on 😔 again.\nThe bread 🍞🍞 was fine 😔"


def _fn(file: str, name: str) -> str:
    text = (JS / file).read_text(encoding="utf-8")
    return re.search(rf"^( *)(?:async )?function {name}\(.*?^\1}}", text, re.M | re.S).group(0)


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    shared = _fn("chat-attach.js", "textPlace") + "\n"
    return json.loads(subprocess.run([node, "-e", shared + script], capture_output=True, text=True, timeout=30, check=True).stdout)


@pytest.mark.parametrize("words", ["Left the oven on 😔", "😔 again", "The bread 🍞", "🍞 was fine 😔", "again."])
def test_a_place_in_the_note_is_the_same_letters_in_the_page(words):
    start = NOTE.index(words)
    asked = f"const t = {json.dumps(NOTE)}; console.log(JSON.stringify(t.slice(textPlace(t, {start}), textPlace(t, {start + len(words)}))));"
    assert _run(asked) == words


def test_a_place_past_the_end_stays_past_it():
    assert _run(f"const t = {json.dumps(NOTE)}; console.log(textPlace(t, {len(NOTE) + 5}) > t.length);") is True


def test_the_source_card_draws_whole_emojis():
    """The passage and the words around it, whichever side the 160 characters of context fall on."""
    text = "😔" * 200 + "It rained. " + "😔" * 200
    start = text.index("It rained.")
    parts = "const plainText = (t) => t.replace(/\\s+/g, ' ').trim();" + "".join(
        _fn("citation-peek.js", n) + "\n" for n in ("citationTitleEnd", "wholeCut", "citationPeekText")
    )
    for context in (160, 161):
        drawn = _run(
            f"const CITATION_PEEK_CONTEXT = {context};{parts}"
            f"const r = citationPeekText({json.dumps(text)}, {start}, {start + 10});"
            "console.log(JSON.stringify([r.passage, r.before + r.after].map((x) => [x, x.isWellFormed()])));"
        )
        assert drawn[0] == ["It rained.", True]
        assert drawn[1][1] is True


def test_no_file_cuts_a_note_at_the_servers_place_as_it_came():
    for file in ("answer-cite.js", "answer-sources.js", "ask-compose.js", "documents-backlinks.js", "citation-peek.js"):
        text = (JS / file).read_text(encoding="utf-8")
        assert not re.search(r"\.slice\((?:0, )?(?:g|source|row)\.(?:start|end)\b", text), file
        assert "textPlace(" in text, file
