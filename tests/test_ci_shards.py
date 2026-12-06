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
    return {p.name: max(1, len(re.findall(r"^\s*(?:async\s+)?def test_", p.read_text(encoding="utf-8"), re.M))) for p in TESTS.glob("test_*.py")}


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


class _Item:
    def __init__(self, path: str) -> None:
        self.path = Path(path)


def test_split_keeps_each_item_in_one_leg_and_a_bad_spec_is_refused() -> None:
    items = [_Item(f"tests/test_{c}.py") for c in "abcdefg" for _ in range(3)]
    kept = [_shard.split(items, f"{i}/3")[0] for i in (1, 2, 3)]
    assert sorted(id(x) for part in kept for x in part) == sorted(id(x) for x in items)
    assert all(len({x.path for x in part} & {x.path for other in kept if other is not part for x in other}) == 0 for part in kept)
    for bad in ("0/2", "3/2", "x", "1-2"):
        with pytest.raises(ValueError):
            _shard.split(items, bad)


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
    for job in ("test", "pdf", "e2e", "e2e-budgets", "ui-sweeps"):
        body = re.search(rf"^  {re.escape(job)}:\n((?:    .*\n|\s*\n)*)", text, re.M)
        assert body and "needs: [lint, gate]" in body.group(1), job
