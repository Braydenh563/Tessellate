"""Source text: the nudge and the reply kit are page JS that only a browser runs whole.

An ask that only reads is not offered Agent mode as if it would change something (L-chat-11950), and a tag's link is
a link the reply kit opens (`#/notes?tag=x` matched no route, so the link went nowhere)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SOURCE = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "chat-nudge.js").read_text(encoding="utf-8")
RULES = SOURCE[SOURCE.index("const AGENT_INTENT_RE"):SOURCE.index("// The skill whose name")]
CASES = {
    "which note did I link to the gym one": False,
    "what did I add to my notes this week": False,
    "did i delete the router note": False,
    "show me the notes I tagged": False,
    "find the duplicate notes and delete them": True,
    "delete the router note": True,
    "can you tag my notes": True,
}


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_only_a_request_for_change_is_offered_the_agent():
    script = f"{RULES}\nconsole.log(JSON.stringify({json.dumps(list(CASES))}.map(looksLikeAnAgentRequest)));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert dict(zip(CASES, json.loads(out), strict=True)) == CASES


def test_a_tags_link_opens_the_notes_with_that_tag():
    kit = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "reply-kit.js").read_text(encoding="utf-8")
    assert """'a[href^="#/notes?tag="]'""" in kit and "filterNotesByTag(decodeURIComponent(" in kit
