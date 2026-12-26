"""Source text: the token order is a CSS declaration no running page can be asked for, so the first three tests read it; the last two measure the live page.

Sheets and toasts stack in the order the layer tokens promise (L-ui-modernisation-385 and 386).

Two audit reports said the order was wrong: a theme toast raised from Settings showing only after the sheet closed,
and the collapsed sidebar's peek (z 100 lowered to the panel layer, 42, in L-ui-modernisation-266) never measured
against open sheets. Measured at 1440 with a real pointer: the toast is the topmost thing at its own centre over
Settings, and Settings and the palette cover the peek while the peek covers the page with nothing open. The static
half pins the token order so a later literal cannot invert it. Skipped without node and a browser.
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

from tests._css_paths import CSS_DIR
from tests._layers import layer_tokens, resolve_z
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]


def _z(selector_start: str, css_file: str) -> int:
    text = (CSS_DIR / css_file).read_text(encoding="utf-8")
    body = text[text.index(selector_start):]
    return resolve_z(None, re.search(r"z-index:\s*([^;]+);", body).group(1))


def test_layer_tokens_put_panels_under_sheets_under_menus() -> None:
    tokens = {k: resolve_z(None, f"var({k})") for k in layer_tokens()}
    assert tokens["--layer-dock"] < tokens["--layer-bar"] < tokens["--layer-panel"] < tokens["--layer-sheet"] < tokens["--layer-over-modal"] < tokens["--layer-menu"]


def test_the_toast_box_is_over_every_sheet_and_dialog() -> None:
    toast = _z("#toast-box {", "01-forms-settings.css")
    assert toast > resolve_z(None, "var(--layer-over-modal)") + 2 and toast == resolve_z(None, "calc(var(--layer-menu) + 2)")


def test_the_sidebar_peek_is_a_panel_over_the_bars_and_under_sheets() -> None:
    peek = _z(".layout-sidebar-collapsed>.sidebar-collapsed:hover", "07-whiteboard-misc.css")
    assert resolve_z(None, "var(--layer-bar)") < peek < resolve_z(None, "var(--layer-sheet)")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    if not shutil.which("node"):
        pytest.skip("needs node")
    data = tmp_path_factory.mktemp("stack-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=log, stderr=log, cwd=ROOT)
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("the server did not come up")
        node_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data), "W": "1440"}
        node_env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        node_env["NODE_PATH"] = os.pathsep.join(filter(None, [node_env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        run = browser_run(["node", str(ROOT / "tests" / "_sheet_stacking_live.js")], capture_output=True, text=True, env=node_env, timeout=180)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, run.stderr[-2000:]
        return json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=20)


def test_a_toast_raised_over_settings_is_topmost(live: dict) -> None:
    assert live["toastOverSettings"] is True, live


def test_sheets_cover_the_peek_and_the_peek_covers_the_page(live: dict) -> None:
    assert live["peekAlone"] == ["peek", "peek"] and live["peekWidth"] > 48, live
    assert live["overSettings"] == ["settings-modal"] * 2, live
    assert live["overPalette"] == ["palette-overlay"] * 2, live
