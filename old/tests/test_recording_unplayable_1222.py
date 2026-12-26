"""Play on a recording whose file cannot be played says so (hunt 2026-12-22).

An imported file the browser cannot decode, or one gone from disk, left Play
doing nothing at all: `audio.play()` was refused and nobody read the refusal.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

FILES = ("meetings-recordings.js", "meetings-recordings-more.js")
SOURCE = {name: (JS_DIR / name).read_text(encoding="utf-8") for name in FILES}


def test_no_recording_is_played_without_reading_the_refusal():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    for name, source in SOURCE.items():
        assert not re.search(r"^\s*audio\.play\(\);", source, re.M), name


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_refused_play_is_said_once_and_a_pause_mid_load_is_not():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    source = SOURCE["meetings-recordings.js"]
    start = source.index("  recordingReady.play = ")
    script = (
        "const said = [], toast = (words, bad) => said.push([words, bad]); const recordingReady = () => {};\n"
        + source[start : source.index("\n  };\n", start) + 6]
        + """
const audio = (name) => ({ recordingReady: 1, play: () => Promise.reject(Object.assign(new Error("raw"), { name })) });
(async () => {
  const broken = audio("NotSupportedError"), paused = audio("AbortError");
  await recordingReady.play(broken); await recordingReady.play(paused);
  await recordingReady.play({ play: () => Promise.resolve() });
  console.log(JSON.stringify([said, broken.recordingReady ?? null, paused.recordingReady]));
})();"""
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    said, retry, kept = json.loads(done.stdout)
    assert len(said) == 1 and said[0][1] == "info" and "raw" not in said[0][0]
    assert retry is None and kept == 1
