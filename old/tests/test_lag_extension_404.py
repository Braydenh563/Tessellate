"""Source text: the lag row is written in a browser (PerformanceObserver entries from a real extension cannot run in pytest), so the test reads lag-watch.js. L-ui-modernisation-404: the lag log names a browser extension, and "after the handlers" is not "paint".

The owner's DevTools trace (2026-12-08) put an extension's `handlePointerOver` (30 to 50 ms a hover), an ad blocker's
`run` (52 to 68 ms a click) and a 227 ms MajorGC in the span after an input's handlers, which the log called paint
(`paint_ms`, "wait/run/paint"). Static, like the other lag tests: the span is named for what it is, and a script from an
extension's origin is named as one in both the input row and the frame rows.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "frontend" / "js" / "lag-watch.js").read_text(encoding="utf-8")
NODE = shutil.which("node")


def test_the_span_after_the_handlers_is_not_called_paint() -> None:
    assert "paint_ms" not in SRC and "wait/run/paint" not in SRC
    assert "after_ms:" in SRC and "wait/run/after the handlers" in SRC
    for path in (ROOT / "src" / "tessellate").rglob("*.py"):
        assert "paint_ms" not in path.read_text(encoding="utf-8"), f"{path} still reads paint_ms"


def test_every_extension_scheme_is_matched() -> None:
    pattern = re.search(r"const LAG_EXT = (/.*/);", SRC)
    assert pattern, "LAG_EXT is gone"
    for scheme in ("chrome-extension", "moz-extension", "safari-web-extension"):
        assert scheme.replace("-extension", "") in pattern.group(1) or scheme in pattern.group(1)


def test_frame_rows_name_an_extension_script_as_one() -> None:
    cause = SRC.split("function lagScriptCause(", 1)[1].split("\n  }\n", 1)[0]
    assert "lagIsExtension(s.sourceURL)" in cause
    assert "a browser extension" in cause
    assert cause.index("lagIsExtension") < cause.index("lagFile(s.sourceURL)"), "the app's file is named before the check"


def test_an_input_row_adds_the_extension_time_from_overlapping_frames() -> None:
    body = SRC.split("function lagInput(", 1)[1].split("\n  }\n", 1)[0]
    assert "lagInputExtension(e.processingEnd" in body
    helper = SRC.split("function lagInputExtension(", 1)[1].split("\n  }\n", 1)[0]
    assert 'getEntriesByType?.("long-animation-frame")' in helper and "lagIsExtension(s.sourceURL)" in helper


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_the_matcher_and_the_cause_run() -> None:
    ext = re.search(r"  const LAG_EXT = .*?\n  function lagIsExtension\(url\) \{.*?\n  \}\n", SRC, re.S).group(0)
    script = f"""
{ext}
const urls = ["chrome-extension://abc/content.js", "moz-extension://x/a.js", "safari-web-extension://y/b.js", "https://app/js/a.js", "", null];
console.log(JSON.stringify(urls.map(lagIsExtension)));
"""
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "[true,true,true,false,false,false]"
