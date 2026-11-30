"""L-world-class-894: the art loop moved inside bg-art.js's wrapped scope, so scratchpad/ui-sweeps/bgartcost.js read
no `bgArtInstance` and reported every canvas style as 'no canvas loop'. The page lends the running instance to the
sweep through a read-only hook it opts into, and nothing in the app sets that flag.

Reads source text because: the hook lives in a browser page and the sweep is a Node script, neither of which pytest runs."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = (ROOT / "frontend" / "js" / "bg-art.js").read_text(encoding="utf-8")
SWEEP = (ROOT / "scratchpad" / "ui-sweeps" / "bgartcost.js").read_text(encoding="utf-8")


def test_the_art_lends_its_instance_only_behind_the_probe_flag():
    assert 'if (window.__bgArtProbe === true) Object.defineProperty(window, "__bgArtInstance", { get: () => bgArtInstance });' in ART
    app = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend" / "js").glob("*.js"))
    assert app.count("__bgArtProbe ===") == 1 and not re.search(r"__bgArtProbe\s*=[^=]", app), "nothing in the app sets the flag"


def test_the_sweep_sets_the_flag_and_reads_the_hook():
    assert "window.__bgArtProbe = true" in SWEEP
    assert "typeof bgArtInstance" not in SWEEP
    assert SWEEP.count("window.__bgArtInstance") >= 2
