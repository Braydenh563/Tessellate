"""Source text: read only to be run, never matched. The way on from an empty search names a feature with its icon.

Seen by the blind test of L-ui-modernisation-8505: the button read "list-bullets Open Note types", the icon's own name.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import all_js_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def test_an_offered_feature_keeps_its_icon_an_icon():
    js = all_js_text()
    code = "".join(re.search(rf"(?ms)^(?:async )?function {name}\(.*?^}}", js).group(0) + "\n" for name in ("richPickerSplitLabel", "finderFeatureOffer"))
    run = """
globalThis.ensureModule = async () => {};
(async () => { const said = []; for (const label of ["ph:list-bullets Note types", "Bin"]) { globalThis.paletteNearestCommand = () => ({ label }); said.push((await finderFeatureOffer("x")).label); }
console.log(JSON.stringify(said)); })();
"""
    out = json.loads(subprocess.run(["node", "-"], input=code + run, capture_output=True, text=True, check=True, encoding="utf-8").stdout)
    assert out == ["ph:list-bullets Open Note types", "ph:compass Open Bin"]
