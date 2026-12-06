"""scripts/carve_js.js splits a long closure into sibling parts and keeps its result (L-whiteboard-78)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ACORN = Path("/opt/node-tools/node_modules/acorn")

pytestmark = pytest.mark.skipif(not shutil.which("node") or not ACORN.exists(), reason="needs node and acorn")

SRC = "function big() {\n  const a = 1;\n  let n = 0;\n" + "".join(f"  n += {i} + a;\n" for i in range(300)) + "  return n;\n}\nconsole.log(big());\n"


def _run(path: Path) -> str:
    return subprocess.run(["node", str(path)], capture_output=True, text=True, check=True).stdout


def test_carved_closure_keeps_its_result(tmp_path):
    f = tmp_path / "f.js"
    f.write_text(SRC)
    before = _run(f)
    subprocess.run(["node", str(ROOT / "scripts/carve_js.js"), str(f), "big", "100", "--write"], check=True, capture_output=True)
    after = f.read_text()
    assert "bigPart2" in after and _run(f) == before
