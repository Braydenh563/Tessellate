"""The microbes use the whole page, and a wake never crosses it (the owner, 2026-12-25: they "congregate around the
middle", and "when they go off one side of the screen and come on another, a line is drawn across the screen").
The style's own file is run in node; an even share of the middle sixth of the page is 17 in a hundred."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import joined_file

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def test_they_spread_out_and_no_wake_crosses_the_page() -> None:
    script = [shutil.which("node"), str(Path(__file__).with_name("_microbes_spread.js")), joined_file("bg-art.js")]
    run = subprocess.run(script, capture_output=True, text=True, timeout=120, check=False)
    assert run.returncode == 0, run.stderr
    for page in json.loads(run.stdout):
        assert page["middle"] < 0.28, page
        assert page["longest"] < 60, page
