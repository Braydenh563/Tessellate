"""The first run's welcome covers nothing: its parts are in the dashboard's first-steps card.

A blind tester, 2026-12-26: the welcome sheet stood over the page, so the first press on New note did nothing, and it
asked for the name the card under it asked for too. The turn is run here in node with the page faked round it."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SRC = frontend_text("onboarding.js")


def fn(name: str) -> str:
    head = f"async function {name}() {{"
    return head + SRC.split(head, 1)[1].split("\n}\n", 1)[0] + "\n}\n"


def turn(steps_on_screen: bool) -> dict:
    script = f"""
      const said = [], listeners = {{}};
      const card = {{ getClientRects: () => [1] }};
      const window = {{ offerRecoveryKey: {{ pending: {{ password: "p", visited: false }} }} }};
      const document = {{ querySelector: () => ({json.dumps(steps_on_screen)} ? card : null),
        addEventListener: (name, go) => {{ listeners[name] = go; }} }};
      const $ = () => ({{ classList: {{ contains: () => false }} }});
      let now = 0; Date.now = () => now;
      const timers = [];
      const setTimeout = (go, ms) => (ms > 1000 ? timers.push(ms) : setImmediate(() => {{ now += ms; go(); }}));
      const rememberWelcomed = () => said.push("remembered");
      const showOnboarding = () => {{ said.push("sheet"); listeners["onboarding-closed"]({{ detail: {{}} }}); }};
      const firstRunSurfaceOpen = () => false;
      {fn("welcomedInPlace")}
      {fn("showOnboardingTurn")}
      let over = false;
      const done = showOnboardingTurn().then(() => {{ over = true; }});
      (async () => {{
        for (let i = 0; i < 80; i += 1) await new Promise((r) => setImmediate(r));
        const held = !over;
        listeners["recovery-key-made"]?.();
        await done;
        console.log(JSON.stringify({{ said, held, visited: window.offerRecoveryKey.pending.visited, timers }}));
      }})();
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=20)
    return json.loads(out.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the turn")
def test_with_the_steps_on_screen_no_sheet_opens_and_the_key_dialog_stays_away():
    got = turn(True)
    assert got["said"] == ["remembered"]
    # The password waits for the row's button, and the recovery turn after it ends with no dialog.
    assert got["held"] is True and got["visited"] is True
    assert got["timers"] == [600000]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the turn")
def test_with_no_steps_on_screen_the_sheet_still_says_welcome():
    assert turn(False)["said"] == ["sheet"]
