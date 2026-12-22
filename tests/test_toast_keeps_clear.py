"""L-ui-modernisation-2864: a toast does not cover the focused field, the composer's Send or a surface's title.

`toast-place.js` (lazy) moves the toast box into free space; the band arithmetic runs in node here. Measured in the
app at 844x390, 720x450 and 390x844 on Chat: before, the notice sat over the chat's title at all three."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import script_file_text


def _top(calls: list[list]) -> list:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = f"""
const window = {{}};
const document = {{ addEventListener() {{}} }};
const addEventListener = () => {{}};
{script_file_text("toast-place.js")}
console.log(JSON.stringify({json.dumps(calls)}.map((args) => window.toastPlace.top(...args))));
"""
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


#: A toast's own box, as [left, top, right, bottom], and the things it must not touch.
TITLE, INPUT = [80, 71, 200, 115], [80, 322, 700, 366]


def test_a_toast_clear_of_everything_stays_where_the_page_put_it():
    assert _top([[[348, 235, 828, 384], [TITLE], [56, 390], 8]]) == [None]


def test_a_toast_over_the_title_moves_under_it_and_stays_clear_of_the_composer():
    assert _top([[[182, 58, 662, 207], [TITLE, INPUT], [56, 390], 8]]) == [123]


def test_a_toast_over_the_composer_moves_above_it():
    assert _top([[[182, 250, 662, 399], [INPUT], [56, 390], 8]]) == [165]


def test_no_free_band_leaves_it_to_stepping_aside():
    assert _top([[[182, 58, 662, 320], [TITLE, INPUT], [56, 390], 8]]) == [None]


def test_something_beside_the_toast_is_not_in_its_way():
    assert _top([[[348, 58, 828, 207], [TITLE], [56, 390], 8]]) == [None]


def test_the_page_toast_box_asks_for_it():
    assert 'lazyScript?.("/js/toast-place.js")' in script_file_text("status.js")
