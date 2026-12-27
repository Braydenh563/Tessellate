"""L-general-587 (owner, 2026-12-14): the first-run carry-over page ("Opening your notebook.") was unstyled white.

Measured in a browser: the page links the splash's sheet, so it fills the window with the splash's ground (one flat hue since 2026-12-22, a gradient before) and the app's type.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from tests._browsers import browser_run

from tessellate.core.opening import RECIPE

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def test_the_carry_over_page_wears_the_splash_style(tmp_path) -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(tmp_path)}
    log = (tmp_path / "server.log").open("w")
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)],
        env=env, stdout=log, stderr=log, cwd=ROOT,
    )
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("the server did not come up")
        node_env = {**env, "BASE": f"http://127.0.0.1:{port}", "PLAYWRIGHT_BROWSERS_PATH": env.get("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")}
        node_env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        run = browser_run(["node", str(ROOT / "tests" / "_origin_bridge_styled.js")], capture_output=True, text=True, env=node_env, timeout=120)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        out = json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)
    assert out["position"] == "fixed" and out["height"] == out["vh"], out
    assert out["page"].strip() and out["ground"].startswith("oklch("), out
    # The opening's own ground, read from its recipe: neutral on purpose since 2026-12-22, with a trace of the hue.
    lightness, chroma = (float(v) for v in re.findall(r"[\d.]+", out["ground"])[:2])
    assert (lightness, chroma) == RECIPE["light"]["ground"], f"not the opening's ground: {out}"
    assert "system-ui" in out["font"], out
