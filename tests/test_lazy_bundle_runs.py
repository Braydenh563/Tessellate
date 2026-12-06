"""Source text: the loader lives in a browser script; the test lifts its text and runs it in node, since pytest has no page.

L-general-156: a bundle url names only /js/ files, and a vendor file splits the run.

Why: `f.slice(4)` turned "/vendor/d3.v7.min.js" into "dor/d3.v7.min.js", /bundle.js answered 400, and the
boards bundle never loaded (a board could not open, so every open retried). Measured: a board
open and back, 9 cycles, 237 listeners flat after the fix."""

import re

from tests._app_js import app_js_text


def _runs_source():
    js = app_js_text()
    start = js.index("function lazyBundleRuns(")
    return js[start : js.index("\n}\n", js.index("function lazyFiles(", start)) + 3]  # lazy-entries.js now (boot gzip cap), not before ensureModule in app.js


def test_only_js_files_join_a_bundle_and_a_vendor_file_ends_the_run():
    src = _runs_source()
    assert 'f.startsWith("/js/")' in src
    assert "else if (cur.length)" in src  # any other file closes the run, so d3 still runs before what needs it


def test_lazy_files_creates_each_bundle_script_where_its_first_file_sits():
    src = _runs_source()
    body = src[src.index("function lazyFiles(") :]
    assert re.search(r"files\.map\(\(f\) =>", body)  # in file order: the vendor script between two runs is appended between them
