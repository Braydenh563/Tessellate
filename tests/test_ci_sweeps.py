"""Source text: CI configuration and repo files only act on a CI runner; their words are the contract this checks.

The stable ui sweeps run in CI (L-general-20).

These read the workflow and the list because the job itself runs only on
GitHub's runner: what can be checked here is that the job calls the script,
the script reads the list, and every listed sweep exists and is one the gate
also runs.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SWEEPS = ROOT / "scratchpad" / "ui-sweeps"


def _stable() -> list[str]:
    lines = (SWEEPS / "stable.txt").read_text(encoding="utf-8").splitlines()
    return [line.split()[0] for line in lines if line.strip() and not line.startswith("#")]


def test_every_stable_sweep_exists_and_is_one_the_gate_runs() -> None:
    """A name on the list that is not a file would fail CI for the wrong reason."""
    gate = (ROOT / "scripts" / "gate.sh").read_text(encoding="utf-8")
    names = _stable()
    assert len(names) >= 20, names
    assert len(names) == len(set(names)), names
    for name in names:
        assert (SWEEPS / f"{name}.js").is_file(), name
        assert re.search(rf"\b{re.escape(name)}\b", gate), f"{name} is not in gate.sh's sweep list"


def test_the_ci_job_runs_the_script_and_the_script_runs_the_list() -> None:
    """The workflow is the only place the job is defined; this pins its wiring."""
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    job = ci[ci.index("\n  ui-sweeps:"):]
    assert "bash scripts/ci_sweeps.sh" in job
    assert "npx playwright install --with-deps chromium" in job
    script = (ROOT / "scripts" / "ci_sweeps.sh").read_text(encoding="utf-8")
    assert "scratchpad/ui-sweeps/stable.txt" in script
    assert "timeout 300 node" in script  # one stuck sweep cannot eat the job


def _plan(*args: str, env: dict | None = None) -> list[list[str]]:
    import subprocess

    done = subprocess.run(
        ["bash", "scripts/ci_sweeps.sh", "--plan", *args], cwd=ROOT, capture_output=True, text=True, timeout=30,
        env={**os.environ, **(env or {})},
    )
    assert done.returncode == 0, done.stderr
    return [line.split() for line in done.stdout.splitlines() if line.strip()]


def _seconds() -> dict[str, int]:
    lines = (SWEEPS / "stable.txt").read_text(encoding="utf-8").splitlines()
    return {line.split()[0]: int(line.split()[1].rstrip("s")) for line in lines if line.strip() and not line.startswith("#")}


def test_a_long_sweep_runs_as_shards_each_well_under_the_timeout() -> None:
    """errors and fontmatrix took 324s and 45 minutes whole (2026-11-21), so a
    `|` in a line's env token splits it into runs of their own, each under
    its own 300s timeout; `--plan` prints the runs without starting a server.
    The font matrix runs whole: one SHARD per CELLS_PER_SHARD cells, so every
    font, theme and width is checked in CI. deepflows too: a width x theme took
    265 to 299s whole, so each is two shards (the settings flow, the rest)."""
    runs = _plan()
    errors = [r for r in runs if r[0] == "errors"]
    assert [r[1:] for r in errors] == [["WIDTHS=1440,1024"], ["WIDTHS=820,390"]]
    matrix = (SWEEPS / "fontmatrix.js").read_text(encoding="utf-8")
    per_shard = int(re.search(r"CELLS_PER_SHARD = (\d+)", matrix).group(1))
    html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    fonts = re.findall(r'<option value="([a-z0-9-]+)"', html.split('id="font-seg"')[1].split("</select>")[0])
    cells = len(fonts) * 3  # fonts x 1440, 1024, 390; one walk reads both themes (tests/test_font_matrix.py)
    shards = [r[1:] for r in runs if r[0] == "fontmatrix"]
    assert shards == [[f"SHARD={n}"] for n in range(1, -(-cells // per_shard) + 1)]
    flows = (SWEEPS / "deepflows.js").read_text(encoding="utf-8")
    sizes = re.search(r"const \[w, th\] = \[(.*?)\]\[Math", flows).group(1)
    halves = len(sizes.split("], [")) * 2  # each width x theme: settings, the rest
    assert [r[1:] for r in runs if r[0] == "deepflows"] == [[f"SHARD={n}"] for n in range(1, halves + 1)]
    # gaps: every view at both widths is several minutes, so each run takes one share of the views; the shares are whole.
    parts = [r[1].removeprefix("SHARD=").split("/") for r in runs if r[0] == "gaps"]
    assert parts == [[str(n), str(len(parts))] for n in range(1, len(parts) + 1)]
    sharded = ("errors", "fontmatrix", "deepflows", "gaps")
    assert [r[0] for r in runs if r[0] not in sharded] == [n for n in _stable() if n not in sharded]
    for name, secs in _seconds().items():
        assert secs <= 240, name  # seconds per run


def test_the_runs_that_time_nothing_share_the_box_and_the_rest_run_alone(tmp_path: Path) -> None:
    """L-general-7501: the job was 30 minutes a slice, one sweep after another on
    a 4-core runner. Two shared runs overlap, each on its own lane's server; a
    timed one starts only when both are done; a red one is still named."""
    import shutil
    import subprocess

    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    sweeps = tmp_path / "scratchpad" / "ui-sweeps"
    sweeps.mkdir(parents=True)
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "ci_sweeps.sh", tmp_path / "scripts")
    (sweeps / "serve.sh").write_text('mkdir -p "$2" && echo "port $1" > "$2/server.log"\n', encoding="utf-8")
    (sweeps / "stable.txt").write_text("errors 9s\nfontmatrix 9s\ndocks 9s\nanimcost 9s\n", encoding="utf-8")
    stub = (
        "const fs = require('fs'); const name = require('path').basename(__filename, '.js');\n"
        "const log = (w) => fs.appendFileSync('seen', `${name} ${w} ${Date.now()} ${process.env.BASE}\\n`);\n"
        "log('start'); setTimeout(() => { log('end'); process.exit(name === 'fontmatrix' ? 1 : 0); }, 1500);\n"
    )
    for name in ("errors", "fontmatrix", "docks", "animcost"):
        (sweeps / f"{name}.js").write_text(stub, encoding="utf-8")
    # Its own ports: the script ends by killing what serves them, and at the default it killed a real run beside it.
    done = subprocess.run(["bash", "scripts/ci_sweeps.sh"], cwd=tmp_path, capture_output=True, text=True, timeout=60, env={**os.environ, "PORT": "59100"})
    assert done.returncode == 1 and "failed: fontmatrix" in done.stdout, done.stdout + done.stderr
    seen = {(a, b): (int(c), d) for a, b, c, d in (line.split() for line in (tmp_path / "seen").read_text().splitlines())}
    assert seen["errors", "start"][0] < seen["fontmatrix", "end"][0]
    assert seen["fontmatrix", "start"][0] < seen["errors", "end"][0]
    assert seen["errors", "start"][1] != seen["fontmatrix", "start"][1]
    walkers = (seen["errors", "start"][1], seen["fontmatrix", "start"][1])
    # A layout sweep overlaps them too, on a server no walker writes to.
    assert seen["docks", "start"][0] < min(seen["errors", "end"][0], seen["fontmatrix", "end"][0])
    assert seen["docks", "start"][1] not in walkers
    assert seen["animcost", "start"][0] >= max(seen[n, "end"][0] for n in ("errors", "fontmatrix", "docks"))
    # Nor on a server they wrote to: in list order they ran first, and what they left broke later sweeps.
    assert seen["animcost", "start"][1] not in (*walkers, seen["docks", "start"][1])
    # A 500 or a traceback is in the server's log, so it goes up with the sweeps' logs.
    assert len(list((tmp_path / ".sweeps").glob("server-*.log"))) == 4
    # A server that does not start (its port is taken): nothing runs against that port, and the run is named.
    (tmp_path / "seen").unlink()
    (sweeps / "serve.sh").write_text('mkdir -p "$2"; [ "$1" != 59100 ]\n', encoding="utf-8")
    done = subprocess.run(["bash", "scripts/ci_sweeps.sh"], cwd=tmp_path, capture_output=True, text=True, timeout=60, env={**os.environ, "PORT": "59100"})
    assert done.returncode == 1 and "no server" in done.stdout, done.stdout + done.stderr
    assert "127.0.0.1:59100" not in (tmp_path / "seen").read_text(encoding="utf-8")


def test_the_slices_split_the_runs_and_each_fits_the_job() -> None:
    """The whole list is over an hour of runs, so CI runs it as SLICES jobs:
    `SLICE=k/n` keeps the k-th share, balanced by each line's seconds. The
    slices together are the plan, no run twice, and each stays under 35 of
    the job's 45 minutes (setup takes about 4)."""
    runs = _plan()
    secs = _seconds()
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    job = ci[ci.index("\n  ui-sweeps:"):]
    n = len(re.search(r"slice: \[([0-9, ]+)\]", job).group(1).split(","))
    assert f"SLICE: ${{{{ matrix.slice }}}}/{n}" in job
    assert "ui-sweep-logs-${{ matrix.slice }}" in job  # one artifact per slice
    script = (ROOT / "scripts" / "ci_sweeps.sh").read_text(encoding="utf-8")
    shared = re.search(r'^SHARED=" (.*) "$', script, re.M).group(1).split()
    lanes = int(re.search(r'^LANES="\$\{LANES:-(\d+)\}"$', script, re.M).group(1))
    got = []
    for k in range(1, n + 1):
        part = _plan(env={"SLICE": f"{k}/{n}"})
        assert sum(secs[r[0]] / (lanes if r[0] in shared else 1) for r in part) <= 25 * 60, (k, part)
        got += part
    assert sorted(map(tuple, got)) == sorted(map(tuple, runs))


def test_the_gate_runs_each_sweep_as_the_list_shards_it() -> None:
    """gate.sh --sweeps runs a listed sweep the way CI does (each shard on
    its own), and a seeded sweep finds the data dir the server uses."""
    gate = (ROOT / "scripts" / "gate.sh").read_text(encoding="utf-8")
    assert "bash scripts/ci_sweeps.sh --runs" in gate
    assert _plan_runs("fontmatrix")[:2] == ["SHARD=1", "SHARD=2"]
    assert _plan_runs("docks") == [""]  # no env: one plain run
    script = (ROOT / "scripts" / "ci_sweeps.sh").read_text(encoding="utf-8")
    assert re.search(r"export DATA=", script)


def _plan_runs(name: str) -> list[str]:
    import subprocess

    done = subprocess.run(["bash", "scripts/ci_sweeps.sh", "--runs", name], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return done.stdout.splitlines()
