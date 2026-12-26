"""L-general-2324: the frames are loaded at app start, so the first minimise is not a cold start."""

from __future__ import annotations

from tessellate.core import desk_companion
from tessellate.core.overlay import preload


def test_a_preloaded_set_is_handed_to_the_first_start_once():
    preload.preload("masculine")
    first = preload.take("masculine")
    assert set(first.available()) <= set(first._source), "every frame is decoded before the figure is asked for"
    assert not preload.take("masculine")._source, "one start takes it; a later one reads the files as they are"


def test_a_set_whose_frames_changed_since_the_preload_is_dropped(tmp_path, monkeypatch):
    preload.preload("masculine")
    monkeypatch.setattr(preload, "_stamp", lambda _directory: 1)
    assert not preload.take("masculine")._source


def test_attach_preloads_only_when_the_companion_is_on(app_state, monkeypatch):
    ran: list[str] = []
    companion = desk_companion.DeskCompanion(
        None, None, lambda _s: None, lambda: "", dispatch=lambda name, fn: ran.append(name), overlay_factory=object,
    )
    monkeypatch.setattr(desk_companion, "enabled", lambda: False)
    companion.preload()
    assert ran == []
    monkeypatch.setattr(desk_companion, "enabled", lambda: True)
    companion.preload()
    assert ran == ["overlay-preload"]
