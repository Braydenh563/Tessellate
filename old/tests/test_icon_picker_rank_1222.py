"""Source text: the ranking function is lifted and run in node; the picker itself needs a DOM.

Audit b2: "fire" then Enter in the emoji picker put in a firefighter, while ":fir" offered the flame."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = (Path(__file__).resolve().parents[1] / "frontend/js/icon-picker.js").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_exact_name_leads_then_the_shortest_that_starts_with_it():
    start = SRC.index("iconPickerState.rank = ")
    rank = SRC[start : SRC.index("\n  };\n", start) + 5]
    names = ["firefighter", "bonfire", "fire extinguisher", "fire"]
    script = (
        "const iconPickerState = {};\n" + rank
        + f"console.log(JSON.stringify(iconPickerState.rank({json.dumps([{'name': n} for n in names])}, 'fire').map((c) => c.name)));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    assert json.loads(out) == ["fire", "firefighter", "fire extinguisher", "bonfire"]
    assert "iconPickerState.rank(found, q)" in SRC
