"""Source text: what is laid out but unseen needs a browser; the functions run in node on stand-ins, and one call is pinned.

A closed Settings window kept the back to top arrow away.

It closes to `visibility: hidden`, so its 400 buttons still have boxes: every scroll measured them all (10 ms at 4x CPU),
and at 390 and 1024 px wide one of them lay where the arrow goes, so for five minutes after a visit it never came.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_buttons_nobody_can_see_do_not_hold_the_arrow() -> None:
    source = app_js_text()
    start = source.index("function formPrimaryButtons(")
    code = (
        """
const FORM_PRIMARY_BUTTON = "button";
const scope = (name, boxed, seen) => ({
  getClientRects: () => (boxed ? [1] : []),
  checkVisibility: (o) => boxed && (seen || !(o?.visibilityProperty || o?.checkVisibilityCSS)),
  querySelectorAll: () => [name],
});
const parts = { capture: scope("capture", true, true), ask: scope("ask", false, false) };
const $ = (id) => parts[id];
const FORM_PRIMARY_SCOPE_IDS = ["capture", "ask", "gone"];
const FORM_PRIMARY_SCOPE_CLASSES = [[scope("closed-settings", true, false), scope("open-dialog", true, true)]];
"""
        + source[start : source.index("\n}\n", start) + 3]
        + "console.log(JSON.stringify(formPrimaryButtons()));"
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == ["capture", "open-dialog"]
