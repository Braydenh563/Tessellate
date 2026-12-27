"""Source text: a card's height needs a browser, so the shipped settle runs in node over measured numbers.

A tester: a four-item list hid its last item behind "Show more", a button taller than the line it hid.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_one_line_over_the_clamp_is_shown_and_more_than_that_is_not():
    block = re.search(r"^const noteClampFit = new ResizeObserver\(.*?^\}\);", app_js_text(), re.S | re.M)
    assert block
    script = f"""
const got = [];
let settle;
globalThis.ResizeObserver = class {{ constructor(fn) {{ settle = fn; }} unobserve() {{}} observe() {{}} }};
globalThis.getComputedStyle = () => ({{ lineHeight: "22.08px" }});
const card = (name, clientHeight, scrollHeight, wholeWords = 0) => ({{ target: {{
  clientHeight, scrollHeight, wholeWords, isConnected: true,
  classList: {{ contains: () => true }}, unclip: () => got.push(name), fillWhole: () => got.push(name + " read"),
}} }});
{block.group(0)}
settle([card("title and four items", 88, 110), card("two lines over", 88, 132), card("a row's one line", 22, 44), card("cut preview", 88, 110, 900)]);
console.log(JSON.stringify(got));
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60)
    assert json.loads(run.stdout) == ["title and four items"]
