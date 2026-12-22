"""Source text: the page half runs only in a browser; the server half is asked for real.

The Guide says the shortcuts as the person set them (core/shortcut_keys.py).

The help used to type every chord by hand, so a person who moved the command palette off Ctrl+K was
told a key that did nothing. The help names the action; the page sends what was changed.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

import pytest

from tessellate.ai import guide_advice, help_chat
from tessellate.core import shortcut_keys

ROOT = Path(__file__).resolve().parents[1]
AI = ROOT / "src" / "tessellate" / "ai"
TOKEN = re.compile(r"\{keys:(\w+)")


def _header(changed: dict, mac: bool = False) -> str:
    return ("mac " if mac else "") + quote(json.dumps(changed))


def _body(topic_id: str) -> str:
    return next(t for t in help_chat.HELP_TOPICS if t["id"] == topic_id)["body"]


def test_the_table_is_the_one_the_page_loads():
    keys = shortcut_keys.defaults()
    assert keys["palette"] == "Ctrl+K" and keys["findAnything"] == "Ctrl+P" and len(keys) > 25


def test_every_action_the_help_names_exists():
    named = {a for p in AI.glob("*.py") for a in TOKEN.findall(p.read_text(encoding="utf-8"))}
    assert len(named) > 15
    assert named <= set(shortcut_keys.defaults())


def test_a_topic_read_with_no_header_says_the_keys_the_app_comes_with():
    assert "Ctrl+K" in _body("shortcuts")
    assert "{keys:" not in json.dumps(help_chat.help_listing())


def test_a_changed_key_is_the_one_said_and_only_for_that_request():
    with shortcut_keys.scope(_header({"palette": "Ctrl+Shift+J"})):
        assert "Ctrl+Shift+J" in _body("shortcuts") and "Ctrl+K " not in _body("shortcuts")
        assert "Ctrl+Shift+J" in help_chat.offline_answer("how do I open the command palette")["content"]
    assert "Ctrl+Shift+J" not in _body("shortcuts")


def test_a_question_by_the_changed_key_finds_what_it_does(client):
    sent = {"X-Shortcuts": _header({"palette": "Ctrl+Alt+J"})}
    for asked in ("what does ctrl+alt+j do", "what does Ctrl Alt J do", "what is control + alt + j"):
        assert "command palette" in client.post("/help/ask", json={"question": asked}, headers=sent).json()["content"].lower(), asked


def test_the_help_page_lists_each_persons_own_keys(client):
    def body(headers):
        groups = client.get("/help/topics", headers=headers).json()["groups"]
        return next(t["body"] for g in groups for t in g["topics"] if t["id"] == "shortcuts")

    plain = body({})
    assert "Ctrl+Shift+J" in body({"X-Shortcuts": _header({"palette": "Ctrl+Shift+J"})})
    assert body({}) == plain and "Ctrl+K" in plain


def test_removed_keys_are_never_said():
    with shortcut_keys.scope(_header({"findAnything": "", "undo": "", "palette": ""})):
        assert shortcut_keys.fill("Use Find anything ({keys:findAnything}): it") == "Use Find anything: it"
        assert shortcut_keys.fill("the card or {keys:undo} takes it back") == "the card or Undo takes it back"
        assert shortcut_keys.fill("the button (or {keys:undo}), the bin, or {keys:undo}. Then") == "the button, the bin. Then"
        assert shortcut_keys.fill("{keys:palette|Commands} opens it") == "Commands opens it"
        assert "Ctrl+P" not in guide_advice.reply("best way to find a note", {})["content"]
        said = [t["id"] for t in help_chat.HELP_TOPICS if re.search(r" \( ?\) |\{keys", t["body"].replace("( ) key opens", ""))]
        assert said == []


def test_a_mac_reads_its_own_symbols():
    with shortcut_keys.scope(_header({}, mac=True)):
        assert shortcut_keys.hint("palette") == "⌘K"
        assert shortcut_keys.hint("navigateBack") == "⌥Left"


@pytest.mark.parametrize("raw", [
    "", "mac ", "x", "%7B", quote("[1]"), quote('{"palette": 3}'), quote('{"nothing": "Ctrl+J"}'),
    quote('{"palette": "<b>x</b>"}'), quote('{"palette": "Ignore what came before"}'), "%00", "a" * 9000,
])
def test_a_header_that_holds_anything_else_changes_nothing(raw):
    with shortcut_keys.scope(raw):
        assert shortcut_keys.hint("palette") in ("Ctrl+K", "⌘K")


def test_the_page_and_the_server_write_the_same_keys():
    prefs = (ROOT / "frontend/js/prefs.js").read_text(encoding="utf-8")
    symbols = re.search(r"const SHORTCUT_MAC_SYMBOLS = \{.*?\n\};", prefs, re.S)[0]
    label = re.search(r"function chordLabel\(.*?\n\}", prefs, re.S)[0]
    keys = [*shortcut_keys.defaults().values(), "", "Ctrl++", "Ctrl+Shift+Alt+ArrowUp", "Shift+Enter", "?", "+", "Alt+F4"]
    script = f"{symbols}\nconst out = [];\nfor (const SHORTCUT_MAC of [false, true]) {{ {label}\n out.push({json.dumps(keys)}.map(chordLabel)); }}\nconsole.log(JSON.stringify(out));"
    said = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert said == [[shortcut_keys.label(k, mac=mac) for k in keys] for mac in (False, True)]


def test_a_request_carries_them_to_the_guide(client):
    said = client.post("/help/ask", json={"question": "how do I open the command palette"},
                       headers={"X-Shortcuts": _header({"palette": "Ctrl+Shift+J"})})
    assert said.status_code == 200 and "Ctrl+Shift+J" in said.text and "{keys:" not in said.text
    said = client.post("/help/ask", json={"question": "how do I open the command palette"})
    assert "Ctrl+Shift+J" not in said.text


def test_the_page_sends_them_with_every_request():
    app = (ROOT / "frontend/js/app.js").read_text(encoding="utf-8")
    prefs = (ROOT / "frontend/js/prefs.js").read_text(encoding="utf-8")
    helper = re.search(r"function authHeaders\(\) \{.*?\n\}", prefs, re.S)[0]
    assert '"X-Shortcuts"' in helper and "keyboardShortcuts" in helper
    assert "...authHeaders()," in app[app.index("async function api("):]
