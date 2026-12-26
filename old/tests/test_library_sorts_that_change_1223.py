"""L-ui-modernisation-3253: the Library offers only the sorts that change what a chip shows."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = """
const options = ["recent", "oldest", "az", "biggest"].map((value) => ({ value, hidden: false }));
const select = { options, value: "recent" };
const $ = () => select;
const LIBRARY_SORT_KEY = "library-sort";
let kept = null;
const prefs = { get: (key, or) => kept ?? or };
let libraryKind = "all";
function libraryCustomCmp() {}
FUNCTIONS
const seen = (kind, stored) => {
  libraryKind = kind; kept = stored;
  librarySorted([]);
  return [options.filter((o) => !o.hidden).map((o) => o.value).join(" "), select.value];
};
console.log(JSON.stringify([seen("tag", null), seen("activity", "biggest"), seen("all", "biggest"), seen("activity", "az")]));
"""


def test_each_chip_offers_its_own() -> None:
    text = frontend_text("library-doc-types.js")
    functions = re.findall(r"^(?:function librarySorted\b.*?^\}|librarySorted\.offered = .*?^\};)", text, re.S | re.M)
    script = HARNESS.replace("FUNCTIONS", "\n".join(functions))
    ran = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert ran.returncode == 0, ran.stderr
    assert json.loads(ran.stdout) == [
        ["az biggest", "biggest"],
        ["recent oldest az", "recent"],
        ["recent oldest az biggest", "biggest"],
        ["recent oldest az", "az"],
    ]
