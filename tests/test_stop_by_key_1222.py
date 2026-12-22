"""Ctrl+. and Escape stop the answer on screen, in Ask too (chat hunt, 2026-12-22).

Neither did anything in Ask, whose box is off while it answers; and Ctrl+. in Chat let the queued messages go out at
once, where the Stop button and Escape hold them.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _node(script: str) -> list:
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-400:]
    return json.loads(done.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_chord_stops_what_is_on_screen_and_holds_the_queue():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = (JS_DIR / "shortcut-run.js").read_text(encoding="utf-8")
    action = re.search(r"^    stopAI: (.*?),\n    agentMode:", js, re.S | re.M).group(1)
    got = _node(f"""const log = [], button = {{ offsetParent: null }}, $ = () => button, stopAnswer = () => log.push("ask"), chatQueue = {{ held: false }};
let chatController = {{ abort: () => log.push(`chat ${{chatQueue.held}}`) }};
const stop = {action};
stop(); button.offsetParent = 1; stop(); button.offsetParent = null; chatController = null; stop();
console.log(JSON.stringify(log));""")
    assert got == ["chat true", "ask", "ask"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_escape_stops_ask_only_while_its_stop_is_on_screen():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = (JS_DIR / "settings-wiring.js").read_text(encoding="utf-8")
    handler = re.search(r"//: \*\*Escape stops Ask's answer\*\*.*?document\.addEventListener\(\"keydown\", (.*?\n  \})\);", js, re.S)
    assert handler, "Escape does nothing in Ask"
    got = _node(f"""const log = [], button = {{ shown: true, checkVisibility: () => button.shown }}, $ = () => button, stopAnswer = () => log.push("stop"), document = {{ querySelector: () => over }};
let over = null;
const press = (key, defaultPrevented = false) => ({handler.group(1)})({{ key, defaultPrevented, preventDefault: () => log.push("taken") }});
press("a"); press("Escape", true); over = {{}}; press("Escape"); over = null; button.shown = false; press("Escape"); log.push("then"); button.shown = true; press("Escape");
console.log(JSON.stringify(log));""")
    assert got == ["then", "taken", "stop"]
