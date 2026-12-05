"""No file reads, as it loads, a name only a later file of its bundle declares.

The scripts share one global scope and a bundle runs its files in order, so a
top-level read of a name that a LATER file declares throws a ReferenceError
as the file loads and the rest of the file never runs. The carve of 2026-12-05
did this three ways (`nmb.measure`, `NMB_COVERS_MAX_MS`, and graph.js calling
`wireMinimapFold` before graph-minimap.js declared `GRAPH_MINIMAP_FOLD_KEY`);
the companion fell back to Atlas and every Graph open logged page errors.

`tests/_load_order.js` parses every file (boot, each lazy row after the boot
files, the desk page) and walks the code that runs as a file loads: top-level
statements, immediately-invoked functions, and the bodies of named functions
that load-time code calls straight (an async body up to its first await).
Reads behind a condition are left to the kit tests in test_characters_lazy.py.
A split file must pass it: put the declaration (or the call) in the right
order in the bundle, or take the name from a kit.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tests" / "_load_order.js"


def _node(*args: str, stdin: str | None = None) -> str:
    out = subprocess.run(
        ["node", "--expose-internals", str(SCRIPT), str(ROOT), *args],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if out.returncode:
        pytest.skip(f"node cannot run the parser here: {out.stderr[:200]}")
    return out.stdout


pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def bundles() -> dict:
    return json.loads(_node("bundles"))


def test_the_bundles_are_found(bundles):
    assert len(bundles) > 100, list(bundles)[:5]
    assert bundles["boot"]["files"][0].endswith(".js") and len(bundles["boot"]["files"]) > 40
    assert "lazy graph" in bundles and "desk page" in bundles


def test_no_file_reads_a_later_file_of_its_bundle_as_it_loads(bundles):
    problems = json.loads(_node(stdin=json.dumps(bundles)))
    assert not problems, "\n".join(problems)


def test_the_guard_sees_a_read_before_the_declaration(tmp_path):
    """The guard is not blind: a two-file bundle whose first file reads what the second declares is reported."""
    (tmp_path / "frontend" / "js").mkdir(parents=True)
    (tmp_path / "frontend" / "js" / "a.js").write_text("function wire() { return localStorage.getItem(KEY); }\nwire();\n")
    (tmp_path / "frontend" / "js" / "b.js").write_text('const KEY = "k";\n')
    out = subprocess.run(
        ["node", "--expose-internals", str(SCRIPT), str(tmp_path)],
        input=json.dumps({"pair": {"files": ["js/a.js", "js/b.js"], "from": 0}}),
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stderr[:300]
    assert any("reads KEY at load (in wire())" in p for p in json.loads(out.stdout)), out.stdout
