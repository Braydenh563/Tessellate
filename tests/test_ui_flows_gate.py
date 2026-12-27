"""Source text: the gate is a step in a workflow, which only GitHub runs, so its script is read from the file and run here.

UI flows runs for a push that touches a flow, not for every push of a pull request (L-general-11800)."""
import os
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = yaml.safe_load((Path(__file__).resolve().parents[1] / ".github/workflows/ui-sweeps.yml").read_text(encoding="utf-8"))
SCRIPT = WORKFLOW["jobs"]["changes"]["steps"][0]["run"]


@pytest.mark.skipif(os.name == "nt", reason="a bash step that only runs on Linux")
@pytest.mark.parametrize(("action", "files", "status", "expected"), [
    ("synchronize", "src/tessellate/api/app.py\nscratchpad/ui-sweeps/gaps.js", 0, "false"),
    ("synchronize", "src/a.py\nscratchpad/ui-sweeps/deepflows-seed.js", 0, "true"),
    ("synchronize", ".github/workflows/ui-sweeps.yml", 0, "true"),
    ("synchronize", "", 1, "true"),
    ("opened", "src/a.py", 0, "true"),
    ("", "", 0, "true"),
])
def test_the_gate_reads_the_push(tmp_path, action, files, status, expected):
    gh = tmp_path / "gh"
    gh.write_text(f"#!/bin/sh\nprintf '%s\\n' '{files}'\nexit {status}\n")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    out = tmp_path / "out"
    env = os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}", "ACTION": action, "BEFORE": "a", "AFTER": "b",
                        "GITHUB_REPOSITORY": "o/r", "GITHUB_OUTPUT": str(out)}
    subprocess.run(["bash", "-eo", "pipefail", "-c", SCRIPT], env=env, check=True)
    assert out.read_text().strip() == f"run={expected}"


def test_the_flows_wait_for_the_gate_and_keep_their_own_queue():
    flows = WORKFLOW["jobs"]["flows"]
    assert flows["needs"] == "changes" and "concurrency" in flows and "concurrency" not in WORKFLOW
