"""Source text: the press needs a browser and a model, so the page's own pieces run under node and the wiring is read.

Regenerate never repeats a write an earlier answer made (ledger L-chat-807, harness audit H-01).

After "Allow always for this chat" the second `create_note` of a regenerated answer ran with no card and made a duplicate:
a card pressed through `tool-consent.js` never marked its answer as one that wrote, so Regenerate did not ask first.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

CONSENT = (JS_DIR / "tool-consent.js").read_text(encoding="utf-8")
BLOCK = CONSENT.split("// TOOL-ALWAYS-BEGIN", 1)[1].split("// TOOL-ALWAYS-END", 1)[0]
CHAT_EDIT = (JS_DIR / "chat-edit.js").read_text(encoding="utf-8")
RERUN = "async function confirmRerun" + CHAT_EDIT.split("async function confirmRerun", 1)[1].split("\n}\n", 1)[0] + "\n}\n"


def _node(script: str) -> object:
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_a_pressed_card_marks_its_answer_as_one_that_wrote() -> None:
    script = BLOCK + """
const answer = { dataset: {} };
const card = { closest: (sel) => (sel === ".msg" ? answer : null) };
toolConsentMarkWrote(card);
toolConsentMarkWrote({ closest: () => null });
process.stdout.write(JSON.stringify(answer.dataset));
"""
    assert _node(script) == {"wrote": "1"}


def test_regenerate_asks_before_re_running_an_answer_whose_card_was_pressed() -> None:
    script = (
        RERUN
        + """
let asked = 0;
const confirmDialog = async () => { asked += 1; return false; };
(async () => {
  const wrote = await confirmRerun({ dataset: { wrote: "1" } });
  const plain = await confirmRerun({ dataset: {} });
  process.stdout.write(JSON.stringify({ wrote, plain, asked }));
})();
"""
    )
    assert _node(script) == {"wrote": False, "plain": True, "asked": 1}


def test_every_press_marks_the_answer_whether_by_hand_or_by_allow_always() -> None:
    press = CONSENT.split("const allow = async (always) => {", 1)[1].split("\n    };\n", 1)[0]
    assert re.search(r'settle\(card, event, "done"\);\s*toolConsentMarkWrote\(card\);', press)
    # the auto press is the same function, not a second path
    assert CONSENT.count("return allow(true);") == 1
