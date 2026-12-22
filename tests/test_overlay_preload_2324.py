"""L-general-2324 (the owner, 2026-12-21, bug 9): the first minimise was a cold start of the frames. They are loaded at app start."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.core import desk_companion
from tessellate.core.overlay import preload, sprites


@pytest.fixture(autouse=True)
def _empty_slot():
    preload.adopt("masculine")
    yield
    preload.adopt("masculine")


def test_a_preloaded_set_needs_no_file_and_no_build(monkeypatch):
    preload.preload("masculine", 96)
    spr = preload.adopt("masculine", dpi=96)
    assert spr is not None and set(spr.available()) <= set(spr._source)

    def built(*_a):
        raise AssertionError("built again")

    monkeypatch.setattr(spr, "_build", built)
    assert spr.metrics(96)


def test_another_dpi_keeps_the_pictures_and_measures_again():
    preload.preload("masculine", 96)
    spr = preload.adopt("masculine", dpi=144)
    assert spr is not None and spr._source
    assert spr.metrics(144) == sprites.SpriteSet("masculine").metrics(144)


def test_the_set_is_taken_once_and_only_by_its_look():
    preload.preload("masculine", 96)
    assert preload.adopt("feminine") is None
    assert preload.adopt("masculine") is not None
    assert preload.adopt("masculine") is None


def test_a_preload_that_cannot_load_leaves_nothing(tmp_path, caplog):
    preload.preload("masculine", 96, tmp_path)
    assert preload.adopt("masculine", tmp_path) is None


@pytest.mark.parametrize("on", [True, False])
def test_attach_preloads_the_saved_look_only_when_the_companion_is_on(monkeypatch, on):
    started: list[tuple] = []
    monkeypatch.setattr(desk_companion, "_default_overlay_factory", lambda: object)
    monkeypatch.setattr(desk_companion, "enabled", lambda: on)
    monkeypatch.setattr(desk_companion, "_pref", lambda key, default: "feminine" if key == desk_companion.LOOK_PREF else default)
    monkeypatch.setattr(desk_companion.jobs, "thread", lambda name, target: target())
    monkeypatch.setattr(desk_companion.preload, "preload", lambda look, dpi: started.append((look, dpi)))
    monkeypatch.setattr(desk_companion, "_active", None)
    window = SimpleNamespace(show=lambda: None, hide=lambda: None)
    desk_companion.attach(None, window, lambda _s: None, lambda: "")
    assert [look for look, _ in started] == (["feminine"] if on else [])


def test_the_runner_takes_the_preloaded_set():
    source = __import__("inspect").getsource(__import__("tessellate.core.overlay.runner", fromlist=["x"]).OverlayRunner._ready)
    assert "preload.adopt(" in source
