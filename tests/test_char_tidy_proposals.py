"""Characterisation of routes_vision.tidy_proposals (complexity seed L-world-class-916): which category pairs are
proposed (name ratio or meaning), who is kept, what a dismissal or a person's rename blocks, and which categories
count as empty. The repos, the preference and the meaning scores are stand-ins."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from tessellate.api import routes_vision as rv
from tests._clock import SUITE_NOW, pin_clock


def _cat(cid, name, workspace=None, age_days=0):
    return SimpleNamespace(id=cid, name=name, workspace_id=workspace, created_at=rv.utcnow() - timedelta(days=age_days))


@pytest.fixture()
def run(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    def go(cats, counts, dismissed=(), renamed=(), meaning=None):
        monkeypatch.setattr(rv.categories_repo, "all_rows", lambda session: cats)
        monkeypatch.setattr(rv.vision_repo, "counts_by_category", lambda session: counts)
        monkeypatch.setattr(rv.deps, "get_config", lambda: SimpleNamespace(get_preference=lambda k, d=None: list(dismissed)))
        monkeypatch.setattr(rv, "_renamed_by_person", lambda session: set(renamed))
        monkeypatch.setattr(rv, "_meaning_alike", lambda names: meaning or {})
        return rv.tidy_proposals(None)

    return go


def test_near_names_merge_into_the_larger_with_the_ratio_said(run):
    out = run([_cat(1, "Recipe"), _cat(2, "Recipes")], {1: 2, 2: 7})
    assert out["empty_days"] == rv.EMPTY_DAYS and out["empty"] == []
    assert out["merges"] == [
        {
            "keep": {"id": 2, "name": "Recipes", "notes": 7},
            "merge": {"id": 1, "name": "Recipe", "notes": 2},
            "why": "names alike (100%)",
        }
    ]


def test_a_tie_keeps_the_first(run):
    out = run([_cat(1, "Recipe"), _cat(2, "Recipes")], {1: 3, 2: 3})
    assert out["merges"][0]["keep"]["id"] == 1


def test_unlike_names_need_a_close_meaning(run):
    cats = [_cat(1, "Gym"), _cat(2, "Fitness")]
    assert run(cats, {1: 1, 2: 1})["merges"] == []
    assert run(cats, {1: 1, 2: 1}, meaning={(0, 1): 0.91})["merges"] == []
    out = run(cats, {1: 5, 2: 1}, meaning={(0, 1): 0.93})
    assert out["merges"][0]["why"] == "names mean the same (93%)"
    assert out["merges"][0]["keep"]["name"] == "Gym"


def test_other_workspaces_and_dismissed_pairs_are_never_proposed(run):
    assert run([_cat(1, "Recipe", "a"), _cat(2, "Recipes", "b")], {})["merges"] == []
    assert run([_cat(1, "Recipe", None), _cat(2, "Recipes", "default")], {})["merges"] != []
    assert run([_cat(1, "Recipe"), _cat(2, "Recipes")], {}, dismissed=["recipe|recipes"])["merges"] == []


def test_a_renamed_category_is_kept_never_merged_away(run):
    cats = [_cat(1, "Recipe"), _cat(2, "Recipes")]
    out = run(cats, {1: 1, 2: 9}, renamed={2})
    assert out["merges"][0]["keep"]["id"] == 2
    out = run(cats, {1: 1, 2: 9}, renamed={1})
    assert out["merges"][0]["keep"]["id"] == 1 and out["merges"][0]["merge"]["id"] == 2
    out = run(cats, {1: 9, 2: 1}, renamed={1})
    assert out["merges"][0]["keep"]["id"] == 1
    out = run(cats, {1: 9, 2: 1}, renamed={2})
    assert out["merges"][0]["keep"]["id"] == 2
    assert run(cats, {}, renamed={1, 2})["merges"] == []


def test_uncategorised_is_never_proposed_and_old_empty_ones_are_listed(run):
    from tessellate.entry import manager

    cats = [_cat(1, manager.UNCATEGORISED, age_days=99), _cat(2, "Old", age_days=99), _cat(3, "New", age_days=1), _cat(4, "Busy", age_days=99)]
    out = run(cats, {4: 3})
    assert [e["id"] for e in out["empty"]] == [2] and out["empty"][0]["name"] == "Old"
    assert out["merges"] == []


def test_name_ratio_is_rapidfuzz_and_each_name_is_normalised_once(run, monkeypatch):
    """The pair score is `rapidfuzz`'s ratio, the library the app ships, not a hand loop of
    `difflib` (owner 2026-12-07, library utilisation): over 400 names it was 0.73 s of
    SequenceMatcher against 0.02 s, and the 84% line split no pair of 19,900 differently.
    Each name is normalised once, not once per pair."""
    from rapidfuzz import fuzz

    seen = []
    real = rv._norm
    monkeypatch.setattr(rv, "_norm", lambda name: seen.append(name) or real(name))
    cats = [_cat(1, "Meeting notes"), _cat(2, "Meting notes"), _cat(3, "Garden")]
    out = run(cats, {1: 4, 2: 1, 3: 1})
    assert sorted(seen) == sorted(c.name for c in cats)
    assert out["merges"][0]["why"] == f"names alike ({round(fuzz.ratio('meeting note', 'meting note'))}%)"
    assert "difflib" not in Path(rv.__file__).read_text(encoding="utf-8")
