"""Source text: the grammar runs in node, but the mark is drawn into the DOM by notes-list.js, which pytest cannot run.

L-general-437: `<u>`, `<sup>` and `<sub>` draw as marks in the inline grammar; nothing else in angle brackets does.

The grammar is read from the shipped source and run in node, so the test sees the regex the app runs.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _matches(text: str, name: str = "INLINE_MD") -> list:
    source = app_js_text()
    literal = re.search(rf"const {name} =\s*(/.*?/g);", source, re.S).group(1)
    script = f"const re = {literal}; const out = []; let m; while ((m = re.exec({json.dumps(text)}))) out.push([m.groups?.htmlmark ?? null, m[m.length - 1]]); console.log(JSON.stringify(out));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.parametrize("name", ["INLINE_MD", "INLINE_MD_LEGACY"])
@pytest.mark.parametrize("tag", ["u", "sup", "sub"])
def test_balanced_pairs_are_marks(name, tag):
    assert _matches(f"a <{tag}>word</{tag}> b", name) == [[tag, "word"]]


@pytest.mark.parametrize(
    "text",
    [
        "<u>never closed",
        "<u>x</sup>",
        '<u onclick="alert(1)">x</u>',
        "<u><script>alert(1)</script></u>",
        "<script>x</script>",
        "<b>x</b>",
        "<u></u>",
    ],
)
def test_everything_else_stays_text(text):
    assert _matches(text) == []


def test_the_mark_is_built_as_an_element_of_ours():
    source = app_js_text()
    block = source.split("match.groups?.htmlmark", 1)[1][:300]
    assert "document.createElement(match.groups.htmlmark)" in block and "innerHTML" not in block
