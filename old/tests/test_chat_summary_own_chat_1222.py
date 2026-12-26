"""Compress: the summary to review belongs to the chat it was made from (chat hunt, 2026-12-22).

Press Compress, open another chat before it is written: the review opened over the second chat, took the caret out of
the box, and "Use this" would have sent the first chat's summary as the second one's history. A review already open
stayed open the same way.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

PARTS = ("compressChatContext", "showCompressReview", "renderCompressionState")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_summary_is_reviewed_only_over_its_own_chat():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = "\n".join((JS_DIR / name).read_text(encoding="utf-8") for name in ("chat.js", "chat-late.js"))
    code = "\n".join(re.search(rf"^(?:async )?function {name}\(.*?^\}}", js, re.S | re.M).group(0) for name in PARTS)
    script = f"""const KEEP_RECENT_TURNS = 2, els = {{}}, setBusy = () => {{}}, compressSizeText = String, setLabel = () => {{}}, voiceLine = () => "", toastAction = () => {{}}, toast = () => {{}};
const $ = (id) => els[id] ??= {{ dataset: {{}}, focus() {{ this.focused = true; }}, off: new Set(id === "chat-compress-panel" ? ["hidden"] : []), get classList() {{ return {{ add: (c) => this.off.add(c), remove: (c) => this.off.delete(c), contains: (c) => this.off.has(c), toggle: (c, on) => on ? this.off.add(c) : this.off.delete(c) }}; }} }};
let chatSummary = null, chatConv = {{ turns: [1, 2, 3, 4, 5] }}, answer;
const apiJson = () => new Promise((done) => answer = () => done({{ summary: "s", chars_before: 9, chars_after: 1 }}));
{code}
const shown = () => !$("chat-compress-panel").off.has("hidden"), leave = () => {{ chatConv = {{ turns: [1, 2, 3, 4, 5] }}; renderCompressionState(); }};
(async () => {{ const seen = [];
  let run = compressChatContext(); answer(); await run; seen.push(shown()); renderCompressionState(); seen.push(shown());
  leave(); seen.push(shown());
  run = compressChatContext(); leave(); $("chat-compress-text").focused = false; answer(); await run; seen.push(shown(), $("chat-compress-text").focused);
  console.log(JSON.stringify(seen)); }})();"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-400:]
    assert json.loads(done.stdout) == [True, True, False, False, False]
