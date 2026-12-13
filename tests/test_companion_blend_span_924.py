"""The hand-over's length grows with how far a part turns or travels back (L-world-class-924).

A hang by one hand cut short by a facepalm turned the body back 18 degrees in the 480ms
ease, and a hop cut short at its top by a hang dropped it 14px: in the large view (2.2x)
that was 5.3px a frame at the body (atlas669-clicks.js acts-float-f; 2.3px after, limit 3).
The span helpers run in node on the computed-style strings a browser gives."""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

AVATARS = frontend_text("avatars.js")


def _span(cases):
    m = re.search(r"const deg = \(v\) => \{.*?\n\s*const span = \(style, moved\) => \{.*?\n\s*\};\n", AVATARS, re.S)
    assert m, "the span helpers moved"
    src = "const ms = 480;\n" + m.group(0) + f"console.log(JSON.stringify({json.dumps(cases)}.map(([s, m]) => Math.round(span(s, m)))));"
    return json.loads(subprocess.run(["node", "-e", src], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the helpers")
def test_a_long_turn_or_drop_takes_longer_and_a_short_one_does_not():
    short, turn, drop, wrap, capped = _span([
        [{"rotate": "2deg"}, {"rotate": "0deg"}],
        [{"transform": "matrix(1, 0, 0, 1, 0, 0)"}, {"transform": "matrix(0.951, 0.309, -0.309, 0.951, 0, 0)"}],
        [{"translate": "none"}, {"translate": "0px -14px"}],
        [{"rotate": "179deg"}, {"rotate": "-179deg"}],
        [{"rotate": "0deg"}, {"rotate": "90deg"}],
    ])
    assert short == 480 and wrap == 480  # 2 degrees, and 179 to -179 the short way round
    assert turn == 1440  # 18 degrees: three times 480
    assert drop == 960  # 14px: twice
    assert capped == 1440
