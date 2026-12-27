"""Source text: the heading is set in the page, so the shipped count runs in node over a fake bar.

A tester: "Items in the bin" stood over an empty bin. With nothing in it the heading is the view's name.
"""

import json
import shutil
import subprocess

import pytest

from pathlib import Path


def _function(js: str, head: str) -> str:
    at = js.index(head)
    return js[at : js.index("\n}\n", at) + 3]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_empty_bin_is_headed_bin():
    source = Path(__file__).resolve().parents[1] / "frontend" / "js" / "library-doc-types.js"
    count = _function(source.read_text(encoding="utf-8"), "function libraryDockCount(")
    script = f"""
let libraryKind = "archived";
const LIBRARY_KINDS = [{{ key: "archived", label: "Bin", one: "item in the bin", many: "items in the bin" }}];
const titles = [];
const nounCount = {{ dock: (dock, n, one, many, of) =>
  titles.push(n < of ? `${{n}} of ${{of}} ${{many}}` : n ? `${{n}} ${{n === 1 ? one : many}}` : many[0].toUpperCase() + many.slice(1)) }};
{count}
// The bin is not in the index, so a search there counts the cards it left: nothing is found past them.
const renderLibrary = {{ found: () => 0 }};
libraryDockCount.of = (key, from = counts) => from;
let counts = 0;
libraryDockCount(0, ""); libraryDockCount(0, "milk");
counts = 2; libraryDockCount(2, ""); libraryDockCount(0, "milk");
console.log(JSON.stringify(titles));
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60)
    assert json.loads(run.stdout) == ["Bin", "Bin", "2 items in the bin", "0 of 2 items in the bin"]
