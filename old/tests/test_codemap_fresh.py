"""The code map is built, never committed.

docs/CODEMAP.md is what the orient skill sends every session and agent to first. It was a tracked file until
2026-12-22, and since every branch regenerated the whole of it, it conflicted in 546 of 617 merges in three days. It is
now ignored by git and built by the session hook (scripts/orient.sh), by scripts/gate.sh, and by
`python scripts/codemap.py`; so it cannot be stale in a commit, and what is left to hold is that it stays out of git,
builds the same way twice, and builds fast enough to run at every session start.
"""

import importlib.util
import subprocess
from pathlib import Path

import pytest

from tests._clock import cpu_time

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "scripts" / "codemap.py"
BUDGET_SECONDS = 10.0  # 1.5 s unloaded; the lint runs beside agents


def _generator():
    spec = importlib.util.spec_from_file_location("codemap", GENERATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_map_builds_the_same_twice_inside_its_budget():
    build = _generator().build
    with cpu_time() as cpu:
        first = build(ROOT, "2026-12-22")
    elapsed = cpu.took
    assert first == build(ROOT, "2026-12-22")
    assert "| `create_app` | src/tessellate/api/app.py:" in first
    assert elapsed < BUDGET_SECONDS, (
        f"python scripts/codemap.py takes {elapsed:.2f}s, over the {BUDGET_SECONDS:.0f}s budget"
    )


def test_the_map_is_not_a_tracked_file():
    if not (ROOT / ".git").exists():
        pytest.skip("gate.sh --staged lints a checkout of the index, which is not a repository")
    tracked = subprocess.run(["git", "ls-files", "docs/CODEMAP.md"], cwd=ROOT, capture_output=True, text=True, check=True)
    assert not tracked.stdout.strip(), "docs/CODEMAP.md is a build product: git rm --cached docs/CODEMAP.md"
