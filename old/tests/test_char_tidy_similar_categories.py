"""Characterisation of tidy._rows_similar_categories (complexity seed L-world-class-916): groups of overlapping
categories become one merge row each, kept under the largest category, with the measure said in words. The profiles,
overlap and meaning vectors are stand-ins, so only the grouping and the words are under test."""

from __future__ import annotations

import numpy as np
import pytest

from tessellate.ai import lexical_filing
from tessellate.entry import tidy

#: name -> (notes, topics)
PROFILES = {
    "Gym": (5, {"run": 1.0, "lift": 0.5}),
    "Fitness": (9, {"run": 1.0, "lift": 0.5}),
    "Misc": (2, {"run": 1.0, "lift": 0.5}),
    "Tax": (3, {"tax": 1.0}),
    "Maybe": (4, {"run": 1.0, "other": 1.0}),
}
IDS = {"Gym": 1, "Fitness": 2, "Misc": 3, "Tax": 4, "Maybe": 5}


def _overlap(a, b):
    keys = set(a) | set(b)
    return sum(1 for k in keys if k in a and k in b) / len(keys) if keys else 0.0


@pytest.fixture()
def setup(monkeypatch):
    def go(profiles=PROFILES, centroids=None):
        monkeypatch.setattr(lexical_filing, "category_profiles", lambda session: profiles)
        monkeypatch.setattr(lexical_filing, "topic_overlap", _overlap)
        monkeypatch.setattr(tidy, "_category_ids", lambda session: IDS)
        monkeypatch.setattr(tidy, "_meaning_centroids", lambda session: centroids)
        return tidy._rows_similar_categories(None, "")

    return go


def test_without_the_search_model_a_group_needs_the_stronger_overlap(setup):
    rows = setup()
    assert [r["id"] for r in rows] == ["merge:1-3:2"]
    row = rows[0]
    assert row["title"] == "Merge Gym and Misc into Fitness?"
    assert row["change"] == "Merge Gym and Misc into Fitness"
    assert row["detail"] == "9, 5, 2 notes, all about run, lift; topics overlap 1.00 (by topics alone: the search model is off)"
    assert row["entry_ids"] == [] and row["selectable"] is True


def test_a_pair_in_the_middle_band_needs_the_meaning_measure(setup):
    two = {"A": (3, {"x": 1, "y": 1, "z": 1}), "B": (2, {"x": 1, "y": 1, "w": 1})}  # overlap 0.5: below the floor
    assert setup(two) == []
    mid = {"A": (3, {"a": 1, "b": 1, "c": 1}), "B": (2, {"a": 1, "b": 1, "c": 1, "d": 1})}  # 0.75: middle band
    names = {"A": 1, "B": 2}
    IDS.update(names)
    assert setup(mid) == []  # no centroids: 0.75 < 0.8
    near = {"A": np.array([1.0, 0.0]), "B": np.array([0.99, 0.141])}
    rows = setup(mid, centroids=near)
    assert len(rows) == 1 and rows[0]["id"] == "merge:2:1"
    assert rows[0]["detail"].endswith("topics overlap 0.75, 0.01 apart in meaning")
    far = {"A": np.array([1.0, 0.0]), "B": np.array([0.0, 1.0])}
    assert setup(mid, centroids=far) == []


def test_a_category_missing_from_the_centroids_falls_back_to_topics_alone(setup):
    rows = setup(centroids={"Gym": np.array([1.0, 0.0])})
    assert [r["id"] for r in rows] == ["merge:1-3:2"] and "search model is off" in rows[0]["detail"]


def test_centroids_that_agree_say_how_far_apart(setup):
    same = {n: np.array([1.0, 0.0]) for n in PROFILES}
    rows = setup(centroids=same)
    assert rows[0]["detail"].endswith("topics overlap 1.00, 0.00 apart in meaning")
    assert len(rows) == 1


def test_nothing_overlapping_gives_no_rows(setup):
    assert setup({"Tax": PROFILES["Tax"], "Gym": PROFILES["Gym"]}) == []
