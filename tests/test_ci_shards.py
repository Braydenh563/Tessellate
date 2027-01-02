"""CI runs the Python tests in parallel legs by test file (OPEN W24, CI time 1109): the legs together are the whole suite,
the split does not move between runs, and the ratchets stay in one leg."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests import _shard

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent


def _counts() -> dict[str, int]:
    return _shard.on_disk(TESTS)


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_every_file_is_in_exactly_one_leg_and_the_split_is_stable(count: int) -> None:
    counts = _counts()
    first = _shard.assign(counts, count)
    assert set(first) == set(counts)
    assert set(first.values()) <= set(range(count))
    assert first == _shard.assign(dict(reversed(list(counts.items()))), count)


def test_the_ratchets_and_budgets_stay_together_in_the_first_leg() -> None:
    legs = _shard.assign(_counts(), 3)
    held = [name for name in legs if _shard.together(name)]
    assert "test_global_scope_ratchet.py" in held and "test_budgets.py" in held
    assert {legs[name] for name in held} == {0}


@pytest.mark.parametrize("count", [2, 4])
def test_the_legs_are_within_a_fifth_of_each_other_by_estimated_seconds(count: int) -> None:
    counts = _counts()
    legs = _shard.assign(counts, count)
    load = [0.0] * count
    for name, n in counts.items():
        load[legs[name]] += _shard.WEIGHTS.get(name, _shard.DEFAULT_PER_TEST * n)
    assert max(load) <= 1.2 * min(load), load


def test_the_legs_files_make_up_the_whole_suite_and_a_bad_spec_is_refused() -> None:
    legs = [_shard.files_of(TESTS, f"{i}/3") for i in (1, 2, 3)]
    assert set().union(*legs) == {p.name for p in TESTS.rglob("test_*.py")}
    assert sum(len(leg) for leg in legs) == len(set().union(*legs)), "a file is in two legs"
    for bad in ("0/2", "3/2", "x", "1-2"):
        with pytest.raises(ValueError):
            _shard.files_of(TESTS, bad)


def test_a_leg_is_told_apart_by_file_name_so_no_two_test_files_share_one() -> None:
    names = [p.name for p in TESTS.rglob("test_*.py")]
    assert len(names) == len(set(names))


def test_the_ci_workflow_runs_every_leg_with_a_matching_count() -> None:
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    legs = re.search(r"shard:\s*\[([\d, ]+)\]", text)
    assert legs, "the test job has no shard matrix"
    numbers = [int(n) for n in legs.group(1).split(",")]
    assert numbers == list(range(1, len(numbers) + 1))
    assert f"--shard ${{{{ matrix.shard }}}}/{len(numbers)}" in text


def test_the_ci_gate_job_runs_the_merge_gates_lint_set() -> None:
    """A fast job runs the same lint set as scripts/gate.sh, read from the script so the two lists cannot drift."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "name: Gate (lint set)" in text
    assert "scripts/gate.sh --list-lints" in text
    gate = (ROOT / "scripts" / "gate.sh").read_text(encoding="utf-8")
    assert '--list-lints) LIST=1' in gate


def test_the_heavy_ci_jobs_wait_for_the_fast_lint_jobs() -> None:
    """The account's 20 concurrent jobs are shared across projects: a red lint must stop the run before the heavy jobs take slots."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for job in ("test", "pdf", "e2e", "e2e-budgets", "e2e-placeholders", "ui-sweeps"):
        body = re.search(rf"^  {re.escape(job)}:\n((?:    .*\n|\s*\n)*)", text, re.M)
        assert body and "needs: [lint, gate]" in body.group(1), job


def test_a_browser_spec_the_flows_leave_out_runs_in_another_job() -> None:
    """The flows' job skips the budgets and the placeholders: each file it skips is named by a job that runs it."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    config = (ROOT / "tests-e2e" / "playwright.config.js").read_text(encoding="utf-8")
    skipped = re.search(r"BUDGETS_APART\s*\?\s*\[(.*?)\]", config, re.S).group(1)
    patterns = [re.compile(p) for p in re.findall(r"/((?:\\.|[^/\\])+)/", skipped)]
    apart = [f.name for f in (ROOT / "tests-e2e" / "specs").glob("*.spec.js")
             if f.name != "first-run.spec.js" and any(p.search(f.name) for p in patterns)]
    assert {"budgets.spec.js", "skeletons.spec.js"} <= set(apart)
    assert not [name for name in apart if f"specs/{name}" not in text]


def test_the_two_placeholder_jobs_run_every_test_in_the_file() -> None:
    """One job picks the big test by its name, the other everything but it: a renamed test would leave the first empty."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    job = re.search(r"^  e2e-placeholders:\n((?:    .*\n|\s*\n)*)", text, re.M).group(1)
    assert re.findall(r"pick: (\S+)", job) == ["--grep", "--grep-invert"]
    name = re.search(r'matrix\.pick \}\} "([^"]+)"', job).group(1)
    spec = (ROOT / "tests-e2e" / "specs" / "skeletons.spec.js").read_text(encoding="utf-8")
    assert len(re.findall(rf'^test\("{re.escape(name)}', spec, re.M)) == 1
