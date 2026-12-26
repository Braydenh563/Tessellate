"""Source text: the list of modules that register a step is read from the source, so a new one cannot be left out.

Every after-grant step is registered by the time the app answers: with its routes included lazily, one registered
by a route module's import was not there for an unlock in the first moments, and was skipped for that run."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"


def test_a_lazy_start_has_every_after_grant_step_before_any_request(tmp_path):
    registering = sorted(
        ".".join(path.relative_to(SRC).with_suffix("").parts)
        for path in (SRC / "tessellate").rglob("*.py")
        if "granted_hooks.append(" in path.read_text(encoding="utf-8")
    )
    assert "tessellate.entry.private_once" in registering, "each step is registered by the module that owns it"
    code = (
        "from tessellate.api import app; app.create_app(lazy_routes=True)\n"
        "from tessellate.core import vault\n"
        "print('HOOKS', ' '.join(sorted({h.__module__ for h in vault.granted_hooks})))\n"
    )
    env = {**os.environ, "PYTHONPATH": str(SRC), "TESSELLATE_DATA_DIR": str(tmp_path), "TESSELLATE_NO_AUTO_INSTALL": "1"}
    env.pop("PYTEST_CURRENT_TEST", None)
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=90, check=True)
    line = next(row for row in out.stdout.splitlines() if row.startswith("HOOKS"))
    assert sorted(line.split()[1:]) == registering
