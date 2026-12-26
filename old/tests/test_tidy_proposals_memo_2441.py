"""L-general-2441: the category names are embedded and compared once, not on every read of the proposals."""

from __future__ import annotations

from types import SimpleNamespace

from tessellate.api import routes_vision as rv


def _engine(calls: list, ready: bool = True):
    return SimpleNamespace(is_ready=lambda: ready, embed_many=lambda names: calls.append(list(names)) or [[1.0, 0.0]] * len(names))


def test_the_same_names_are_compared_once_and_new_names_again(monkeypatch):
    calls: list = []
    engine = _engine(calls)
    monkeypatch.setattr(rv.deps, "get_embeddings", lambda: engine)
    first = rv._meaning_alike(["Recipes", "Cooking"])
    assert rv._meaning_alike(["Recipes", "Cooking"]) == first == {(0, 1): 1.0}
    assert len(calls) == 1
    rv._meaning_alike(["Recipes", "Garden"])
    assert len(calls) == 2


def test_another_engine_is_asked_again(monkeypatch):
    calls: list = []
    for _ in range(2):
        engine = _engine(calls)
        monkeypatch.setattr(rv.deps, "get_embeddings", lambda engine=engine: engine)
        rv._meaning_alike(["Recipes", "Meals"])
    assert len(calls) == 2
