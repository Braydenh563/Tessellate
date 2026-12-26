"""Source text: the recorder's constructor is lifted from meetings.js and run in node, since Playwright's Firefox is not in CI.

The recording's type is named before it starts (LEDGER L-world-class-991). Firefox 155 leaves `recorder.mimeType` empty
until it has started and then writes Ogg, so the object was made as "audio/webm" and every slice was refused with 415:
measured in a meeting recorded in Firefox, 0 bytes kept of 25 s. Asking the recorder for a type it names makes what is
announced what is written, in every engine.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from tests._app_js import app_js_text

JS = app_js_text()


def _made(supported: list[str]) -> str:
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    start = JS.index("const MEETING_TYPES")
    block = JS[start : JS.index("\n}\n", start) + 3]
    script = (
        "const supported = JSON.parse(process.argv[1]);\n"
        "class MediaRecorder { constructor(stream, options) { this.mimeType = options?.mimeType || ''; }\n"
        "  static isTypeSupported(type) { return supported.includes(type); } }\n"
        + block
        + "process.stdout.write(meetingNewRecorder({}).mimeType);"
    )
    out = subprocess.run([node, "-e", script, json.dumps(supported)], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_the_recorder_names_its_type_before_it_starts():
    assert _made(["audio/webm;codecs=opus", "audio/ogg;codecs=opus"]) == "audio/webm;codecs=opus"
    assert _made(["audio/ogg;codecs=opus"]) == "audio/ogg;codecs=opus"
    assert _made(["audio/mp4"]) == "audio/mp4"
    assert _made([]) == "", "an engine that names none of them records its own"
    assert "new MediaRecorder(meetingStream)" not in JS, "the meeting recorder is made with a named type"


def test_a_browser_without_a_recorder_is_told_so_before_the_microphone_opens():
    """Measured in WebKit 26.6 as Playwright builds it: no MediaRecorder, and both record buttons threw a ReferenceError."""
    for start in ("async function toggleMeetingRecording()", "async function toggleDictation(", "async function testMicrophone("):
        body = JS[JS.index(start) :]
        guard = body.find('typeof MediaRecorder === "undefined"')
        assert -1 < guard < body.index("getUserMedia"), start
