"""L-general-114, the owner: "the desktop companion also cant be my custom one based off my name or what I have it set as, it goes to
atlas". The look was read from the app window each time, and a window that gave nothing (minimised, not drawn yet) left the default
Atlas look standing; the last look it did give is kept in the notebook's settings and now stands first.

A dict for the settings, fake capture checks, no window and no clock."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.core import desk_companion as dc

KEY = "a" * 16


@pytest.fixture()
def prefs(monkeypatch):
    store: dict = {}
    config = SimpleNamespace(get_preference=lambda key, default=None: store.get(key, default), set_preference=store.__setitem__)
    monkeypatch.setattr(dc, "_config", lambda: config)
    monkeypatch.setattr(dc.capture, "is_key", lambda look: look == KEY)
    monkeypatch.setattr(dc.capture, "complete", lambda key: key == KEY)
    return store


def _companion(answer):
    companion = dc.DeskCompanion.__new__(dc.DeskCompanion)
    companion.look, companion.motion = "masculine", None
    companion.size_pref, companion._size_unsent, companion._size_held = 1.0, None, 0.0
    companion._walk_forced = False
    companion._ask_main = lambda script, what, wait=0: answer
    companion._settled = lambda data: data
    companion._explain_figure = lambda data: None
    companion._want_frames = lambda data: None
    companion._now = lambda: 0.0
    return companion


def test_no_answer_from_the_app_window_keeps_the_look_it_gave_last_time(prefs):
    prefs[dc.LOOK_PREF] = KEY
    look, _motion = _companion(None)._read_look()
    assert look == KEY


def test_no_answer_and_nothing_saved_is_still_atlas(prefs):
    look, _motion = _companion(None)._read_look()
    assert look == "masculine"


def test_a_saved_look_whose_frames_are_not_on_disk_is_not_used(prefs):
    prefs[dc.LOOK_PREF] = "b" * 16
    look, _motion = _companion(None)._read_look()
    assert look == "masculine"


def test_your_companion_chosen_but_not_drawn_keeps_the_saved_one_and_does_not_overwrite_it(prefs):
    prefs[dc.LOOK_PREF] = KEY
    undrawn = {"look": "masculine", "who": "me", "figure": None, "locked": False}
    look, _motion = dc._look_in_force(undrawn, "masculine")
    assert look == KEY and prefs[dc.LOOK_PREF] == KEY


def test_atlas_chosen_on_purpose_is_saved(prefs):
    prefs[dc.LOOK_PREF] = KEY
    chosen = {"look": "feminine", "who": "atlas", "figure": None, "locked": False}
    look, _motion = dc._look_in_force(chosen, KEY)
    assert look == "feminine" and prefs[dc.LOOK_PREF] == "feminine"


def test_no_answer_after_an_atlas_fallback_start_still_returns_to_the_saved_look(prefs):
    """The start in the drawn frames timed out and Atlas was tried (`self.look` is Atlas); a window that then gives nothing must not keep it."""
    prefs[dc.LOOK_PREF] = KEY
    companion = _companion({"look": "masculine", "who": "me", "figure": None, "locked": False})
    companion._read_look()  # an answer was read once
    companion._ask_main = lambda script, what, wait=0: None
    companion._settled = lambda data: data
    companion.look = "masculine"
    assert companion._read_look()[0] == KEY
